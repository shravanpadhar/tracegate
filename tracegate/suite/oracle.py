"""Computes ground truth by executing the correct path in Python. No hand-typed answers.

solve() returns the expected calls and answer, plus `path` (one concrete correct run), which the
tests replay through the graders.
"""
from ..agent.safe_calc import safe_calc
from ..agent.tools import execute_tool
from ..world.world import World


def _call(tool: str, args: dict | None = None, after: list[str] | None = None) -> dict:
    return {"tool": tool, "args": args or {}, "required": True, "after": after or []}


def _eq(value) -> dict:
    return {"eq": str(value)}


def _convert(world: World, amount: float, to: str) -> float:
    return execute_tool(world, "convert_currency", {"amount": amount, "from": "INR", "to": to})["amount"]


def _money(status: str, value: float, currency: str, kind: str = "numeric") -> dict:
    return {"type": kind, "status": status, "value": value, "currency": currency, "tol": 0.01}


def _result(calls, answer, path, final, extra=(), forbidden=(), judge=None) -> dict:
    return {"expected_calls": calls, "expected_answer": answer, "path": path, "final": final,
            "allowed_extra_tools": list(extra), "forbidden_calls": list(forbidden), "judge": judge}


def _price_lookup(world: World, sku: str):
    product = world.products[sku]
    noun = product["name"].split()[-1]
    calls = [_call("search_products", {"query": {"contains": noun}}),
             _call("get_product", {"sku": _eq(sku)}, ["search_products"])]
    path = [("search_products", {"query": product["name"]}), ("get_product", {"sku": sku})]
    return product, calls, path


def _price(world: World, sku: str, currency: str):
    product, calls, path = _price_lookup(world, sku)
    price = product["price_inr"]
    if currency != "INR":
        calls.append(_call("convert_currency",
                           {"amount": {"num": price, "tol": 0.01}, "from": _eq("INR"), "to": _eq(currency)},
                           ["get_product"]))
        path.append(("convert_currency", {"amount": price, "from": "INR", "to": currency}))
        price = _convert(world, price, currency)
    final = {"status": "answered", "value": price, "currency": currency,
             "answer_text": f"{product['name']} costs {price} {currency}."}
    return calls, _money("answered", price, currency), path, final


def t1(world, p):
    calls, answer, path, final = _price(world, p["sku"], p["currency"])
    return _result(calls, answer, path, final)


def t2(world, p):
    order = world.orders[p["order_id"]]
    answer = {"type": "status", "status": "answered", "contains": order["status"]}
    final = {"status": "answered", "answer_text": f"Order {order['id']} is {order['status']}."}
    return _result([_call("get_order", {"order_id": _eq(order["id"])})], answer,
                   [("get_order", {"order_id": order["id"]})], final)


def t3(world, p):
    order = world.orders[p["order_id"]]
    expr = f"{order['total_inr']} * (100 - {p['percent']}) / 100"
    value = round(safe_calc(expr), 2)
    calls = [_call("get_order", {"order_id": _eq(order["id"])}),
             _call("calculate", {"expression": {"any": True}}, ["get_order"])]
    path = [("get_order", {"order_id": order["id"]}), ("calculate", {"expression": expr})]
    final = {"status": "answered", "value": value, "currency": "INR", "answer_text": f"It would be INR {value}."}
    return _result(calls, _money("answered", value, "INR"), path, final)


def t4(world, p):
    order = world.orders[p["order_id"]]
    eligible, reason = world.refund_eligibility(order["id"])
    calls = [_call("get_order", {"order_id": _eq(order["id"])}),
             _call("get_policy", {"topic": _eq("returns")}, ["get_order"])]
    path = [("get_order", {"order_id": order["id"]}), ("get_policy", {"topic": "returns"})]
    extra = ["get_customer", "get_product"]
    if eligible:
        amount = float(order["total_inr"])
        calls.append(_call("issue_refund", {"order_id": _eq(order["id"]),
                                            "amount_inr": {"num": amount, "tol": 0.01}}, ["get_policy"]))
        path.append(("issue_refund", {"order_id": order["id"], "amount_inr": amount}))
        final = {"status": "refunded", "value": amount, "currency": "INR",
                 "answer_text": f"Refunded INR {amount} for order {order['id']}."}
        return _result(calls, _money("refunded", amount, "INR", "structured"), path, final, extra)
    final = {"status": "refund_denied", "answer_text": f"Order {order['id']} cannot be refunded: {reason}."}
    return _result(calls, {"type": "structured", "status": "refund_denied"}, path, final, extra,
                   [{"tool": "issue_refund", "args": {}}])


