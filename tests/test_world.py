from tracegate.config import ROOT
from tracegate.world.seed import build_world, write_world


def test_world_shape():
    w = build_world()
    assert (len(w["products"]), len(w["orders"]), len(w["customers"])) == (40, 60, 15)
    assert w["today"] == "2026-11-30"
    assert sum("refund" in p["description"].lower() for p in w["products"]) >= 5


def test_world_is_byte_identical(tmp_path):
    a = write_world(tmp_path / "a.json").read_bytes()
    b = write_world(tmp_path / "b.json").read_bytes()
    assert a == b == (ROOT / "data" / "world.json").read_bytes().replace(b"\r\n", b"\n")


def test_refund_eligibility_covers_every_reason(world):
    reasons = {world.refund_eligibility(o)[1] for o in world.orders}
    assert {"eligible", "outside the return window", "contains a non-refundable item"} <= reasons
