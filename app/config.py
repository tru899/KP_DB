import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    app_title: str = "Flower Marketplace API"
    app_version: str = "1.0.0"

    postgres_host: str = os.getenv("POSTGRES_HOST", "localhost")
    postgres_port: int = int(os.getenv("POSTGRES_PORT", "5432"))
    postgres_db: str = os.getenv("POSTGRES_DB", "flower_marketplace")
    postgres_user: str = os.getenv("POSTGRES_USER", "flower_app_user")
    postgres_password: str

    @property
    def database_url(self) -> str:
        return f"postgresql://{self.postgres_user}:{self.postgres_password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"

settings = Settings()
