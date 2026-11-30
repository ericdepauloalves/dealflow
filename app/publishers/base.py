from typing import Protocol

from app.models import Offer


class Publisher(Protocol):
    """Contrato comum para os canais de distribuição."""

    name: str

    def publish(self, offer: Offer, text: str) -> str:
        """Envia o texto já pronto de uma oferta aprovada e retorna o ID da mensagem no canal.

        Deve levantar `PublishError` (app.exceptions) em caso de falha, com uma mensagem
        que NUNCA contenha tokens ou outros segredos.
        """
        ...
