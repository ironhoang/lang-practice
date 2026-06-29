from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str
    DB_SCHEMA: str = "profile"
    AUTH_GRPC_ADDRESS: str = "auth-service:50051"

    model_config = {"env_file": ".env"}


settings = Settings()
