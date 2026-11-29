from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_offer_or_404
from app.models import PriceHistory
from app.schemas import PriceHistoryRead, PriceObservationCreate, PriceStats
from app.security import require_api_key
from app.services.pricing import price_stats, record_price

router = APIRouter(prefix="/offers", tags=["prices"], dependencies=[Depends(require_api_key)])


@router.post("/{offer_id}/prices", response_model=PriceHistoryRead, status_code=201)
def add_price(
    offer_id: int,
    payload: PriceObservationCreate,
    response: Response,
    db: Session = Depends(get_db),
):
    """Registra um novo preço. 201 se mudou; 200 se era igual ao último (nada é gravado)."""
    offer = get_offer_or_404(db, offer_id)
    entry, created = record_price(db, offer, payload.price, payload.previous_price)
    if not created:
        response.status_code = 200
    return entry


@router.get("/{offer_id}/prices", response_model=list[PriceHistoryRead])
def list_prices(
    offer_id: int,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    get_offer_or_404(db, offer_id)
    stmt = (
        select(PriceHistory)
        .where(PriceHistory.offer_id == offer_id)
        .order_by(PriceHistory.recorded_at, PriceHistory.id)
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(stmt).all())


@router.get("/{offer_id}/price-stats", response_model=PriceStats)
def get_price_stats(
    offer_id: int,
    days: int = Query(default=90, ge=1, le=3650),
    db: Session = Depends(get_db),
):
    offer = get_offer_or_404(db, offer_id)
    return price_stats(db, offer, days)
