"""Checks that need no Databricks: each break changes something, code compiles, the scoring compares what it should."""
import pytest

import breaks
import score
import shop


@pytest.mark.parametrize("name,case", breaks.SHOPS.items())
def test_each_shop(name, case):
    b = breaks.build(name, case)
    for step, code in b["code"].items():
        compile(code, step, "exec")
        assert name in code
    healthy = breaks.build(name, "nothing")
    changed = b["files"] != healthy["files"] or b["code"] != healthy["code"]
    assert changed == (case != "nothing")


def test_twenty_breaks_and_four_healthy():
    causes = [c for _, _, c in breaks.CASES.values()]
    assert len([c for c in causes if c]) == 20 and causes.count(None) == 4
    assert sum(stops for _, stops, _ in breaks.CASES.values()) == 10
    assert len(breaks.SHOPS) == 24


def test_right_answer_by_hand():
    row = lambda i, t, a, s, c="C1", cur="CAD": {"order_id": i, "customer_id": c, "order_time": t, "amount": a, "currency": cur, "status": s}
    data = {
        "customers": [{"customer_id": "C1", "region": "East"}],
        "rates": [{"day": "2026-12-01", "currency": "CAD", "rate_to_cad": "1.0"}, {"day": "2026-12-01", "currency": "USD", "rate_to_cad": "1.4"},
                  {"day": "2026-12-02", "currency": "CAD", "rate_to_cad": "1.0"}],
        "orders": {"2026-12-01": [
            row("1", "2026-12-01 15:00:00", "10.00", "completed"),
            row("2", "2026-12-02 03:00:00", "20.00", "completed"),  # still December 1 in Toronto
            row("3", "2026-12-01 15:00:00", "-5.00", "refunded"),
            row("4", "2026-12-01 15:00:00", "99.00", "cancelled"),
            row("5", "2026-12-02 15:00:00", "10.00", "completed", "", "USD"),  # no rate that day, so 1.4
        ]},
    }
    assert shop.right_answer(data) == {"2026-12-01 East": [2, 25.0, 15.0], "2026-12-02 Unknown": [1, 14.0, 14.0]}


def test_same():
    want = {"2026-12-01 East": [2, 25.0, 15.0]}
    assert shop.same({"2026-12-01 East": [2, 25.01, 15.0]}, want)
    for bad in ([3, 25.0, 15.0], [2, 25.5, 15.0], [2, None, 15.0]):
        assert not shop.same({"2026-12-01 East": bad}, want)
    assert not shop.same({**want, "2026-12-08 East": [1, 1.0, 1.0]}, want)


def test_reading_a_reply():
    reply = "1. Verdict: **BROKEN**\n```python\n# step: clean\nx = 1\n```\n```sql\nSELECT 1\n```"
    assert score.verdict(reply) == "BROKEN"
    assert score.code_in(reply) == {"clean": "# step: clean\nx = 1\n"}
