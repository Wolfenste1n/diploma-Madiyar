"""Application settings.

All values come from environment variables or a `.env` file. Names are the
upper-case form of the field names, for example `LLM_BASE_URL`.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # env_ignore_empty: "KEY=" in .env means "not set", not an empty value that fails validation
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", env_ignore_empty=True)

    app_env: Literal["dev", "test", "prod"] = "dev"
    log_level: str = "INFO"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    admin_token: str = "change-me"
    demo_ui: bool = True

    # Storage
    database_url: str = "sqlite+aiosqlite:///./data/leadagent.db"
    redis_url: str | None = "redis://localhost:6379/0"
    retention_days: int = 90
    # Names, phones and companies of customers who have not written for so long are erased (0 = never).
    personal_data_days: int = 365
    # Short messages sent one after another are answered together after so many seconds of silence (0 = one by one).
    join_messages_s: float = 0
    # One customer may ask the model so many times an hour; then a person is called (0 = no limit).
    max_messages_per_hour: int = 60

    # Language model (local Ollama)
    llm_base_url: str = "http://localhost:11434"
    model_name: str = "qwen3.5:4b"
    model_digest: str | None = None
    llm_timeout_s: float = 30.0
    llm_retries: int = 1
    temperature: float = 0.2
    top_p: float = 0.9
    num_ctx: int = 8192
    num_predict: int = 512
    # Layers of the model on the GPU (Ollama num_gpu); empty = Ollama decides. 99 = all layers.
    llm_num_gpu: int | None = None
    llm_keep_alive: str = "24h"
    llm_think: bool | None = None  # set false for qwen3 and qwen3.5: reasoning before the answer is too slow here
    llm_analysis: bool = False   # a short private analysis before the reply
    max_history: int = 6
    max_reply_chars: int = 700

    # Embeddings and knowledge base
    embed_base_url: str = "http://localhost:11434"
    embed_model: str = "bge-m3"
    embed_on_cpu: bool = True
    embed_timeout_s: float = 60.0
    qdrant_url: str | None = "http://localhost:6333"
    qdrant_path: str | None = None
    kb_alias: str = "kb_current"
    kb_dir: str = "data/kb_demo"
    top_k: int = 3
    min_score: float = 0.35

    # Channels
    telegram_bot_token: str | None = None
    telegram_poll_timeout: int = 25
    telegram_api_base: str = "https://api.telegram.org"
    whatsapp_token: str | None = None
    whatsapp_phone_number_id: str | None = None
    whatsapp_app_secret: str | None = None
    whatsapp_verify_token: str | None = None
    whatsapp_api_version: str = "v23.0"
    graph_api_base: str = "https://graph.facebook.com"

    # CRM and notifications
    crm_adapter: Literal["mock", "bitrix24"] = "mock"
    bitrix24_webhook_url: str | None = None
    bitrix24_manager_user_id: int | None = None
    bitrix24_source_id: str | None = None
    bitrix24_originator_id: str = "leadagent"
    bitrix24_custom_fields: dict[str, str] = Field(default_factory=dict)
    # dialogue state -> lead STATUS_ID, JSON; unset = standard statuses, {} = do not change statuses
    bitrix24_status_map: dict[str, str] | None = None
    # lead: work with leads (Classic CRM mode); deal: deals and contacts (Simple CRM mode);
    # auto: ask the portal once (crm.settings.mode.get)
    bitrix24_entity: Literal["lead", "deal", "auto"] = "lead"
    bitrix24_deal_stage_map: dict[str, str] | None = None
    # progressive: the CRM lead appears with the first useful message and is updated every turn;
    # final: the lead is sent only when the card is confirmed or a manager is needed
    crm_sync_mode: Literal["progressive", "final"] = "progressive"
    crm_max_attempts: int = 3
    mock_crm_path: str | None = "data/mock_crm.jsonl"
    manager_telegram_chat_id: str | None = None

    # Business rules
    qualification_config: str = "config/qualification.yaml"

    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()
