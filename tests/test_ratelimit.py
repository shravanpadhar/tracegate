import pytest
from conftest import completion, make_settings

from tracegate.llm.errors import BudgetExhausted
from tracegate.llm.ratelimit import TokenBucket


def test_bucket_spaces_calls():
    now, slept = [0.0], []

    def sleep(s):
        slept.append(s)
        now[0] += s

    bucket = TokenBucket(12, clock=lambda: now[0], sleep=sleep)
    for _ in range(3):
        bucket.acquire()
    assert slept == [5.0, 5.0]


@pytest.mark.parametrize("kwargs,settings", [
    ({}, {"gemini_daily_budget": 1}),
    ({"live_budget": 1}, {}),
])
def test_budget_raises_before_the_network(make_client, kwargs, settings):
    hits = []

    def handler(request):
        hits.append(1)
        return completion({"role": "assistant", "content": "x"})

    client = make_client(handler, make_settings(**settings), **kwargs)
    client.chat([{"role": "user", "content": "one"}])
    with pytest.raises(BudgetExhausted):
        client.chat([{"role": "user", "content": "two"}])
    assert len(hits) == 1
