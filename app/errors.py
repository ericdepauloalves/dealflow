"""Tradução dos erros do negócio (app/exceptions.py) para respostas HTTP."""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.exceptions import (
    ChannelNotConfigured,
    InconsistentPrice,
    OfferAlreadyPublished,
    OfferAlreadyReviewed,
    OfferNotApproved,
    PublishError,
)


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

    @app.exception_handler(OfferNotApproved)
    async def offer_not_approved_handler(request: Request, exc: OfferNotApproved):
        return JSONResponse(
            status_code=409,
            content={"detail": "A oferta precisa estar aprovada para ser publicada (status atual: "
                               + exc.status + ")."},
        )

    @app.exception_handler(OfferAlreadyPublished)
    async def offer_already_published_handler(request: Request, exc: OfferAlreadyPublished):
        return JSONResponse(status_code=409, content={"detail": "Esta oferta já foi publicada neste canal."})

    @app.exception_handler(ChannelNotConfigured)
    async def channel_not_configured_handler(request: Request, exc: ChannelNotConfigured):
        return JSONResponse(
            status_code=503,
            content={"detail": "Canal '" + exc.channel + "' não configurado. Defina TELEGRAM_BOT_TOKEN e "
                               "TELEGRAM_CHAT_ID no .env (ou use dry_run=true)."},
        )

    @app.exception_handler(PublishError)
    async def publish_error_handler(request: Request, exc: PublishError):
        return JSONResponse(status_code=502, content={"detail": str(exc)})
