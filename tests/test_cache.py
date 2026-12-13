import pytest
from conftest import completion, make_settings

from tracegate.llm.errors import CacheMiss, ProviderDown

MESSAGES = [{"role": "user", "content": "hi"}]


def server(statuses):
    """Answers with the given status codes in order, then 200."""
    hits = []

    def handler(request):
        hits.append(str(request.url))
        status = statuses[len(hits) - 1] if len(hits) <= len(statuses) else 200
        if status != 200:
            return __import__("httpx").Response(status, text="no")
        return completion({"role": "assistant", "content": "yo"})

    return handler, hits


def test_429_then_200_is_retried(make_client):
    handler, hits = server([429])
    assert make_client(handler).chat(MESSAGES).message["content"] == "yo"
    assert len(hits) == 2


def test_repeated_429_uses_fallback_provider(make_client):
    handler, hits = server([429] * 5)
    res = make_client(handler).chat(MESSAGES)
    assert res.provider == "openrouter" and len(hits) == 6
    assert "openrouter.ai" in hits[-1]


def test_all_providers_down(make_client):
    handler, _ = server([500] * 20)
    with pytest.raises(ProviderDown):
        make_client(handler).chat(MESSAGES)


def test_cache_hit_makes_no_network_call(make_client):
    handler, hits = server([])
    client = make_client(handler)
    first, second = client.chat(MESSAGES), client.chat(MESSAGES)
    assert first.message == second.message and (first.cached, second.cached) == (False, True)
    assert len(hits) == 1 and (client.live_calls, client.cached_calls) == (1, 1)


def test_modes(make_client):
    handler, hits = server([])
    with pytest.raises(CacheMiss):
        make_client(handler, mode="replay").chat(MESSAGES)
    make_client(handler, mode="record").chat(MESSAGES)
    make_client(handler, mode="record").chat(MESSAGES)
    assert len(hits) == 2
    assert make_client(handler, mode="replay").chat(MESSAGES).cached
    make_client(handler, mode="off").chat(MESSAGES)
    assert len(hits) == 3


def test_no_keys_replays_or_misses(make_client):
    handler, hits = server([])
    settings = make_settings(gemini_api_key="", openrouter_api_key="")
    with pytest.raises(CacheMiss):
        make_client(handler, settings).chat(MESSAGES)
    assert hits == []


def test_key_never_appears_in_errors_or_repr(make_client):
    client = make_client(lambda r: __import__("httpx").Response(401, text="bad key test-gemini"), fallback=False)
    with pytest.raises(ProviderDown) as err:
        client.chat(MESSAGES)
    assert "test-gemini" not in str(err.value) and "test-gemini" not in repr(client.settings)


def test_gemini_extra_content_not_sent_to_other_providers(make_client):
    bodies = []

    def handler(request):
        bodies.append(request.content.decode())
        return completion({"role": "assistant", "content": "ok"})

    settings = make_settings(agent_provider="groq", agent_model="m")
    history = [{"role": "assistant", "tool_calls": [{"id": "1", "extra_content": {"google": {}}}]}]
    make_client(handler, settings).chat(history)
    assert "extra_content" not in bodies[0]
