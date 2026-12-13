"""Loads data/world.json and offers pure lookup functions."""
import json
from datetime import date
from functools import lru_cache

from ..config import ROOT


class World:
    def __init__(self, data: dict):
        self.data = data
        self.today = date.fromisoformat(data["today"])
        self.fx = data["fx_per_inr"]
        self.policies = data["policies"]
        self.products = {p["sku"]: p for p in data["products"]}
        self.orders = {o["id"]: o for o in data["orders"]}
        self.customers = {c["id"]: c for c in data["customers"]}

    def search_products(self, query: str) -> list[dict]:
        words = query.lower().split()
        if not words:
            return []
        return [p for p in self.products.values()
                if all(w.rstrip("s") in p["name"].lower() for w in words)]

    def order(self, order_id: str) -> dict | None:
        return self.orders.get(str(order_id).strip().lstrip("#"))

    def refund_eligibility(self, order_id: str) -> tuple[bool, str]:
        order = self.order(order_id)
        if order is None:
            return False, "order not found"
        rules = self.policies["returns"]
        if order["status"] != "delivered":
            return False, f"order is {order['status']}, not delivered"
        if (self.today - date.fromisoformat(order["delivered_on"])).days > rules["window_days"]:
            return False, "outside the return window"
        if any(i["category"] in rules["non_refundable_categories"] for i in order["items"]):
            return False, "contains a non-refundable item"
        return True, "eligible"


@lru_cache(maxsize=1)
def get_world() -> World:
    return World(json.loads((ROOT / "data" / "world.json").read_text(encoding="utf-8")))
