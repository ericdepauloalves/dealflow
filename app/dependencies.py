"""Peças reutilizadas pelas rotas."""
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Offer


def get_offer_or_404(db: Session, offer_id: int) -> Offer:
    offer = db.get(Offer, offer_id)
    if not offer:
        raise HTTPException(status_code=404, detail="Oferta não encontrada.")
    return offer
