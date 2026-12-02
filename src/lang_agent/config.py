"""所有設定都從環境變數讀取（見 .env.example），沒設的用預設值。"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def _bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "on")


@dataclass
class Config:
    llm_api_base: str = field(default_factory=lambda: os.environ.get("LLM_API_BASE", "http://localhost:11434/v1"))
    llm_model: str = field(default_factory=lambda: os.environ.get("LLM_MODEL", "dsv4p-qwen3.5:9b"))
    llm_api_key: str = field(default_factory=lambda: os.environ.get("LLM_API_KEY", "not-needed"))
    # 小模型偶爾會無限重複輸出，所以單次輸出與請求時間都要有上限
    max_output_tokens: int = field(default_factory=lambda: _int("MAX_OUTPUT_TOKENS", 4096))
    llm_timeout: int = field(default_factory=lambda: _int("LLM_TIMEOUT", 300))
    # 每個 key 驗證失敗後最多重譯幾次；0 = 只驗證不重試（HW3 對照用）
    max_retries: int = field(default_factory=lambda: _int("MAX_RETRIES", 3))
    # 每批交給模型翻譯的條目數
    batch_size: int = field(default_factory=lambda: _int("BATCH_SIZE", 15))
    # Agent 最多走幾步（LangGraph recursion_limit）
    max_steps: int = field(default_factory=lambda: _int("MAX_STEPS", 300))
    # 是否啟用術語檢索（HW3 對照用）
    use_terms: bool = field(default_factory=lambda: _bool("USE_TERMS", True))
    # chroma | lexical（lexical 不需要 embedding 模型，測試與離線用）
    term_backend: str = field(default_factory=lambda: os.environ.get("TERM_BACKEND", "chroma"))
    assets_dir: str = field(default_factory=lambda: os.environ.get("ASSETS_DIR", "/app/assets"))
    output_dir: str = field(default_factory=lambda: os.environ.get("OUTPUT_DIR", "/app/output"))
    index_dir: str = field(default_factory=lambda: os.environ.get("INDEX_DIR", "/app/index"))
    pack_format: int = field(default_factory=lambda: _int("PACK_FORMAT", 15))  # 1.20.1 = 15
