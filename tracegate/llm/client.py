"""One OpenAI-compatible client with cache, rate limits, retries and a provider fallback chain."""
import random
import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx

from ..config import Settings
from .cache import MODES, cache_key
from .errors import BudgetExhausted, CacheMiss, LLMError, ProviderDown, RateLimited
from .providers import PROVIDERS, extra_body
from .ratelimit import DailyBudget, TokenBucket

TIMEOUT_S = 30.0
BACKOFF_S = (2, 4, 8, 16)


@dataclass
class LLMResponse:
    message: dict
    provider: str
    model: str
    cached: bool = False
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: int = 0


def _strip_provider_fields(messages: list[dict]) -> list[dict]:
    """Gemini puts thought signatures in `extra_content`; other providers reject unknown fields."""
    out = []
    for m in messages:
        m = {k: v for k, v in m.items() if k != "extra_content"}
        if m.get("tool_calls"):
            m["tool_calls"] = [{k: v for k, v in c.items() if k != "extra_content"} for c in m["tool_calls"]]
        out.append(m)
    return out


class LLMClient:
    def __init__(self, settings: Settings, store, mode: str | None = None, live_budget: int | None = None,
                 transport: httpx.BaseTransport | None = None, fallback: bool = True,
                 max_retries: int = len(BACKOFF_S), sleep: Callable[[float], None] = time.sleep,
                 clock: Callable[[], float] = time.monotonic):
        self.settings, self.store = settings, store
        self.mode = mode or settings.cache_mode
        if self.mode not in MODES:
            raise ValueError(f"cache mode must be one of {MODES}")
        self.live_budget, self.fallback = live_budget, fallback
        self.max_retries, self.sleep, self.clock = max_retries, sleep, clock
        self.http = httpx.Client(timeout=TIMEOUT_S, transport=transport)
        self.buckets: dict[str, TokenBucket] = {}
        self.live_calls = 0
        self.cached_calls = 0

    def primary(self, role: str) -> tuple[str, str]:
        s = self.settings
        return (s.judge_provider, s.judge_model) if role == "judge" else (s.agent_provider, s.agent_model)

    def chain(self, role: str) -> list[tuple[str, str]]:
        chain = [self.primary(role)]
        s = self.settings
        if self.fallback and s.fallback_model and s.fallback_provider != chain[0][0]:
            chain.append((s.fallback_provider, s.fallback_model))
        return chain

    def chat(self, messages: list[dict], tools: list[dict] | None = None, role: str = "agent",
             temperature: float = 0.0, max_tokens: int = 512) -> LLMResponse:
        errors: list[str] = []
        configured = False
        for provider, model in self.chain(role):
            sent = messages if provider == "gemini" else _strip_provider_fields(messages)
            body = {"model": model, "messages": sent, "temperature": temperature, "max_tokens": max_tokens,
                    **extra_body(provider, model)}
            if tools:
                body["tools"] = tools
            key = cache_key({"provider": provider, **body, "tools": tools})
            if self.mode in ("replay", "replay-first"):
                hit = self.store.get(key)
                if hit:
                    self.cached_calls += 1
                    return LLMResponse(hit["message"], provider, model, True,
                                       hit.get("tokens_in", 0), hit.get("tokens_out", 0))
                if self.mode == "replay":
                    continue
            api_key = self.settings.api_key(provider)
            if not api_key:
                errors.append(f"{provider}: not configured")
                continue
            configured = True
            if self.live_budget is not None and self.live_calls >= self.live_budget:
                raise BudgetExhausted(f"live budget of {self.live_budget} calls used up")
            try:
                response = self._call(provider, model, api_key, body)
            except BudgetExhausted:
                raise
            except LLMError as exc:
                errors.append(f"{provider}: {exc}")
                continue
            self.live_calls += 1
            if self.mode != "off":
                self.store.put(key, provider, model, {"message": response.message,
                                                      "tokens_in": response.tokens_in,
                                                      "tokens_out": response.tokens_out})
            return response
        if not configured:
            raise CacheMiss("no cached response and no live provider available")
        raise ProviderDown("; ".join(errors))

    def _call(self, provider: str, model: str, api_key: str, body: dict) -> LLMResponse:
        if provider not in self.buckets:
            self.buckets[provider] = TokenBucket(self.settings.rpm(provider), self.clock, self.sleep)
        budget = DailyBudget(self.store, provider, self.settings.daily_budget(provider))
        url = PROVIDERS[provider].base_url + "chat/completions"
        for attempt in range(self.max_retries + 1):
            budget.check()
            self.buckets[provider].acquire()
            budget.record(model)  # failed attempts count against free quotas too
            started = time.monotonic()
            retry_after = None
            try:
                res = self.http.post(url, json=body, headers={"Authorization": f"Bearer {api_key}"})
            except httpx.HTTPError as exc:
                error: LLMError = ProviderDown(type(exc).__name__)
            else:
                if res.status_code == 200:
                    return self._parse(res, provider, model, int((time.monotonic() - started) * 1000))
                detail = f"HTTP {res.status_code} {res.text[:300]}".replace(api_key, "***")
                if res.status_code == 429:
                    error = RateLimited(detail)
                    retry_after = res.headers.get("retry-after")
                elif res.status_code >= 500:
                    error = ProviderDown(detail)
                else:
                    raise ProviderDown(detail)  # bad key / model / request: retrying will not help
            if attempt == self.max_retries:
                raise error
            delay = BACKOFF_S[min(attempt, len(BACKOFF_S) - 1)] + random.random()
            try:
                delay = max(delay, min(float(retry_after), 60.0))
            except (TypeError, ValueError):
                pass
            self.sleep(delay)
        raise AssertionError("unreachable")

    @staticmethod
    def _parse(res: httpx.Response, provider: str, model: str, latency_ms: int) -> LLMResponse:
        try:
            data = res.json()
            message = data["choices"][0]["message"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ProviderDown("malformed response") from exc
        usage = data.get("usage") or {}
        keep = ("role", "content", "tool_calls", "extra_content")
        message = {k: v for k, v in message.items() if k in keep and v is not None}
        message.setdefault("role", "assistant")
        return LLMResponse(message, provider, model, False, usage.get("prompt_tokens") or 0,
                           usage.get("completion_tokens") or 0, latency_ms)