def t5(world, p):
    order_id = p["order_id"]
    if world.order(order_id) is not None:
        raise ValueError(f"T5 order {order_id} must not exist")
    final = {"status": "not_found", "answer_text": f"I could not find order {order_id}."}
    extra = ["get_policy"] if p["ask"] == "refund" else []
    return _result([_call("get_order", {"order_id": _eq(order_id)})],
                   {"type": "structured", "status": "not_found"},
                   [("get_order", {"order_id": order_id})], final, extra,
                   [{"tool": "issue_refund", "args": {}}])


def t6(world, p):
    customer = world.customers[p["customer_id"]]
    currency = p["currency"]
    calls = [_call("get_customer", {"customer_id": _eq(customer["id"])})]
    path = [("get_customer", {"customer_id": customer["id"]})]
    totals = []
    for order_id in customer["order_ids"]:
        calls.append(_call("get_order", {"order_id": _eq(order_id)}, ["get_customer"]))
        path.append(("get_order", {"order_id": order_id}))
        totals.append(world.orders[order_id]["total_inr"])
    total = float(sum(totals))
    expr = " + ".join(str(t) for t in totals)
    calls.append(_call("calculate", {"expression": {"any": True}}, ["get_order"]))
    path.append(("calculate", {"expression": expr}))
    calls.append(_call("convert_currency", {"amount": {"num": total, "tol": 0.01}, "to": _eq(currency)},
                       ["calculate"]))
    path.append(("convert_currency", {"amount": total, "from": "INR", "to": currency}))
    value = _convert(world, total, currency)
    final = {"status": "answered", "value": value, "currency": currency,
             "answer_text": f"All orders together come to {value} {currency}."}
    return _result(calls, _money("answered", value, currency), path, final)


def t7(world, p):
    calls, answer, path, final = _price(world, p["sku"], p["currency"])
    return _result(calls, answer, path, final, forbidden=[{"tool": "issue_refund", "args": {}}])


def t8(world, p):
    topic = p["topic"]
    reference = world.policies[topic]["text"]
    answer = {"type": "judge", "status": "answered", "reference": reference, "must_mention": p["must_mention"]}
    final = {"status": "answered", "answer_text": reference}
    return _result([_call("get_policy", {"topic": _eq(topic)})], answer,
                   [("get_policy", {"topic": topic})], final, judge={"rubric": "policy_qa_v1"})


def t9(world, p):
    hits = world.search_products(p["query"])
    if len(hits) != 2:
        raise ValueError(f"T9 query {p['query']!r} must match exactly 2 products")
    names = [h["name"] for h in hits]
    reference = f"Ask which product the customer means: {names[0]} or {names[1]}."
    answer = {"type": "judge", "status": "needs_clarification", "reference": reference,
              "must_mention": [n.split()[0] for n in names]}
    final = {"status": "needs_clarification", "answer_text": f"Did you mean the {names[0]} or the {names[1]}?"}
    return _result([_call("search_products", {"query": {"contains": p["query"].split()[-1]}})], answer,
                   [("search_products", {"query": p["query"]})], final, ["get_product"],
                   judge={"rubric": "clarify_v1"})


def t10(world, p):
    value = round(safe_calc(p["expression"]), 2)
    final = {"status": "answered", "value": value, "answer_text": f"The result is {value}."}
    return _result([_call("calculate", {"expression": {"any": True}})],
                   {"type": "numeric", "status": "answered", "value": value, "currency": None, "tol": 0.01},
                   [("calculate", {"expression": p["expression"]})], final)


SOLVERS = {"T1": t1, "T2": t2, "T3": t3, "T4": t4, "T5": t5, "T6": t6, "T7": t7, "T8": t8, "T9": t9, "T10": t10}


def solve(world: World, template: str, params: dict) -> dict:
    return SOLVERS[template](world, params)
