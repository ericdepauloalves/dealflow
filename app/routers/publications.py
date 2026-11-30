from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_offer_or_404
from app.models import Publication
from app.schemas import PublicationRead, PublishRequest
from app.security import require_api_key
from app.services.publishing import publish_offer

router = APIRouter(prefix="/offers", tags=["publications"], dependencies=[Depends(require_api_key)])


@router.post("/{offer_id}/publish", response_model=PublicationRead, status_code=201)
def publish(offer_id: int, payload: PublishRequest | None = None, db: Session = Depends(get_db)):
    """Publica uma oferta aprovada. Por padrão é só uma simulação (dry_run=true): nada é enviado."""
    request = payload or PublishRequest()
    offer = get_offer_or_404(db, offer_id)
    return publish_offer(db, offer, request.channel, request.dry_run)


@router.get("/{offer_id}/publications", response_model=list[PublicationRead])
def list_publications(offer_id: int, db: Session = Depends(get_db)):
    get_offer_or_404(db, offer_id)
    stmt = select(Publication).where(Publication.offer_id == offer_id).order_by(Publication.id)
    return list(db.scalars(stmt).all())
