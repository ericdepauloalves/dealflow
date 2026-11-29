from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_offer_or_404
from app.models import Offer, OfferStatus, PriceHistory
from app.schemas import OfferCreate, OfferRead, OfferReview
from app.security import require_api_key
from app.services.workflow import review_offer

DUPLICATE_MESSAGE = "Esta oferta já foi cadastrada para essa fonte."

# Todas as rotas de ofertas exigem a chave de API (header X-API-Key).
router = APIRouter(prefix="/offers", tags=["offers"], dependencies=[Depends(require_api_key)])


@router.post("", response_model=OfferRead, status_code=201)
def create_offer(payload: OfferCreate, db: Session = Depends(get_db)):
    if payload.external_id:
        existing = db.scalar(select(Offer.id).where(
            Offer.source == payload.source,
            Offer.external_id == payload.external_id,
        ))
        if existing is not None:
            raise HTTPException(status_code=409, detail=DUPLICATE_MESSAGE)

    offer = Offer(**payload.model_dump())
    if payload.current_price is not None:
        # O primeiro preço da oferta já entra no histórico, na mesma operação.
        offer.price_history.append(
            PriceHistory(price=payload.current_price, previous_price=payload.previous_price)
        )
    db.add(offer)
    try:
        db.commit()
    except IntegrityError:
        # Dois pedidos iguais chegaram ao mesmo tempo: o banco barrou o segundo.
        db.rollback()
        raise HTTPException(status_code=409, detail=DUPLICATE_MESSAGE)
    db.refresh(offer)
    return offer


@router.get("", response_model=list[OfferRead])
def list_offers(
    status: OfferStatus | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Offer).order_by(Offer.created_at.desc(), Offer.id.desc())
    if status:
        stmt = stmt.where(Offer.status == status.value)
    return list(db.scalars(stmt.limit(limit).offset(offset)).all())


@router.post("/{offer_id}/approve", response_model=OfferRead)
def approve_offer(offer_id: int, db: Session = Depends(get_db)):
    offer = get_offer_or_404(db, offer_id)
    return review_offer(db, offer, approve=True)


@router.post("/{offer_id}/reject", response_model=OfferRead)
def reject_offer(offer_id: int, payload: OfferReview, db: Session = Depends(get_db)):
    offer = get_offer_or_404(db, offer_id)
    return review_offer(db, offer, approve=False, reason=payload.reason)
