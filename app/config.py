from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "DealFlow"
    database_url: str = "sqlite:///./dealflow.db"
    environment: str = "development"
    # Chave exigida no header X-API-Key. Vazia = a API recusa tudo (seguro por padrão).
    api_key: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
