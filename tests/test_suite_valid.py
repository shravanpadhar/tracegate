from tracegate.suite.generator import generate_cases, validate
from tracegate.suite.loader import load_cases, select_cases
from tracegate.suite.schema import matches


def test_committed_suite_is_valid():
    errors, counts = validate()
    assert errors == []
    assert counts["total"] == 120 and counts["critical"] == 36


def test_generate_reproduces_committed_cases():
    assert [c.model_dump() for c in generate_cases()] == [c.model_dump() for c in load_cases()]


def test_stratified_subset():
    subset = select_cases(load_cases(), subset="strat40")
    assert len(subset) == 40 and len({c.template for c in subset}) == 10


def test_matchers():
    assert matches({"eq": "1047"}, "#1047") and not matches({"eq": "1047"}, "1048")
    assert matches({"num": 2499.0, "tol": 0.01}, "2,499") and not matches({"num": 1, "tol": 0}, "x")
    assert matches({"contains": "Bottle"}, "steel water bottles")
    assert matches({"in": ["a", "b"]}, "B") and matches({"any": True}, 0)
    assert not matches({"any": True}, None)
