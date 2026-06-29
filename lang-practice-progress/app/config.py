from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str
    DB_SCHEMA: str = "progress"

    model_config = {"env_file": ".env"}


settings = Settings()
