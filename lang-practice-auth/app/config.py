from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str
    DB_SCHEMA: str = "auth"
    SECRET_KEY: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    USER_GRPC_ADDRESS: str = "user-service:50052"

    model_config = {"env_file": ".env"}


settings = Settings()
