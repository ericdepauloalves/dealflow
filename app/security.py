import secrets

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

from app.config import settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(provided: str | None = Security(api_key_header)) -> None:
    """Exige o header X-API-Key. Sem chave configurada no servidor, nada é liberado."""
    if not settings.api_key:
        raise HTTPException(status_code=503, detail="API_KEY não configurada no servidor.")
    if not provided or not secrets.compare_digest(provided.encode(), settings.api_key.encode()):
        raise HTTPException(status_code=401, detail="Chave de API ausente ou inválida.")
