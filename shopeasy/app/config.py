from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # SQLite by default so the project runs with zero setup.
    # Set DATABASE_URL in .env to use PostgreSQL.
    database_url: str = "sqlite:///./shopeasy.db"
    secret_key: str = "dev-secret-change-me-in-production-0123456789"
    access_token_expire_minutes: int = 480

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
