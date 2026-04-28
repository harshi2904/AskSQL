from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AskSQL"
    environment: str = "development"
    database_url: str
    readonly_database_url: str | None = None
    openai_api_key: str | None = None
    llm_provider: str = "offline"
    openai_model: str = "gpt-4o"
    ollama_model: str = "qwen2.5-coder:1.5b"
    ollama_num_predict: int = 160
    ollama_keep_alive: str = "30m"
    embedding_model: str = "text-embedding-3-small"
    chroma_dir: str = "./.chroma"
    max_retries: int = 2
    query_timeout_ms: int = 8000
    max_rows: int = 100
    cors_origins: str = "http://localhost:5173"

    model_config = SettingsConfigDict(env_file=(".env", "../.env"), env_file_encoding="utf-8")

    @property
    def effective_readonly_database_url(self) -> str:
        return self.readonly_database_url or self.database_url

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
