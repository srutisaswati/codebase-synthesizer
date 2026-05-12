from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Code Knowledge Backend"
    app_env: str = Field(default="development", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    hf_home: str = Field(default="./data/cache/huggingface", alias="HF_HOME")
    hf_hub_cache: str = Field(default="./data/cache/huggingface/hub", alias="HF_HUB_CACHE")

    qwen_model_id: str = Field(default="Qwen/Qwen2.5-Coder-3B-Instruct", alias="QWEN_MODEL_ID")
    qwen_low_memory_model_id: str = Field(default="", alias="QWEN_LOW_MEMORY_MODEL_ID")
    embedding_model_id: str = Field(
        default="BAAI/bge-m3", alias="EMBEDDING_MODEL_ID"
    )

    data_root: str = Field(default="./data", alias="DATA_ROOT")
    repo_root: str = Field(default="./data/repos", alias="REPO_ROOT")
    index_root: str = Field(default="./data/indexes", alias="INDEX_ROOT")
    cache_root: str = Field(default="./data/cache", alias="CACHE_ROOT")
    tmp_root: str = Field(default="./data/tmp", alias="TMP_ROOT")

    sqlite_path: str = Field(default="./data/app.db", alias="SQLITE_PATH")

    qwen_max_input_tokens: int = Field(default=2048, alias="QWEN_MAX_INPUT_TOKENS")
    qwen_max_new_tokens: int = Field(default=384, alias="QWEN_MAX_NEW_TOKENS")
    qwen_temperature: float = Field(default=0.2, alias="QWEN_TEMPERATURE")
    llm_low_memory: bool = Field(default=False, alias="LLM_LOW_MEMORY")
    llm_preload_on_startup: bool = Field(default=True, alias="LLM_PRELOAD_ON_STARTUP")

    chat_retrieval_top_k: int = Field(default=4, alias="CHAT_RETRIEVAL_TOP_K")
    chat_context_max_chunks: int = Field(default=4, alias="CHAT_CONTEXT_MAX_CHUNKS")
    chat_context_max_chars: int = Field(default=12000, alias="CHAT_CONTEXT_MAX_CHARS")
    chat_prompt_token_budget: int = Field(default=1400, alias="CHAT_PROMPT_TOKEN_BUDGET")
    chat_max_new_tokens: int = Field(default=160, alias="CHAT_MAX_NEW_TOKENS")

    llm_low_memory_retrieval_top_k: int = Field(default=3, alias="LLM_LOW_MEMORY_RETRIEVAL_TOP_K")
    llm_low_memory_context_max_chunks: int = Field(default=2, alias="LLM_LOW_MEMORY_CONTEXT_MAX_CHUNKS")
    llm_low_memory_context_max_chars: int = Field(default=4500, alias="LLM_LOW_MEMORY_CONTEXT_MAX_CHARS")
    llm_low_memory_prompt_token_budget: int = Field(default=768, alias="LLM_LOW_MEMORY_PROMPT_TOKEN_BUDGET")
    llm_low_memory_max_new_tokens: int = Field(default=96, alias="LLM_LOW_MEMORY_MAX_NEW_TOKENS")

    embedding_batch_size: int = Field(default=12, alias="EMBEDDING_BATCH_SIZE")
    embedding_max_length: int = Field(default=8192, alias="EMBEDDING_MAX_LENGTH")

    retrieval_top_k: int = Field(default=8, alias="RETRIEVAL_TOP_K")
    max_file_size_bytes: int = Field(default=1024 * 1024, alias="MAX_FILE_SIZE_BYTES")
    cors_allow_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://10.128.0.236:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        alias="CORS_ALLOW_ORIGINS",
    )

    def ensure_dirs(self) -> None:
        for path in [
            self.data_root,
            self.repo_root,
            self.index_root,
            self.cache_root,
            self.tmp_root,
            Path(self.sqlite_path).parent,
        ]:
            Path(path).mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
