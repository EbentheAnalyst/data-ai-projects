import csv, sys
from decimal import Decimal as D
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
import local_check, make_company


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    folder = tmp_path_factory.mktemp("company")
    make_company.make(folder)
    return folder


def rows(path): return list(csv.DictReader(open(path, encoding="utf-8")))


def test_amounts_are_stored_the_way_sap_does():
    assert make_company.to_sap(D("10000"), "JPY") == D("100.00")
    assert make_company.to_sap(D("10.000"), "KWD") == D("100.00")
    assert make_company.to_sap(D("100.00"), "CAD") == D("100.00")


def test_a_minus_rate_divides():
    table = {("KWD", 1): (D("-0.25"), 1, 1), ("JPY", 1): (D("0.90"), 100, 1)}
    january = make_company.date(2026, 1, 5)
    assert make_company.to_cad(D("10"), "KWD", january, table) == D("40.00")
    assert make_company.to_cad(D("10000"), "JPY", january, table) == D("90.00")


def test_all_six_rules_give_the_books(out):
    sap = local_check.Files(out)
    book = sum(D(r["amount_cad"]) for r in rows(out / "books/order_lines.csv") if r["order_date"] <= "2026-11-30")
    assert sap.total(True, True, True, True, True, True) == book
    for off in range(6):
        assert sap.total(*[i != off for i in range(6)]) != book


def test_debits_equal_credits(out):
    side = {"S": D(0), "H": D(0)}
    for r in rows(out / "landing/bseg/full_2026-11-30.csv"): side[r["SHKZG"]] += D(r["WRBTR"])
    assert side["S"] == side["H"]
