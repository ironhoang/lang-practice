from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    AUTH_GRPC_ADDRESS: str = "auth-service:50051"
    AUTH_SERVICE_URL: str = "http://auth-service:8001"
    USER_SERVICE_URL: str = "http://user-service:8002"
    CATALOG_SERVICE_URL: str = "http://catalog-service:8003"
    PROGRESS_SERVICE_URL: str = "http://progress-service:8004"
    AUDIO_SERVICE_URL: str = "http://audio-service:8005"

    model_config = {"env_file": ".env"}


settings = Settings()
