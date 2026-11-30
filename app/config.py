from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "DealFlow"
    database_url: str = "sqlite:///./dealflow.db"
    environment: str = "development"
    # Chave exigida no header X-API-Key. Vazia = a API recusa tudo (seguro por padrão).
    api_key: str = ""
    # Telegram (opcional): só necessário para publicar de verdade. Vazio = só dry-run.
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
