from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class OfferStatus(str, Enum):
    PENDING = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    PUBLISHED = "published"
    EXPIRED = "expired"


class Channel(str, Enum):
    TELEGRAM = "telegram"


class PublicationStatus(str, Enum):
    DRY_RUN = "dry_run"      # simulação: o texto foi gerado e guardado, nada foi enviado
    PUBLISHED = "published"  # enviado de verdade
    FAILED = "failed"        # tentativa de envio que falhou


class Offer(Base):
    __tablename__ = "offers"
    # O banco impede duas ofertas iguais da mesma fonte, mesmo se dois pedidos chegarem juntos.
    __table_args__ = (UniqueConstraint("source", "external_id", name="uq_offer_source_external_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    source: Mapped[str] = mapped_column(String(40), index=True)
    external_id: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(300))
    product_url: Mapped[str] = mapped_column(Text)
    affiliate_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Numeric (decimal exato) em vez de Float: sem erros de arredondamento em dinheiro.
    current_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    previous_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="BRL")
    coupon: Mapped[str | None] = mapped_column(String(100), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default=OfferStatus.PENDING.value, index=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    price_history: Mapped[list["PriceHistory"]] = relationship(
        back_populates="offer",
        cascade="all, delete-orphan",
        order_by="PriceHistory.recorded_at, PriceHistory.id",
    )
    publications: Mapped[list["Publication"]] = relationship(
        back_populates="offer",
        cascade="all, delete-orphan",
        order_by="Publication.id",
    )

    @property
    def discount_percent(self) -> float | None:
        if self.current_price is None or not self.previous_price or self.previous_price <= 0:
            return None
        return float(round((1 - self.current_price / self.previous_price) * 100, 1))


class PriceHistory(Base):
    """Uma 'foto' do preço de uma oferta em um momento. Só mudanças de preço viram registro."""

    __tablename__ = "price_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    offer_id: Mapped[int] = mapped_column(ForeignKey("offers.id", ondelete="CASCADE"), index=True)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    # Preço "de" (riscado) que valia nesse momento, se houver.
    previous_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )

    offer: Mapped["Offer"] = relationship(back_populates="price_history")


class Publication(Base):
    """Registro de cada tentativa de publicar uma oferta em um canal (inclusive simulações)."""

    __tablename__ = "publications"
    # Uma oferta só pode ter UMA publicação real por canal. Simulações e falhas podem se repetir.
    __table_args__ = (
        Index(
            "uq_publication_offer_channel_published",
            "offer_id",
            "channel",
            unique=True,
            sqlite_where=text("status = 'published'"),
            postgresql_where=text("status = 'published'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    offer_id: Mapped[int] = mapped_column(ForeignKey("offers.id", ondelete="CASCADE"), index=True)
    channel: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), index=True)
    # ID da mensagem no canal (preenchido só quando foi enviada de verdade).
    external_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    message: Mapped[str] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    offer: Mapped["Offer"] = relationship(back_populates="publications")
