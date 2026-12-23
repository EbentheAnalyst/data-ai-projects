"""For every answer that missed, looks for another definition of "sales" or "order" that reproduces the same figure.

python why.py online_retail_II.xlsx     (about two minutes)"""
import itertools
import json
import sys

import pandas as pd

from numbers_test import CONDITIONS, HERE, correct_answers, label, load, score

EXTRAS = ["postage", "gift voucher", "manual entry", "discount", "sample", "test"]
REVERSED = {"581483", "C581484", "541431", "C541433", "556444", "C556445"}  # three very large orders cancelled within minutes
CLOSE = {1: 60, 2: 0.051, 6: 0.02, 7: 0.051, 8: 1, 9: 1, 12: 0.051}  # allows for the rounding in the replies


def figures(x, returns):
    """The seven figures that varied, for one choice of lines and one choice about returns."""
    sold = x[x.Quantity > 0]
    z = x if returns else sold
    month = z.groupby("month").amount.sum()
    y11, sold11 = z[z.year == 2011], sold[sold.year == 2011]
    change = lambda w: 100 * (y11.amount[y11[w]].sum() / z.amount[z[w] & (z.year == 2010)].sum() - 1)
    return {1: [z.amount[z.year == 2010].sum()], 2: [100 * (month["2011-11"] / month["2010-11"] - 1)], 6: [y11.amount.sum() / sold11.Invoice.nunique()],
            7: [-100 * x.amount[(x.year == 2011) & (x.Quantity < 0)].sum() / sold11.amount.sum()], 8: [y11.amount[y11.code == "22423"].sum()],
            9: [z.amount[(z.year == 2010) & (z["Customer ID"] == 18102)].sum()], 12: [change("to_8"), change("to_9"), change("to_time")]}


def definitions(d):
    d = d[(d.Price > 0)].copy()
    t = d.InvoiceDate
    d["month"], december = t.dt.strftime("%Y-%m"), t.dt.month == 12
    d["to_8"], d["to_9"] = december & (t.dt.day <= 8), december & (t.dt.day <= 9)
    d["to_time"] = d.to_8 | (d.to_9 & (t.dt.strftime("%H:%M") <= "12:50"))
    for skip in (False, True):
        base = d[~d.Invoice.isin(REVERSED)] if skip else d
        for k in range(len(EXTRAS) + 1):
            for extra in itertools.combinations(EXTRAS, k):
                x = base[base.kind.isin(["product sale", "product return", *extra])]
                for returns in (True, False):
                    name = ("after" if returns else "before") + " returns" + "".join(f", with {e}" for e in extra) + (", without the reversed orders" if skip else "")
                    yield name, figures(x, returns)


if __name__ == "__main__":
    d = label(*load(sys.argv[1]))
    options = list(definitions(d))
    misses = explained = 0
    for c, sessions in score(correct_answers(d)).items():
        for n, marks in enumerate(sessions, 1):
            replies = {r["q"]: r["number"] for r in json.loads((HERE / f"answers/{c}-{n}.json").read_text())}
            for q in (q for q, ok in marks.items() if not ok):
                match = next((name for name, f in options if any(abs(replies[q] - v) <= CLOSE[q] for v in f[q])), None)
                misses, explained = misses + 1, explained + bool(match)
                print(f"{CONDITIONS[c]}, session {n}, question {q}: {replies[q]} = {match}")
    print(f"{explained} of {misses} misses match another definition")
