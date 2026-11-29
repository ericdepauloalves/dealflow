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
