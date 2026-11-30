"""Erros do negócio. Não sabem nada de HTTP: quem traduz para código HTTP é a camada da API."""


class DomainError(Exception):
    pass


class OfferAlreadyReviewed(DomainError):
    def __init__(self, offer_id: int):
        super().__init__(f"A oferta {offer_id} já foi revisada.")
        self.offer_id = offer_id


class InconsistentPrice(DomainError):
    """O preço novo é maior que o preço 'de' (previous_price) em vigor."""

    def __init__(self, price, previous_price):
        super().__init__(f"O preço {price} é maior que o preço anterior {previous_price}.")
        self.price = price
        self.previous_price = previous_price


class OfferNotApproved(DomainError):
    """Só ofertas aprovadas (ou já publicadas em outro canal) podem ser publicadas."""

    def __init__(self, offer_id: int, status: str):
        super().__init__(f"A oferta {offer_id} está com status '{status}'.")
        self.offer_id = offer_id
        self.status = status


class OfferAlreadyPublished(DomainError):
    def __init__(self, offer_id: int, channel: str):
        super().__init__(f"A oferta {offer_id} já foi publicada em '{channel}'.")
        self.offer_id = offer_id
        self.channel = channel


class ChannelNotConfigured(DomainError):
    def __init__(self, channel: str):
        super().__init__(f"O canal '{channel}' não está configurado.")
        self.channel = channel


class PublishError(DomainError):
    """Falha ao enviar para o canal. A mensagem é segura para guardar e exibir (sem segredos)."""
