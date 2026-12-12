import re
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    app_env: str = "development"
    app_host: Literal["127.0.0.1", "localhost"] = "127.0.0.1"
    app_port: int = Field(8000, ge=1024, le=65535)
    dashboard_port: int = Field(8501, ge=1024, le=65535)
    database_url: str = "sqlite:///./data/agentvault.db"
    agentvault_admin_token: SecretStr = SecretStr("")
    groq_api_key: SecretStr = SecretStr("")
    openrouter_api_key: SecretStr = SecretStr("")
    default_provider: Literal["groq", "openrouter"] = "groq"
    groq_model: str = ""
    openrouter_model: str = ""
    llm_mode: Literal["live", "offline_test"] = "live"
    provider_timeout_seconds: float = Field(45, gt=0, le=120)
    max_model_calls: int = Field(8, ge=1, le=32)
    max_tool_calls: int = Field(12, ge=1, le=64)
    max_handoffs: int = Field(4, ge=0, le=12)
    max_handoff_depth: int = Field(2, ge=0, le=4)
    max_run_seconds: float = Field(120, gt=0, le=600)
    max_output_tokens: int = Field(1024, ge=32, le=8192)
    max_context_messages: int = Field(24, ge=3, le=80)
    max_context_chars: int = Field(32000, ge=4096, le=128000)
    max_concurrent: int = Field(2, ge=1, le=8)
    max_queued: int = Field(8, ge=0, le=50)
    enable_live_evaluation: bool = False
    log_level: str = "INFO"

    @field_validator("llm_mode", mode="before")
    @classmethod
    def lower(cls, v):
        return v.lower()

    @field_validator("log_level")
    @classmethod
    def valid_log_level(cls, v):
        if v.upper() not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("Unknown log level")
        return v.upper()

    @property
    def path(self):
        if not self.database_url.startswith("sqlite:///"):
            raise ValueError("SQLite database URL required")
        return ROOT / self.database_url.removeprefix("sqlite:///")

    def clean(self, value: str):
        for secret in (
            self.agentvault_admin_token,
            self.groq_api_key,
            self.openrouter_api_key,
        ):
            token = secret.get_secret_value()
            if token:
                value = value.replace(token, "[redacted]")
        return re.sub(r"(?i)Bearer\s+[\w.\-]+", "Bearer [redacted]", value)


class Fault(Exception):
    def __init__(self, code, status=422):
        self.code, self.status = code, status
        super().__init__(code)
