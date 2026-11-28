from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.exceptions import OfferAlreadyReviewed
from app.models import Offer, OfferStatus


def review_offer(db: Session, offer: Offer, approve: bool, reason: str | None = None) -> Offer:
    if offer.status != OfferStatus.PENDING.value:
        raise OfferAlreadyReviewed(offer.id)

    offer.status = OfferStatus.APPROVED.value if approve else OfferStatus.REJECTED.value
    offer.rejection_reason = None if approve else (reason or "Rejeitada manualmente")
    offer.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(offer)
    return offer
