import pytest
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.models import Offer


def create(client, payload, **overrides):
    return client.post("/offers", json={**payload, **overrides})


# ---------- saúde e segurança ----------

def test_health_is_public(client):
    client.headers.pop("X-API-Key")
    assert client.get("/health").json()["status"] == "ok"


def test_offers_require_api_key(client):
    client.headers.pop("X-API-Key")
    assert client.get("/offers").status_code == 401


def test_wrong_api_key_is_rejected(client):
    client.headers["X-API-Key"] = "errada"
    assert client.get("/offers").status_code == 401


def test_server_without_configured_key_refuses_everything(client, monkeypatch):
    monkeypatch.setattr(settings, "api_key", "")
    assert client.get("/offers").status_code == 503


# ---------- cadastro ----------

def test_create_offer(client, offer_payload):
    resp = create(client, offer_payload)
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "pending_approval"
    assert body["current_price"] == 80.0
    assert body["discount_percent"] == 20.0
    assert body["currency"] == "BRL"


def test_money_stays_exact(client, offer_payload):
    body = create(client, offer_payload, current_price="9.95", previous_price="19.90").json()
    assert body["current_price"] == 9.95
    assert body["discount_percent"] == 50.0


def test_currency_is_normalized(client, offer_payload):
    assert create(client, offer_payload, currency="brl").json()["currency"] == "BRL"


def test_current_price_cannot_exceed_previous(client, offer_payload):
    resp = create(client, offer_payload, current_price="150.00", previous_price="100.00")
    assert resp.status_code == 422


def test_price_with_too_many_decimals_is_rejected(client, offer_payload):
    assert create(client, offer_payload, current_price="9.999").status_code == 422


def test_invalid_url_is_rejected(client, offer_payload):
    assert create(client, offer_payload, product_url="isso-nao-e-url").status_code == 422
    assert create(client, offer_payload, product_url="ftp://x.com/a").status_code == 422


def test_duplicate_offer_returns_409(client, offer_payload):
    assert create(client, offer_payload).status_code == 201
    assert create(client, offer_payload).status_code == 409


def test_same_external_id_in_other_source_is_allowed(client, offer_payload):
    assert create(client, offer_payload).status_code == 201
    assert create(client, offer_payload, source="loja_y").status_code == 201


def test_database_itself_blocks_duplicates(session_factory):
    """Mesmo sem passar pela API, o banco não aceita a mesma oferta duas vezes."""
    db = session_factory()
    for _ in range(2):
        db.add(Offer(source="loja_x", external_id="abc-1", title="X", product_url="https://a.com/"))
    with pytest.raises(IntegrityError):
        db.commit()


# ---------- listagem ----------

def test_list_filter_by_status_and_validation(client, offer_payload):
    offer_id = create(client, offer_payload).json()["id"]
    create(client, offer_payload, external_id="abc-2")
    client.post(f"/offers/{offer_id}/approve")

    assert len(client.get("/offers", params={"status": "approved"}).json()) == 1
    assert len(client.get("/offers", params={"status": "pending_approval"}).json()) == 1
    assert client.get("/offers", params={"status": "qualquer-coisa"}).status_code == 422


def test_pagination(client, offer_payload):
    for i in range(5):
        create(client, offer_payload, external_id=f"id-{i}")

    first = client.get("/offers", params={"limit": 2}).json()
    second = client.get("/offers", params={"limit": 2, "offset": 2}).json()
    assert len(first) == 2 and len(second) == 2
    assert {o["id"] for o in first}.isdisjoint({o["id"] for o in second})
    assert client.get("/offers", params={"limit": 1000}).status_code == 422


# ---------- aprovação / rejeição ----------

def test_approve_offer(client, offer_payload):
    offer_id = create(client, offer_payload).json()["id"]
    resp = client.post(f"/offers/{offer_id}/approve")
    assert resp.status_code == 200
    assert resp.json()["status"] == "approved"
    assert resp.json()["reviewed_at"] is not None


def test_reject_offer_with_and_without_reason(client, offer_payload):
    first = create(client, offer_payload).json()["id"]
    second = create(client, offer_payload, external_id="abc-2").json()["id"]

    r1 = client.post(f"/offers/{first}/reject", json={"reason": "Preço falso"}).json()
    r2 = client.post(f"/offers/{second}/reject", json={}).json()
    assert r1["status"] == "rejected" and r1["rejection_reason"] == "Preço falso"
    assert r2["rejection_reason"] == "Rejeitada manualmente"


def test_cannot_review_twice(client, offer_payload):
    offer_id = create(client, offer_payload).json()["id"]
    assert client.post(f"/offers/{offer_id}/approve").status_code == 200
    assert client.post(f"/offers/{offer_id}/approve").status_code == 409
    assert client.post(f"/offers/{offer_id}/reject", json={}).status_code == 409


def test_review_unknown_offer_returns_404(client):
    assert client.post("/offers/999/approve").status_code == 404
