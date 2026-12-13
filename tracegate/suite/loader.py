import json
from pathlib import Path

from ..config import ROOT
from .schema import Case

CASES_PATH = ROOT / "data" / "suite" / "cases.jsonl"


def load_cases(path: Path = CASES_PATH) -> list[Case]:
    return [Case(**json.loads(line)) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def suite_version(path: Path = CASES_PATH) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:12]


def select_cases(cases: list[Case], ids: list[str] | None = None, tags: list[str] | None = None,
                 subset: str | None = None, limit: int | None = None) -> list[Case]:
    if ids:
        cases = [c for c in cases if c.id in ids]
    if tags:
        cases = [c for c in cases if set(tags) & set(c.tags)]
    if subset:
        if not subset.startswith("strat"):
            raise ValueError("subset must look like strat40")
        cases = stratified(cases, int(subset[5:]))
    return cases[:limit] if limit else cases


def stratified(cases: list[Case], size: int) -> list[Case]:
    """Proportional sample per template (largest remainder), taking the first cases of each."""
    groups: dict[str, list[Case]] = {}
    for c in cases:
        groups.setdefault(c.template, []).append(c)
    exact = {t: len(g) * size / len(cases) for t, g in groups.items()}
    take = {t: int(x) for t, x in exact.items()}
    for t in sorted(exact, key=lambda t: exact[t] - take[t], reverse=True)[: size - sum(take.values())]:
        take[t] += 1
    return [c for t, g in groups.items() for c in g[: take[t]]]
