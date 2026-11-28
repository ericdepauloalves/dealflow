from typing import Protocol
from app.schemas import OfferCreate


class MarketplaceConnector(Protocol):
    """Contrato comum. Cada marketplace implementará sua própria autenticação e coleta."""

    name: str

    def search_offers(self, query: str) -> list[OfferCreate]:
        ...
