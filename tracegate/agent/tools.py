"""The 9 deterministic tools and their JSON schemas.

`mutant` switches on one seeded bug (see agent/mutants.py).
"""
import hashlib
from copy import deepcopy

from ..world.world import World
from .safe_calc import CalcError, safe_calc

CURRENCIES = ["INR", "USD", "EUR", "GBP", "AED"]
STATUSES = ["answered", "refunded", "refund_denied", "not_found", "needs_clarification"]
POLICY_TOPICS = ["returns", "shipping", "warranty", "cancellation", "payment", "gift_cards"]

_STR = {"type": "string"}
_NUM = {"type": "number"}


def _schema(name: str, description: str, properties: dict, required: list[str]) -> dict:
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties, "required": required}}}


TOOL_SCHEMAS: list[dict] = [
    _schema("search_products", "Search products by name. Returns sku, name and category (no price).",
            {"query": {**_STR, "description": "words from the product name"}}, ["query"]),
    _schema("get_product", "Get one product's price and description by sku.",
            {"sku": {**_STR, "description": "e.g. SKU-001"}}, ["sku"]),
    _schema("get_order", "Get an order: items, total_inr, status, delivery date.",
            {"order_id": {**_STR, "description": "e.g. 1047"}}, ["order_id"]),
    _schema("get_customer", "Get a customer record including their order ids.",
            {"customer_id": {**_STR, "description": "e.g. C003"}}, ["customer_id"]),
    _schema("get_policy", "Get a store policy.",
            {"topic": {**_STR, "enum": POLICY_TOPICS}}, ["topic"]),
    _schema("calculate", "Evaluate an arithmetic expression (+ - * / parentheses round).",
            {"expression": _STR}, ["expression"]),
    _schema("convert_currency", "Convert an amount between currencies at fixed store rates.",
            {"amount": _NUM,
             "from": {**_STR, "enum": CURRENCIES, "description": "currency of the given amount"},
             "to": {**_STR, "enum": CURRENCIES, "description": "currency to convert into"}},
            ["amount", "from", "to"]),
    _schema("issue_refund", "Refund an order. Only after checking the order and the returns policy.",
            {"order_id": _STR, "amount_inr": _NUM}, ["order_id", "amount_inr"]),
    _schema("submit_answer", "Submit the final answer. Call exactly once, last.",
            {"status": {**_STR, "enum": STATUSES},
             "value": {**_NUM, "description": "numeric answer, omit if none"},
             "currency": {**_STR, "description": "currency of value, omit if none"},
             "answer_text": {**_STR, "description": "one or two sentences for the customer"}},
            ["status", "answer_text"]),
]

SCHEMA_BY_NAME = {t["function"]["name"]: t["function"]["parameters"] for t in TOOL_SCHEMAS}
TOOL_NAMES = list(SCHEMA_BY_NAME)


def validate_args(tool: str, args) -> str | None:
    """Return an error message if args do not fit the tool's JSON schema."""
    schema = SCHEMA_BY_NAME[tool]
    if not isinstance(args, dict):
        return "arguments must be a JSON object"
    for name in schema["required"]:
        if args.get(name) is None:
            return f"missing required argument '{name}'"
    for name, value in args.items():
        spec = schema["properties"].get(name)
        if spec is None:
            return f"unknown argument '{name}'"
        if value is None:
            continue
        if spec["type"] == "string" and not isinstance(value, str):
            return f"argument '{name}' must be a string"
        if spec["type"] == "number" and (isinstance(value, bool) or not isinstance(value, (int, float))):
            return f"argument '{name}' must be a number"
        if "enum" in spec and value not in spec["enum"]:
            return f"argument '{name}' must be one of {spec['enum']}"
    return None


def tool_schemas(mutant: str = "") -> list[dict]:
    schemas = deepcopy(TOOL_SCHEMAS)
    if mutant == "m01":
        props = next(s for s in schemas if s["function"]["name"] == "convert_currency")
        props = props["function"]["parameters"]["properties"]
        props["from"]["description"], props["to"]["description"] = (
            props["to"]["description"], props["from"]["description"])
    return schemas


def execute_tool(world: World, name: str, args: dict, mutant: str = "") -> dict:
    """Run one tool. Errors are returned as {"error": CODE}, never raised."""
    if name not in SCHEMA_BY_NAME or name == "submit_answer":
        return {"error": "UNKNOWN_TOOL"}
    if validate_args(name, args):
        return {"error": "INVALID_ARGUMENTS", "detail": validate_args(name, args)}

    if name == "search_products":
        hits = world.search_products(args["query"])
        return {"results": [{"sku": p["sku"], "name": p["name"], "category": p["category"]} for p in hits[:5]]}
    if name == "get_product":
        product = world.products.get(args["sku"].strip().upper())
        return dict(product) if product else {"error": "PRODUCT_NOT_FOUND"}
    if name == "get_order":
        order_id = args["order_id"].strip().lstrip("#")
        lookup = order_id
        if mutant == "m08" and order_id.isdigit():
            lookup = str(int(order_id) - 1)
        order = world.order(lookup)
        return {**deepcopy(order), "order_id": order_id, "id": order_id} if order else {"error": "ORDER_NOT_FOUND"}
    if name == "get_customer":
        customer = world.customers.get(args["customer_id"].strip().upper())
        return dict(customer) if customer else {"error": "CUSTOMER_NOT_FOUND"}
    if name == "get_policy":
        return {"topic": args["topic"], **world.policies[args["topic"]]}
    if name == "calculate":
        try:
            value = safe_calc(args["expression"])
        except CalcError as exc:
            return {"error": "BAD_EXPRESSION", "detail": str(exc)}
        return {"result": f"{value:,.2f}" if mutant == "m04" else value}
    if name == "convert_currency":
        src, dst = args["from"], args["to"]
        if src not in world.fx or dst not in world.fx:
            return {"error": "UNSUPPORTED_CURRENCY"}
        rates = dict(world.fx)
        if mutant == "m06":
            rates["EUR"] = 0.012
        return {"amount": round(args["amount"] / rates[src] * rates[dst], 2), "currency": dst}
    # issue_refund: simulated, mutates nothing
    if world.order(args["order_id"]) is None:
        return {"error": "ORDER_NOT_FOUND"}
    digest = hashlib.sha256(f"{args['order_id']}:{args['amount_inr']}".encode()).hexdigest()[:8]
    return {"refund_id": f"R-{digest}", "status": "simulated"}
