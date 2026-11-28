import os

# Precisa vir ANTES de importar o app: define a chave usada nos testes.
os.environ["API_KEY"] = "test-key"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app


@pytest.fixture()
def session_factory():
    # Banco temporário só em memória: cada teste começa do zero e nada toca o dealflow.db.
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)


@pytest.fixture()
def client(session_factory):
    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(app)
    test_client.headers["X-API-Key"] = "test-key"
    yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def offer_payload():
    return {
        "source": "loja_x",
        "external_id": "abc-1",
        "title": "Fone Bluetooth",
        "product_url": "https://loja.example.com/produto/1",
        "current_price": "80.00",
        "previous_price": "100.00",
    }
