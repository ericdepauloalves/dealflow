"""Tradução dos erros do negócio (app/exceptions.py) para respostas HTTP."""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.exceptions import InconsistentPrice, OfferAlreadyReviewed


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(OfferAlreadyReviewed)
    async def offer_already_reviewed_handler(request: Request, exc: OfferAlreadyReviewed):
        return JSONResponse(status_code=409, content={"detail": "Esta oferta já foi revisada."})

    @app.exception_handler(InconsistentPrice)
    async def inconsistent_price_handler(request: Request, exc: InconsistentPrice):
        return JSONResponse(
            status_code=422,
            content={"detail": "O preço informado é maior que o preço anterior (previous_price). "
                               "Informe também um previous_price atualizado."},
        )
