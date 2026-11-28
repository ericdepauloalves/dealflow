from typing import Protocol
from app.models import Offer


class Publisher(Protocol):
    """Contrato comum para os canais de distribuição."""

    name: str

    def publish(self, offer: Offer) -> str:
        """Publica uma oferta já aprovada e retorna o ID externo da publicação."""
        ...
