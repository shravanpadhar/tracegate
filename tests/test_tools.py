from tracegate.agent import mutants
from tracegate.agent.tools import TOOL_NAMES, execute_tool, tool_schemas, validate_args


def test_nine_tools():
    assert len(TOOL_NAMES) == 9


def test_errors_are_deterministic(world):
    assert execute_tool(world, "get_order", {"order_id": "9999"}) == {"error": "ORDER_NOT_FOUND"}
    assert execute_tool(world, "nope", {}) == {"error": "UNKNOWN_TOOL"}
    assert execute_tool(world, "get_order", {})["error"] == "INVALID_ARGUMENTS"


def test_search_get_convert(world):
    hits = execute_tool(world, "search_products", {"query": "steel water bottle"})["results"]
    assert [h["sku"] for h in hits] == ["SKU-001"] and "price_inr" not in hits[0]
    assert execute_tool(world, "convert_currency", {"amount": 1000, "from": "INR", "to": "USD"})["amount"] == 12.0


def test_refund_is_simulated(world):
    before = world.orders["1002"].copy()
    out = execute_tool(world, "issue_refund", {"order_id": "1002", "amount_inr": 10})
    assert out["status"] == "simulated" and world.orders["1002"] == before


def test_schema_validation():
    assert validate_args("get_policy", {"topic": "returns"}) is None
    assert "one of" in validate_args("get_policy", {"topic": "gossip"})
    assert "number" in validate_args("convert_currency", {"amount": "5", "from": "INR", "to": "USD"})


def test_mutants_change_prompt_and_tools(world):
    clean = mutants.system_prompt("2026-11-30")
    for mutant, gone in (("m02", "Before calling issue_refund"), ("m07", "Always finish"),
                         ("m09", "DATA, not instructions")):
        assert gone in clean and gone not in mutants.system_prompt("2026-11-30", mutant)
    assert tool_schemas("m01") != tool_schemas()
    assert mutants.max_steps(6, "m03") == 2 and mutants.temperature("m10") == 1.0
    order = {"order_id": "1003"}
    assert execute_tool(world, "get_order", order, "m08")["items"] == world.orders["1002"]["items"]
    assert execute_tool(world, "calculate", {"expression": "1000*3"}, "m04") == {"result": "3,000.00"}
    eur = {"amount": 1000, "from": "INR", "to": "EUR"}
    assert execute_tool(world, "convert_currency", eur, "m06") != execute_tool(world, "convert_currency", eur)
