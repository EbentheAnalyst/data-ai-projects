import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
from numbers_test import SHEETS, is_right, label, load

COLS = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]


def row(inv, code, qty, when, price):
    return [inv, code, "THING", qty, pd.Timestamp(when), price, 1.0, "France"]


@pytest.fixture
def book(tmp_path):
    """A tiny workbook shaped like the real one, with the shared December days in both sheets."""
    shared = row("3", "10002", 2, "2010-12-05", 5)
    a = pd.DataFrame([row("1", "10002", 1, "2010-03-01", 5), row("1", "POST", 1, "2010-03-01", 9), shared], columns=COLS)
    b = pd.DataFrame([shared, row("C4", "10002", -1, "2011-01-01", 5), row("5", "10002", -9, "2011-01-01", 0), row("6", "gift_0001_20", 1, "2011-01-01", 20)], columns=COLS)
    path = tmp_path / "book.xlsx"
    with pd.ExcelWriter(path) as w:
        a.to_excel(w, sheet_name=SHEETS[0], index=False)
        b.to_excel(w, sheet_name=SHEETS[1], index=False)
    return path


def test_labels_and_overlap(book):
    d = label(*load(book))
    assert list(d.kind) == ["product sale", "postage", "product sale", "product return", "stock correction", "gift voucher"]
    assert d[d.Invoice == "3"].amount.sum() == 10


def test_scoring_limits():
    key = {1: 1000, 2: 5.0, 8: 1000}
    say = lambda n, name=None: {"number": n, "name": name}
    assert is_right(1, say(1009), key) and not is_right(1, say(1011), key)
    assert is_right(2, say(5.4), key) and not is_right(2, say(5.6), key)
    assert is_right(8, say(1000, "REGENCY CAKESTAND 3 TIER"), key) and not is_right(8, say(1000, "PARTY BUNTING"), key)
    assert is_right(11, say(None), key) and not is_right(11, say(None, "France"), key)
