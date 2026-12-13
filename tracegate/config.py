"""Settings from environment variables (and a local .env file). Secrets are masked in repr."""
import os
from pathlib import Path

from pydantic import BaseModel, SecretStr

ROOT = Path(__file__).resolve().parents[1]


def load_dotenv(path: Path | None = None) -> None:
    """Minimal .env loader. Existing environment variables win."""
    path = path or ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if value[:1] in ("'", '"'):
            value = value[1:].split(value[0], 1)[0]
        else:
            value = value.split(" #", 1)[0].strip()
            if value.startswith("#"):
                value = ""
        os.environ.setdefault(key.strip(), value)


class Settings(BaseModel):
    gemini_api_key: SecretStr = SecretStr("")
    groq_api_key: SecretStr = SecretStr("")
    openrouter_api_key: SecretStr = SecretStr("")
    agent_provider: str = "gemini"
    agent_model: str = "gemini-3.5-flash-lite"
    judge_provider: str = "groq"
    judge_model: str = "openai/gpt-oss-20b"
    fallback_provider: str = "openrouter"
    fallback_model: str = ""
    gemini_rpm: int = 12
    gemini_daily_budget: int = 480
    groq_rpm: int = 8
    groq_daily_budget: int = 90
    openrouter_rpm: int = 15
    openrouter_daily_budget: int = 45
    database_url: SecretStr = SecretStr("")
    cache_mode: str = "replay-first"
    live_budget: int = 100
    tracegate_mutant: str = ""
    app_url: str = ""
    playground_daily_cap: int = 40
    playground_per_ip: int = 5
    ip_hash_salt: SecretStr = SecretStr("")

    def api_key(self, provider: str) -> str:
        return getattr(self, f"{provider}_api_key").get_secret_value()

    def rpm(self, provider: str) -> int:
        return getattr(self, f"{provider}_rpm")

    def daily_budget(self, provider: str) -> int:
        return getattr(self, f"{provider}_daily_budget")

    @property
    def db_url(self) -> str:
        return self.database_url.get_secret_value()


def get_settings(dotenv: bool = True) -> Settings:
    if dotenv:
        load_dotenv()
    # Empty strings (e.g. unset GitHub Variables) fall back to defaults.
    values = {name: os.environ[name.upper()] for name in Settings.model_fields if os.environ.get(name.upper())}
    return Settings(**values)
