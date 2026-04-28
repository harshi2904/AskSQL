from functools import lru_cache

from langchain_ollama import ChatOllama

from app.config import get_settings


@lru_cache(maxsize=1)
def get_ollama_llm() -> ChatOllama:
    settings = get_settings()
    return ChatOllama(
        model=settings.ollama_model,
        temperature=0,
        keep_alive=settings.ollama_keep_alive,
        num_predict=settings.ollama_num_predict,
        num_ctx=2048,
    )
