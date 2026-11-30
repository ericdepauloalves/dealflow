from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.db import Base, engine
from app.errors import register_exception_handlers
from app.models import Offer, PriceHistory, Publication  # noqa: F401  (registra as tabelas no create_all)
from app.routers import offers, prices, publications


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.4.0",
    description="Central própria de curadoria e distribuição de ofertas.",
    lifespan=lifespan,
)

register_exception_handlers(app)


@app.get("/health")
def health():
    return {"status": "ok", "app": settings.app_name}


app.include_router(offers.router)
app.include_router(prices.router)
app.include_router(publications.router)
