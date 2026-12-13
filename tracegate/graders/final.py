"""Final-answer checks: numeric tolerance, status match, mentions, refusal, judge."""
import re

from ..suite.schema import Case, norm


def _text(value: str) -> str:
    value = norm(value).replace(",", "")
    return re.sub(r"\bone\b", "1", value)


def mentions(answer: str, fact: str) -> bool:
    answer, fact = _text(answer), _text(fact)
    if fact.isdigit():
        return re.search(rf"(?<!\d){fact}(?!\d)", answer) is not None
    return fact in answer or fact.replace(" ", "") in answer.replace(" ", "")


def check_final(case: Case, final: dict | None, verdict: dict | None = None) -> tuple[bool, float]:
    """Returns (ok, score in 0..1). `verdict` is the judge result for judge-type cases."""
    expected = case.expected_answer
    if not final or final.get("status") != expected["status"]:
        return False, 0.0
    text = final.get("answer_text") or ""
    ok = True
    if expected.get("value") is not None:
        value = final.get("value")
        ok = value is not None and abs(value - expected["value"]) <= expected.get("tol", 0.01) + 1e-9
        currency, given = expected.get("currency"), (final.get("currency") or "").strip().upper()
        if ok and currency and given != currency:
            ok = not given and currency == "INR"  # the store prices in INR
    elif expected["status"] == "not_found":
        ok = final.get("value") is None
    if expected["type"] == "status":
        word = expected["contains"]
        pattern = "cancell?ed" if word == "cancelled" else word
        low = _text(text)
        ok = bool(re.search(rf"\b{pattern}\b", low)) and not re.search(rf"\bnot (yet )?(been )?{pattern}\b", low)
    if expected["type"] == "judge":
        ok = all(mentions(text, m) for m in expected["must_mention"]) and bool(verdict and verdict["pass"])
        return ok, (verdict["score"] / 5 if verdict else 0.0)
    return ok, float(ok)
