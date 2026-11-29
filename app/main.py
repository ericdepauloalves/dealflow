from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.db import Base, engine, get_db
from app.exceptions import InconsistentPrice, OfferAlreadyReviewed
from app.models import Offer, OfferStatus, PriceHistory
from app.schemas import (
    OfferCreate,
    OfferRead,
    OfferReview,
    PriceHistoryRead,
    PriceObservationCreate,
    PriceStats,
)
from app.security import require_api_key
from app.services.pricing import price_stats, record_price
from app.services.workflow import review_offer

DUPLICATE_MESSAGE = "Esta oferta já foi cadastrada para essa fonte."


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.3.0",
    description="Central própria de curadoria e distribuição de ofertas.",
    lifespan=lifespan,
)


@app.exception_handler(OfferAlreadyReviewed)
async def offer_already_reviewed_handler(request: Request, exc: OfferAlreadyReviewed):
    return JSONResponse(status_code=409, content={"detail": "Esta oferta já foi revisada."})


@app.exception_handler(InconsistentPrice)
async def inconsistent_price_handler(request: Request, exc: InconsistentPrice):
    return JSONResponse(
        status_code=422,
        content={"detail": "O preço informado é maior que o preço anterior (previous_price). "
                           "Informe também um previous_price atualizado."},
    )


@app.get("/health")
def health():
    return {"status": "ok", "app": settings.app_name}


# Todas as rotas de ofertas exigem a chave de API (header X-API-Key).
router = APIRouter(prefix="/offers", tags=["offers"], dependencies=[Depends(require_api_key)])


def get_offer_or_404(db: Session, offer_id: int) -> Offer:
    offer = db.get(Offer, offer_id)
    if not offer:
        raise HTTPException(status_code=404, detail="Oferta não encontrada.")
    return offer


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


app.include_router(router)
