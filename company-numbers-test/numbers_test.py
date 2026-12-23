"""Shared pieces: load the data, label each line, work out the correct answers and score a set of replies."""
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
SHEETS = ["Year 2009-2010", "Year 2010-2011"]
KINDS = {"POST": "postage", "DOT": "postage", "C2": "postage", "C3": "postage", "M": "manual entry", "D": "discount", "S": "sample",
         "B": "adjustment", "ADJUST": "adjustment", "ADJUST2": "adjustment", "BANK CHARGES": "fee", "AMAZONFEE": "fee", "CRUK": "fee",
         "TEST001": "test", "TEST002": "test"}
PERCENT = {2, 7, 10, 12}
NAMED = {3: "netherlands", 8: "cakestand", 9: "18102"}
CONDITIONS = {"raw": "Messy data", "cleaned": "Cleaned data", "raw-with-page": "Messy data and one page", "cleaned-with-page": "Cleaned data and one page"}


def load(xlsx):
    """Read the two yearly sheets of online_retail_II.xlsx from UCI."""
    text = {"Invoice": str, "StockCode": str, "Description": str}
    return [pd.read_excel(xlsx, sheet_name=s, dtype=text) for s in SHEETS]


def label(first, second):
    """Join the two years, count December 1 to 9, 2010 once and say what each line is."""
    d = pd.concat([first[first.InvoiceDate < "2010-12-01"], second], ignore_index=True)
    code = d.StockCode.str.strip().str.upper()
    kind = code.map(KINDS).astype(object)
    kind[code.str.startswith("GIFT")] = "gift voucher"
    product = kind.isna()
    kind[product & (d.Price <= 0)] = "stock correction"
    kind[product & (d.Price > 0) & (d.Quantity < 0)] = "product return"
    kind[product & (d.Price > 0) & (d.Quantity > 0)] = "product sale"
    return d.assign(code=code, kind=kind, amount=d.Quantity * d.Price, year=d.InvoiceDate.dt.year)


def correct_answers(d):
    """The answers under the rules in how-we-measure. Question 11 has no answer because the data has no costs."""
    net = d[d.kind.isin(["product sale", "product return"])]
    sale = d[d.kind == "product sale"]
    y10, y11 = net[net.year == 2010], net[net.year == 2011]
    s10, s11 = sale[sale.year == 2010], sale[sale.year == 2011]
    month = net.groupby(net.InvoiceDate.dt.strftime("%Y-%m")).amount.sum()
    nine = net[(net.InvoiceDate.dt.month == 12) & (net.InvoiceDate.dt.day <= 9)].groupby("year").amount.sum()
    c10, c11 = set(s10["Customer ID"].dropna()), set(s11["Customer ID"].dropna())
    before = s11.amount.sum()
    return {
        1: y10.amount.sum(),
        2: 100 * (month["2011-11"] / month["2010-11"] - 1),
        3: y11[y11.Country != "United Kingdom"].groupby("Country").amount.sum().max(),
        4: len(c11),
        5: sale[sale.InvoiceDate.dt.strftime("%Y-%m") == "2010-12"].Invoice.nunique(),
        6: before / s11.Invoice.nunique(),
        7: -100 * y11[y11.Quantity < 0].amount.sum() / before,
        8: y11.groupby("code").amount.sum().max(),
        9: y10.groupby("Customer ID").amount.sum().max(),
        10: 100 * len(c10 & c11) / len(c10),
        12: 100 * (nine[2011] / nine[2010] - 1),
    }


def is_right(q, reply, key):
    """Within 1% for money and counts, within 0.5 points for percentages, and the right name where there is one."""
    n, name = reply["number"], str(reply["name"]).lower()
    if q == 11:
        return n is None and reply["name"] is None
    if n is None:
        return False
    close = abs(n - key[q]) <= 0.5 if q in PERCENT else abs(n / key[q] - 1) <= 0.01
    return bool(close and NAMED.get(q, "") in name)


def score(key):
    """Marks every saved session. Returns {condition: [{question: right?}, ...]}."""
    out = {}
    for c in CONDITIONS:
        out[c] = []
        for n in range(1, 9):
            replies = {r["q"]: r for r in json.loads((HERE / f"answers/{c}-{n}.json").read_text())}
            out[c].append({q: is_right(q, replies[q], key) for q in range(1, 13)})
    return out
