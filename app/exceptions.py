"""Erros do negócio. Não sabem nada de HTTP: quem traduz para código HTTP é a camada da API."""


class DomainError(Exception):
    pass


class OfferAlreadyReviewed(DomainError):
    def __init__(self, offer_id: int):
        super().__init__(f"A oferta {offer_id} já foi revisada.")
        self.offer_id = offer_id
