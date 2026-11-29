from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.exceptions import InconsistentPrice
from app.models import Offer, PriceHistory


def record_price(
    db: Session, offer: Offer, price: Decimal, previous_price: Decimal | None = None
) -> tuple[PriceHistory, bool]:
    """Registra um novo preço observado. Retorna (registro, foi_criado).

    Se o preço for igual ao último registrado, nada é gravado (o histórico guarda só mudanças).
    """
    effective_previous = previous_price if previous_price is not None else offer.previous_price
    if effective_previous is not None and price > effective_previous:
        raise InconsistentPrice(price, effective_previous)

    last = db.scalar(
        select(PriceHistory)
        .where(PriceHistory.offer_id == offer.id)
        .order_by(PriceHistory.recorded_at.desc(), PriceHistory.id.desc())
        .limit(1)
    )
    if last is not None and last.price == price:
        return last, False

    offer.current_price = price
    if previous_price is not None:
        offer.previous_price = previous_price
    entry = PriceHistory(offer_id=offer.id, price=price, previous_price=effective_previous)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry, True


def price_stats(db: Session, offer: Offer, days: int) -> dict:
    """Resumo dos preços registrados nos últimos `days` dias."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    prices = list(
        db.scalars(
            select(PriceHistory.price).where(
                PriceHistory.offer_id == offer.id,
                PriceHistory.recorded_at >= cutoff,
            )
        )
    )
    base = {"offer_id": offer.id, "days": days, "current": offer.current_price}
    if not prices:
        return {**base, "observations": 0, "lowest": None, "highest": None,
                "average": None, "is_lowest_price": None}

    lowest = min(prices)
    average = (sum(prices) / len(prices)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        **base,
        "observations": len(prices),
        "lowest": lowest,
        "highest": max(prices),
        "average": average,
        "is_lowest_price": offer.current_price is not None and offer.current_price <= lowest,
    }
