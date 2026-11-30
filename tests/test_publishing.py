import io
import json
import urllib.error
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.models import Offer, Publication
from app.services.messages import format_money

TOKEN = "123456:SECRET-TOKEN-ABC"


# ---------- apoio ----------

def make_offer(client, payload, approve=True, **overrides):
    resp = client.post("/offers", json={**payload, **overrides})
    assert resp.status_code == 201
    offer_id = resp.json()["id"]
    if approve:
        assert client.post("/offers/" + str(offer_id) + "/approve").status_code == 200
    return offer_id


def get_offer(client, offer_id):
    return next(o for o in client.get("/offers").json() if o["id"] == offer_id)


class FakeResponse:
    def __init__(self, payload):
        self._data = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


@pytest.fixture()
def telegram(monkeypatch):
    """Configura o Telegram e troca o envio de rede por um falso. Guarda os pedidos feitos."""
    monkeypatch.setattr(settings, "telegram_bot_token", TOKEN)
    monkeypatch.setattr(settings, "telegram_chat_id", "@meucanal")
    sent = []

    def fake_urlopen(request, timeout=None):
        sent.append(request)
        return FakeResponse({"ok": True, "result": {"message_id": 777}})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    return sent


def make_urlopen_fail(monkeypatch, error):
    def fake_urlopen(request, timeout=None):
        raise error

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)


def http_error(code, description):
    body = io.BytesIO(json.dumps({"ok": False, "description": description}).encode("utf-8"))
    return urllib.error.HTTPError("https://api.telegram.org/bot" + TOKEN + "/sendMessage", code, "x", {}, body)


# ---------- texto ----------

def test_format_money():
    assert format_money(Decimal("1234.5"), "BRL") == "R$ 1.234,50"
    assert format_money(Decimal("80"), "BRL") == "R$ 80,00"
    assert format_money(Decimal("1234.5"), "USD") == "USD 1,234.50"


# ---------- simulação (dry-run) ----------

def test_dry_run_is_the_default_and_sends_nothing(client, offer_payload, telegram):
    offer_id = make_offer(client, offer_payload)
    resp = client.post("/offers/" + str(offer_id) + "/publish")
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "dry_run"
    assert body["external_id"] is None
    assert telegram == []  # nenhum pedido de rede
    assert get_offer(client, offer_id)["status"] == "approved"


def test_dry_run_message_content(client, offer_payload):
    offer_id = make_offer(client, offer_payload, coupon="PROMO10", affiliate_url="https://afiliado.example.com/x")
    message = client.post("/offers/" + str(offer_id) + "/publish", json={}).json()["message"]
    assert "🔥 Fone Bluetooth" in message
    assert "R$ 80,00" in message and "de R$ 100,00" in message and "-20%" in message
    assert "PROMO10" in message
    assert "https://afiliado.example.com/x" in message  # prefere o link de afiliado
    assert "Publicidade" in message


def test_message_without_affiliate_has_no_disclosure(client, offer_payload):
    offer_id = make_offer(client, offer_payload)
    message = client.post("/offers/" + str(offer_id) + "/publish").json()["message"]
    assert "Publicidade" not in message
    assert "https://loja.example.com/produto/1" in message


def test_message_mentions_lowest_price_only_with_history(client, offer_payload):
    offer_id = make_offer(client, offer_payload)
    first = client.post("/offers/" + str(offer_id) + "/publish").json()["message"]
    assert "Menor preço" not in first  # só 1 preço registrado

    client.post("/offers/" + str(offer_id) + "/prices", json={"price": "90.00"})
    client.post("/offers/" + str(offer_id) + "/prices", json={"price": "70.00"})
    assert "Menor preço" in client.post("/offers/" + str(offer_id) + "/publish").json()["message"]


def test_dry_run_can_repeat_and_is_listed(client, offer_payload):
    offer_id = make_offer(client, offer_payload)
    for _ in range(2):
        assert client.post("/offers/" + str(offer_id) + "/publish").status_code == 201
    listed = client.get("/offers/" + str(offer_id) + "/publications").json()
    assert [p["status"] for p in listed] == ["dry_run", "dry_run"]


# ---------- regras ----------

def test_only_approved_offers_can_be_published(client, offer_payload):
    pending = make_offer(client, offer_payload, approve=False)
    assert client.post("/offers/" + str(pending) + "/publish").status_code == 409

    rejected = make_offer(client, offer_payload, approve=False, external_id="x2")
    client.post("/offers/" + str(rejected) + "/reject", json={})
    assert client.post("/offers/" + str(rejected) + "/publish").status_code == 409


def test_invalid_channel_is_rejected(client, offer_payload):
    offer_id = make_offer(client, offer_payload)
    resp = client.post("/offers/" + str(offer_id) + "/publish", json={"channel": "pombo-correio"})
    assert resp.status_code == 422


