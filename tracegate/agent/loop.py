"""The agent loop: plain Python, so every step is visible."""
import json
import time

from ..llm.errors import BudgetExhausted, LLMError
from ..trace.models import LLMCall, Step, Trace
from ..world.world import World, get_world
from . import mutants
from .prompts import PROMPT_VERSION
from .tools import execute_tool, tool_schemas, validate_args

MAX_STEPS = 6  # tool calls, not counting submit_answer
PROMPT_RESULT_CHARS = 1500


def _tool_message(call_id: str, content: dict) -> dict:
    return {"role": "tool", "tool_call_id": call_id, "content": json.dumps(content)[:PROMPT_RESULT_CHARS]}


def _parse_arguments(raw: str) -> tuple[dict | None, str | None]:
    try:
        args = json.loads(raw)
    except ValueError as exc:
        return None, str(exc)
    if not isinstance(args, dict):
        return None, "arguments must be a JSON object"
    return args, None


def run_agent(question: str, client, world: World | None = None, case_id: str = "adhoc",
              mutant: str = "", max_steps: int = MAX_STEPS) -> Trace:
    world = world or get_world()
    mutants.check_mutant(mutant)
    limit = mutants.max_steps(max_steps, mutant)
    messages = [{"role": "system", "content": mutants.system_prompt(world.today.isoformat(), mutant)},
                {"role": "user", "content": question}]
    trace = Trace(case_id=case_id, question=question, prompt_version=PROMPT_VERSION,
                  model=client.primary("agent")[1])
    schemas = tool_schemas(mutant)
    repairs = 0

    def stop(reason: str, detail: str | None = None) -> Trace:
        trace.stopped_reason, trace.error_detail, trace.messages = reason, detail, messages
        return trace

    for turn in range(limit + 2):
        try:
            res = client.chat(messages, schemas, role="agent", temperature=mutants.temperature(mutant))
        except BudgetExhausted as exc:
            return stop("budget_exhausted", str(exc))
        except LLMError as exc:
            return stop("provider_error", str(exc))
        trace.llm_calls.append(LLMCall(provider=res.provider, model=res.model, cached=res.cached,
                                       tokens_in=res.tokens_in, tokens_out=res.tokens_out,
                                       latency_ms=res.latency_ms))
        calls = []
        for n, call in enumerate(res.message.get("tool_calls") or []):
            function = call.get("function") or {}
            raw = function.get("arguments") or "{}"
            args, problem = _parse_arguments(raw)
            # Keep the history valid: bad JSON is replaced before it is sent back.
            calls.append(({**call, "id": call.get("id") or f"call_{turn}_{n}", "type": "function",
                           "function": {"name": function.get("name", ""), "arguments": "{}" if problem else raw}},
                          args, raw, problem))
        message = dict(res.message)
        if calls:
            message["tool_calls"] = [c[0] for c in calls]
        messages.append(message)
        if not calls:
            return stop("format_error", "the model answered without calling a tool")

        for call, args, raw, parse_error in calls:
            name = call["function"]["name"]
            if name == "submit_answer":
                problem = parse_error or validate_args(name, args)
                if not problem:
                    trace.final = {k: v for k, v in args.items() if v is not None}
                    return stop("submitted")
                if repairs:
                    return stop("format_error", problem)
                repairs += 1
                messages.append(_tool_message(call["id"], {"error": "BAD_ARGUMENTS", "detail": problem}))
                continue
            if parse_error and not repairs:
                repairs += 1
                messages.append(_tool_message(call["id"], {"error": "BAD_JSON", "detail": parse_error}))
                continue
            if len(trace.steps) >= limit:
                return stop("max_steps")

            started = time.monotonic()
            result = {"error": "BAD_JSON"} if parse_error else execute_tool(world, name, args, mutant)
            error = result.get("error")
            trace.steps.append(Step(idx=len(trace.steps), tool=name, args=raw if parse_error else args,
                                    result=result, error=error,
                                    latency_ms=int((time.monotonic() - started) * 1000)))
            messages.append(_tool_message(call["id"], {} if error and mutant == "m05" else result))

    return stop("max_steps")
