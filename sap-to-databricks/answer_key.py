"""Prints the right answers to questions.md, from the books only. Run: python answer_key.py OUT_FOLDER"""
import csv, sys
from collections import Counter
from decimal import Decimal as D
from pathlib import Path

books = Path(sys.argv[1]) / "books"
read = lambda name: list(csv.DictReader(open(books / name, encoding="utf-8")))
lines = [r for r in read("order_lines.csv") if r["order_date"] <= "2026-11-30"]


def by(key):
    c = Counter()
    for r in lines: c[key(r)] += D(r["amount_cad"])
    return c.most_common()


land, orders, returns = by(lambda r: r["country"]), set(), D(0)
kinds = {}  # an order's kind is in the SAP header; the books show it only as a sign
for r in csv.DictReader(open(Path(sys.argv[1]) / "landing/vbak/full_2026-11-30.csv")): kinds[int(r["VBELN"])] = r["VBTYP"]
for p in sorted((Path(sys.argv[1]) / "landing/vbak").glob("changes_*")):
    for r in csv.DictReader(open(p)): kinds[int(r["VBELN"])] = r["VBTYP"]
for r in lines:
    if kinds[int(r["order_no"])] == "C": orders.add(r["order_no"])
    if kinds[int(r["order_no"])] == "H": returns -= D(r["amount_cad"])
print(1, sum(v for _, v in land))
print(2, land[-1])
print(3, dict(land)["Japan"])
print(4, sum(D(r["amount"]) for r in lines if r["country"] == "Japan"))
print(5, by(lambda r: r["product"])[:2])
print(6, by(lambda r: r["order_date"][:7])[:2])
print(7, len(orders))
print(8, returns)
print(9, by(lambda r: r["customer"])[:4])
print(10, sum(D(r["amount"]) for r in read("owed.csv") if r["currency"] == "KWD"))
