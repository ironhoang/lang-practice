from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str
    DB_SCHEMA: str = "audio"
    REDIS_URL: str = "redis://localhost:6379/0"
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_BUCKET: str = "user-recordings"
    MINIO_SECURE: bool = False
    WHISPER_MODEL: str = "base"
    WHISPER_LANGUAGE: str = "en"
    LLM_PROVIDER: str = "openai"       # "openai" | "deepseek"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_MODEL: str = "deepseek-chat"

    model_config = {"env_file": ".env"}


settings = Settings()