def test_unknown_offer_and_api_key(client, offer_payload):
    assert client.post("/offers/999/publish").status_code == 404
    assert client.get("/offers/999/publications").status_code == 404
    offer_id = make_offer(client, offer_payload)
    client.headers.pop("X-API-Key")
    assert client.post("/offers/" + str(offer_id) + "/publish").status_code == 401
    assert client.get("/offers/" + str(offer_id) + "/publications").status_code == 401


# ---------- envio real (Telegram simulado) ----------

def test_real_publish_without_configuration_returns_503(client, offer_payload, monkeypatch):
    monkeypatch.setattr(settings, "telegram_bot_token", "")
    monkeypatch.setattr(settings, "telegram_chat_id", "")
    offer_id = make_offer(client, offer_payload)
    resp = client.post("/offers/" + str(offer_id) + "/publish", json={"dry_run": False})
    assert resp.status_code == 503
    assert client.get("/offers/" + str(offer_id) + "/publications").json() == []


def test_real_publish_success(client, offer_payload, telegram):
    offer_id = make_offer(client, offer_payload)
    resp = client.post("/offers/" + str(offer_id) + "/publish", json={"dry_run": False})
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "published" and body["external_id"] == "777"
    assert get_offer(client, offer_id)["status"] == "published"

    # o pedido enviado ao Telegram
    assert len(telegram) == 1
    request = telegram[0]
    assert request.full_url.endswith("/sendMessage")
    sent_body = json.loads(request.data.decode("utf-8"))
    assert sent_body["chat_id"] == "@meucanal"
    assert sent_body["text"] == body["message"]


def test_cannot_publish_twice_in_the_same_channel(client, offer_payload, telegram):
    offer_id = make_offer(client, offer_payload)
    assert client.post("/offers/" + str(offer_id) + "/publish", json={"dry_run": False}).status_code == 201
    assert client.post("/offers/" + str(offer_id) + "/publish", json={"dry_run": False}).status_code == 409
    assert len(telegram) == 1
    # simular de novo continua permitido
    assert client.post("/offers/" + str(offer_id) + "/publish").json()["status"] == "dry_run"


def test_telegram_http_error_is_recorded_without_leaking_token(client, offer_payload, telegram, monkeypatch):
    make_urlopen_fail(monkeypatch, http_error(400, "Bad Request: chat not found"))
    offer_id = make_offer(client, offer_payload)
    resp = client.post("/offers/" + str(offer_id) + "/publish", json={"dry_run": False})
    assert resp.status_code == 502
    assert "chat not found" in resp.json()["detail"]
    assert TOKEN not in resp.text

    listed = client.get("/offers/" + str(offer_id) + "/publications").json()
    assert [p["status"] for p in listed] == ["failed"]
    assert "chat not found" in listed[0]["error"]
    assert TOKEN not in json.dumps(listed)
    assert get_offer(client, offer_id)["status"] == "approved"


def test_network_failure_returns_502_and_can_retry(client, offer_payload, telegram, monkeypatch):
    make_urlopen_fail(monkeypatch, urllib.error.URLError("https://api.telegram.org/bot" + TOKEN))
    offer_id = make_offer(client, offer_payload)
    resp = client.post("/offers/" + str(offer_id) + "/publish", json={"dry_run": False})
    assert resp.status_code == 502
    assert TOKEN not in resp.text

    # a rede voltou: nova tentativa funciona
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda request, timeout=None: FakeResponse({"ok": True, "result": {"message_id": 5}}),
    )
    assert client.post("/offers/" + str(offer_id) + "/publish", json={"dry_run": False}).status_code == 201
    statuses = [p["status"] for p in client.get("/offers/" + str(offer_id) + "/publications").json()]
    assert statuses == ["failed", "published"]


def test_telegram_ok_false_payload_is_an_error(client, offer_payload, telegram, monkeypatch):
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda request, timeout=None: FakeResponse({"ok": False, "description": "Forbidden: bot was kicked"}),
    )
    offer_id = make_offer(client, offer_payload)
    resp = client.post("/offers/" + str(offer_id) + "/publish", json={"dry_run": False})
    assert resp.status_code == 502 and "bot was kicked" in resp.json()["detail"]


# ---------- banco ----------

def test_database_allows_only_one_real_publication_per_channel(session_factory):
    db = session_factory()
    db.add(Offer(source="loja_x", external_id="1", title="X", product_url="https://a.com/"))
    db.commit()

    def row(status):
        return Publication(offer_id=1, channel="telegram", status=status, message="m")

    db.add_all([row("dry_run"), row("dry_run"), row("failed"), row("published")])
    db.commit()  # simulações, falhas e UMA publicada: ok

    db.add(row("published"))
    with pytest.raises(IntegrityError):
        db.commit()
