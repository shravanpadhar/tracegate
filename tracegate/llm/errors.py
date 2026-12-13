class LLMError(Exception):
    """Base class for LLM call failures."""


class RateLimited(LLMError):
    pass


class ProviderDown(LLMError):
    pass


class BadToolJSON(LLMError):
    pass


class BudgetExhausted(LLMError):
    """Daily or per-run live-call budget reached; raised before any network call."""


class CacheMiss(BudgetExhausted):
    """No cached response and no live call is possible (replay mode or no API keys)."""
