from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / '.env', extra='ignore')
    ollama_base_url: str = 'http://127.0.0.1:11434'
    ollama_model: str = 'qwen3:4b'
    ollama_timeout_seconds: int = 180
    # Output budgets: fewer generated tokens usually mean shorter local inference time.
    ollama_question_tokens: int = 220
    ollama_summary_tokens: int = 450
    ollama_general_tokens: int = 240
    ollama_question_context: int = 4096
    ollama_summary_context: int = 6144
    ollama_general_context: int = 3072
    embedding_model: str = 'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
    max_upload_mb: int = 15
    max_cosine_distance: float = 0.45
    data_dir: Path = BASE_DIR / 'data'


@lru_cache
def get_settings() -> Settings:
    return Settings()
