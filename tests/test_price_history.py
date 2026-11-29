from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.models import PriceHistory


def create(client, payload, **overrides):
    return client.post("/offers", json={**payload, **overrides})


def make_offer(client, payload, **overrides):
    resp = create(client, payload, **overrides)
    assert resp.status_code == 201
    return resp.json()["id"]


# ---------- histórico começa junto com a oferta ----------

def test_creating_offer_records_first_price(client, offer_payload):
    offer_id = make_offer(client, offer_payload)
    history = client.get(f"/offers/{offer_id}/prices").json()
    assert len(history) == 1
    assert history[0]["price"] == 80.0
    assert history[0]["previous_price"] == 100.0
    assert history[0]["offer_id"] == offer_id


def test_offer_without_price_has_empty_history(client, offer_payload):
    offer_id = make_offer(client, offer_payload, current_price=None, previous_price=None)
    assert client.get(f"/offers/{offer_id}/prices").json() == []


# ---------- registrar novos preços ----------

def test_new_price_updates_offer_and_history(client, offer_payload):
    offer_id = make_offer(client, offer_payload)
    resp = client.post(f"/offers/{offer_id}/prices", json={"price": "70.00"})
    assert resp.status_code == 201
    assert resp.json()["price"] == 70.0

    offers = client.get("/offers").json()
    assert offers[0]["current_price"] == 70.0
    assert offers[0]["discount_percent"] == 30.0
    assert [h["price"] for h in client.get(f"/offers/{offer_id}/prices").json()] == [80.0, 70.0]


def test_same_price_is_not_recorded_again(client, offer_payload):
    offer_id = make_offer(client, offer_payload)
    resp = client.post(f"/offers/{offer_id}/prices", json={"price": "80.00"})
    assert resp.status_code == 200
    assert len(client.get(f"/offers/{offer_id}/prices").json()) == 1


def test_price_above_stored_previous_needs_new_previous(client, offer_payload):
    offer_id = make_offer(client, offer_payload)  # previous_price = 100
    assert client.post(f"/offers/{offer_id}/prices", json={"price": "120.00"}).status_code == 422

    resp = client.post(f"/offers/{offer_id}/prices", json={"price": "120.00", "previous_price": "150.00"})
    assert resp.status_code == 201
    assert client.get("/offers").json()[0]["previous_price"] == 150.0


def test_invalid_price_payloads(client, offer_payload):
    offer_id = make_offer(client, offer_payload)
    url = f"/offers/{offer_id}/prices"
    assert client.post(url, json={"price": "50.00", "previous_price": "40.00"}).status_code == 422
    assert client.post(url, json={"price": "-1"}).status_code == 422
    assert client.post(url, json={"price": "9.999"}).status_code == 422
    assert client.post(url, json={}).status_code == 422


def test_price_history_pagination(client, offer_payload):
    offer_id = make_offer(client, offer_payload)
    for price in ("79.00", "78.00", "77.00"):
        client.post(f"/offers/{offer_id}/prices", json={"price": price})

    first = client.get(f"/offers/{offer_id}/prices", params={"limit": 2}).json()
    rest = client.get(f"/offers/{offer_id}/prices", params={"limit": 2, "offset": 2}).json()
    assert [h["price"] for h in first] == [80.0, 79.0]
    assert [h["price"] for h in rest] == [78.0, 77.0]


# ---------- estatísticas ----------

def test_price_stats_respect_the_time_window(client, session_factory, offer_payload):
    offer_id = make_offer(client, offer_payload)  # 80.00 registrado agora
    now = datetime.now(timezone.utc)
    db = session_factory()
    db.add(PriceHistory(offer_id=offer_id, price=Decimal("50.00"), recorded_at=now - timedelta(days=120)))
    db.add(PriceHistory(offer_id=offer_id, price=Decimal("90.00"), recorded_at=now - timedelta(days=30)))
    db.commit()

    s90 = client.get(f"/offers/{offer_id}/price-stats").json()
    assert s90["days"] == 90
    assert s90["observations"] == 2
    assert (s90["lowest"], s90["highest"], s90["average"], s90["current"]) == (80.0, 90.0, 85.0, 80.0)
    assert s90["is_lowest_price"] is True

    s365 = client.get(f"/offers/{offer_id}/price-stats", params={"days": 365}).json()
    assert s365["observations"] == 3
    assert (s365["lowest"], s365["highest"], s365["average"]) == (50.0, 90.0, 73.33)
    assert s365["is_lowest_price"] is False


def test_price_stats_without_history(client, offer_payload):
    offer_id = make_offer(client, offer_payload, current_price=None, previous_price=None)
    stats = client.get(f"/offers/{offer_id}/price-stats").json()
    assert stats["observations"] == 0
    assert stats["lowest"] is None and stats["is_lowest_price"] is None


def test_price_stats_validates_days(client, offer_payload):
    offer_id = make_offer(client, offer_payload)
    assert client.get(f"/offers/{offer_id}/price-stats", params={"days": 0}).status_code == 422


# ---------- segurança e erros ----------

def test_unknown_offer_returns_404(client):
    assert client.get("/offers/999/prices").status_code == 404
    assert client.get("/offers/999/price-stats").status_code == 404
    assert client.post("/offers/999/prices", json={"price": "10.00"}).status_code == 404


def test_price_routes_require_api_key(client, offer_payload):
    offer_id = make_offer(client, offer_payload)
    client.headers.pop("X-API-Key")
    assert client.get(f"/offers/{offer_id}/prices").status_code == 401
    assert client.get(f"/offers/{offer_id}/price-stats").status_code == 401
    assert client.post(f"/offers/{offer_id}/prices", json={"price": "10.00"}).status_code == 401
