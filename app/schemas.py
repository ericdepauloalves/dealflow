from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    PlainSerializer,
    TypeAdapter,
    field_validator,
    model_validator,
)

from app.models import Channel

_http_url = TypeAdapter(HttpUrl)


def _validate_url(value: str) -> str:
    return str(_http_url.validate_python(value))


# URL validada como http(s) e guardada como texto simples.
UrlStr = Annotated[str, AfterValidator(_validate_url)]
# Preço de entrada: decimal exato, positivo, no máximo 2 casas.
MoneyIn = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
# Preço de saída: mostrado como número no JSON (o cálculo interno continua exato).
MoneyOut = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]


class OfferCreate(BaseModel):
    source: str = Field(min_length=2, max_length=40)
    external_id: str | None = None
    title: str = Field(min_length=3, max_length=300)
    product_url: UrlStr
    affiliate_url: UrlStr | None = None
    image_url: UrlStr | None = None
    current_price: MoneyIn | None = None
    previous_price: MoneyIn | None = None
    currency: str = Field(default="BRL", min_length=3, max_length=3)
    coupon: str | None = None
    description: str | None = None

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        value = value.strip().upper()
        if not value.isalpha():
            raise ValueError("A moeda deve ter 3 letras (ex.: BRL).")
        return value

    @model_validator(mode="after")
    def check_prices(self):
        if (
            self.current_price is not None
            and self.previous_price is not None
            and self.current_price > self.previous_price
        ):
            raise ValueError("current_price não pode ser maior que previous_price.")
        return self


class OfferReview(BaseModel):
    reason: str | None = None


class OfferRead(BaseModel):
    id: int
    source: str
    external_id: str | None
    title: str
    product_url: str
    affiliate_url: str | None
    image_url: str | None
    current_price: MoneyOut | None
    previous_price: MoneyOut | None
    currency: str
    coupon: str | None
    description: str | None
    status: str
    rejection_reason: str | None
    created_at: datetime
    reviewed_at: datetime | None
    discount_percent: float | None

    model_config = ConfigDict(from_attributes=True)


class PriceObservationCreate(BaseModel):
    price: MoneyIn
    previous_price: MoneyIn | None = None

    @model_validator(mode="after")
    def check_prices(self):
        if self.previous_price is not None and self.price > self.previous_price:
            raise ValueError("price não pode ser maior que previous_price.")
        return self


class PriceHistoryRead(BaseModel):
    id: int
    offer_id: int
    price: MoneyOut
    previous_price: MoneyOut | None
    recorded_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PriceStats(BaseModel):
    offer_id: int
    days: int
    observations: int
    lowest: MoneyOut | None
    highest: MoneyOut | None
    average: MoneyOut | None
    current: MoneyOut | None
    is_lowest_price: bool | None


class PublishRequest(BaseModel):
    channel: Channel = Channel.TELEGRAM
    # Seguro por padrão: sem pedir explicitamente dry_run=false, nada é enviado.
    dry_run: bool = True


class PublicationRead(BaseModel):
    id: int
    offer_id: int
    channel: str
    status: str
    external_id: str | None
    message: str
    error: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
