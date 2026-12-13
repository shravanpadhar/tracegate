"""Per-provider token bucket (RPM) and daily budget."""
import time
from collections.abc import Callable

from .errors import BudgetExhausted
from .providers import usage_day


class TokenBucket:
    """Capacity 1, refilled `rpm` times a minute, so calls are evenly spaced and never burst."""

    def __init__(self, rpm: int, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self.interval = 60.0 / max(rpm, 1)
        self.clock, self.sleep = clock, sleep
        self.next_free = 0.0

    def acquire(self) -> float:
        now = self.clock()
        wait = max(0.0, self.next_free - now)
        if wait:
            self.sleep(wait)
        self.next_free = max(now, self.next_free) + self.interval
        return wait


class DailyBudget:
    def __init__(self, store, provider: str, limit: int):
        self.store, self.provider, self.limit = store, provider, limit

    def check(self) -> None:
        if self.store.used(usage_day(self.provider), self.provider) >= self.limit:
            raise BudgetExhausted(f"{self.provider} daily budget of {self.limit} calls reached")

    def record(self, model: str) -> None:
        self.store.add_use(usage_day(self.provider), self.provider, model)
