from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.exceptions import ChannelNotConfigured, OfferAlreadyPublished, OfferNotApproved, PublishError
from app.models import Channel, Offer, OfferStatus, Publication, PublicationStatus
from app.publishers.base import Publisher
from app.publishers.telegram import TelegramPublisher
from app.services.messages import render_offer_text
from app.services.pricing import price_stats

STATS_WINDOW_DAYS = 90


def get_publisher(channel: Channel) -> Publisher:
    """Cria o publisher do canal, ou levanta ChannelNotConfigured se faltar configuração."""
    if channel is Channel.TELEGRAM and settings.telegram_bot_token and settings.telegram_chat_id:
        return TelegramPublisher(settings.telegram_bot_token, settings.telegram_chat_id)
    raise ChannelNotConfigured(channel.value)


def publish_offer(db: Session, offer: Offer, channel: Channel, dry_run: bool = True) -> Publication:
    """Publica (ou simula a publicação de) uma oferta aprovada.

    - dry_run=True: gera e guarda o texto, sem enviar nada. A oferta continua como está.
    - dry_run=False: envia de verdade. Em caso de sucesso a oferta vira 'published';
      em caso de falha a tentativa é registrada e o erro é repassado (a oferta continua 'approved').
    """
    if offer.status not in (OfferStatus.APPROVED.value, OfferStatus.PUBLISHED.value):
        raise OfferNotApproved(offer.id, offer.status)

    text = render_offer_text(offer, price_stats(db, offer, STATS_WINDOW_DAYS))

    if dry_run:
        return _save(db, Publication(
            offer_id=offer.id, channel=channel.value, status=PublicationStatus.DRY_RUN.value, message=text,
        ))

    already = db.scalar(select(Publication.id).where(
        Publication.offer_id == offer.id,
        Publication.channel == channel.value,
        Publication.status == PublicationStatus.PUBLISHED.value,
    ))
    if already is not None:
        raise OfferAlreadyPublished(offer.id, channel.value)

    publisher = get_publisher(channel)
    try:
        external_id = publisher.publish(offer, text)
    except PublishError as exc:
        _save(db, Publication(
            offer_id=offer.id, channel=channel.value, status=PublicationStatus.FAILED.value,
            message=text, error=str(exc),
        ))
        raise

    offer.status = OfferStatus.PUBLISHED.value
    return _save(db, Publication(
        offer_id=offer.id, channel=channel.value, status=PublicationStatus.PUBLISHED.value,
        external_id=external_id, message=text,
    ))


def _save(db: Session, publication: Publication) -> Publication:
    db.add(publication)
    db.commit()
    db.refresh(publication)
    return publication
