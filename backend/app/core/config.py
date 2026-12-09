from pathlib import Path

from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.contracts import ChatConfig, EmbeddingConfig

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        env_ignore_empty=True,
    )
    qdrant_url: str = "http://127.0.0.1:6333"
    data_dir: Path = Field(default=ROOT / "data", validation_alias="ASISTENTE_DATA_DIR")
    openalex_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("GEMINI_API_KEY", "GOOGLE_API_KEY")
    )
    chat_collection: str = Field(
        default="chat_turns", pattern=r"^(chat_turns|test_[a-z0-9_]+_chat_turns)$"
    )
    epo_ops_consumer_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("epo_ops_consumer_key", "EPO_CONSUMER_KEY")
    )
    epo_ops_consumer_secret: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("epo_ops_consumer_secret", "EPO_CONSUMER_SECRET"),
    )
    # Not OLLAMA_HOST: that variable configures the Ollama server's own bind address.
    ollama_base_url: str = Field(
        default="http://127.0.0.1:11434", pattern=r"^https?://[^\s/]+(:\d+)?/?$"
    )
    embedding_device: str = "cpu"
    embedding_threads: int = Field(default=4, ge=1, le=32)

    @field_validator("data_dir")
    @classmethod
    def absolute_data_path(cls, value: Path) -> Path:
        return (ROOT / value).resolve() if not value.is_absolute() else value.resolve()


def embedding_config() -> EmbeddingConfig:
    return EmbeddingConfig.model_validate_json((ROOT / "config/embedding.json").read_text("utf-8"))


def chat_config() -> ChatConfig:
    return ChatConfig.model_validate_json((ROOT / "config/chat.json").read_text("utf-8"))
