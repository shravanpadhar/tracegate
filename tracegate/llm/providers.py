"""All providers speak the OpenAI chat/completions dialect."""
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Provider:
    name: str
    base_url: str
    reset_tz: str  # clock the daily quota resets on


PROVIDERS = {
    "gemini": Provider("gemini", "https://generativelanguage.googleapis.com/v1beta/openai/",
                       "America/Los_Angeles"),
    "groq": Provider("groq", "https://api.groq.com/openai/v1/", "UTC"),
    "openrouter": Provider("openrouter", "https://openrouter.ai/api/v1/", "UTC"),
}


def usage_day(provider: str, now: datetime | None = None) -> str:
    tz = ZoneInfo(PROVIDERS[provider].reset_tz)
    return (now.astimezone(tz) if now else datetime.now(tz)).date().isoformat()


def extra_body(provider: str, model: str) -> dict:
    # gpt-oss is a reasoning model; keep reasoning short so it fits the judge's small max_tokens.
    if provider == "groq" and "gpt-oss" in model:
        return {"reasoning_effort": "low"}
    return {}
