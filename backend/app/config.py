from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    database_url: str
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    embed_token_expire_minutes: int = 15
    cors_origins: str = "http://localhost:3333"
    geocoder_user_agent: str = "job-site-mileage-tracker/1.0"
    mapbox_token: str | None = None
    api_key_pepper: str = ""  # Additional secret for API key hashing
    webhook_secret_pepper: str = ""  # Additional secret for webhook signing

    model_config = {"env_file": ".env", "extra": "ignore"}

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
