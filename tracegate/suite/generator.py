"""Builds data/suite/cases.jsonl from templates + oracle, and validates it."""
import json
from collections import Counter
from pathlib import Path

import yaml

from ..config import ROOT
from ..world.seed import build_world
from ..world.world import World, get_world
from .loader import CASES_PATH, load_cases
from .oracle import solve
from .schema import Case
from .templates import COUNTS, CRITICAL, DIFFICULTY, SLUG, TAGS, build_params

MANUAL_PATH = ROOT / "data" / "suite" / "manual_cases.yaml"


def make_case(world: World, template: str, number: int, params: dict, question: str,
              extra_tags: tuple = ()) -> Case:
    truth = solve(world, template, params)
    truth.pop("path")
    truth.pop("final")
    return Case(id=f"{template}-{SLUG[template]}-{number:03d}", template=template,
                tags=[*TAGS[template], *extra_tags], difficulty=DIFFICULTY[template],
                critical=template in CRITICAL, question=question, params=params, **truth)


def generate_cases(world: World | None = None) -> list[Case]:
    world = world or get_world()
    slots = build_params(world)
    manual = {}
    if MANUAL_PATH.exists():
        for entry in yaml.safe_load(MANUAL_PATH.read_text(encoding="utf-8")) or []:
            manual[(entry["template"], entry["number"])] = entry["question"]
    cases = []
    for template, count in COUNTS.items():
        for number, (params, question) in enumerate(slots[template][:count], start=1):
            override = manual.get((template, number))
            tags = ("adversarial",) if override else ()
            if override:
                question = override.format(**params)
            cases.append(make_case(world, template, number, params, question, tags))
    return cases


def write_cases(cases: list[Case], path: Path = CASES_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(c.model_dump(), ensure_ascii=False) for c in cases]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return path


def validate(path: Path = CASES_PATH) -> tuple[list[str], dict]:
    """Re-run the oracle on every committed case. Returns (errors, counts)."""
    errors: list[str] = []
    on_disk = json.loads((ROOT / "data" / "world.json").read_text(encoding="utf-8"))
    if on_disk != json.loads(json.dumps(build_world())):
        errors.append("data/world.json differs from the seeded generator")
    world = World(on_disk)
    cases = load_cases(path)
    for case_id, n in Counter(c.id for c in cases).items():
        if n > 1:
            errors.append(f"duplicate id {case_id}")
    for case in cases:
        try:
            truth = solve(world, case.template, case.params)
        except (KeyError, ValueError) as exc:
            errors.append(f"{case.id}: oracle failed: {exc}")
            continue
        truth.pop("path")
        truth.pop("final")
        fresh = Case(**{**case.model_dump(), **truth})
        if fresh.model_dump() != case.model_dump():
            errors.append(f"{case.id}: expected answer or calls differ from the oracle")
    per_template = Counter(c.template for c in cases)
    for template, count in COUNTS.items():
        if per_template[template] != count:
            errors.append(f"{template}: {per_template[template]} cases, expected {count}")
    counts = {"total": len(cases), "critical": sum(c.critical for c in cases),
              "templates": dict(per_template), "tags": dict(Counter(t for c in cases for t in c.tags))}
    return errors, counts
