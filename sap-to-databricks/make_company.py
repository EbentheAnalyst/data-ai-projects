"""Makes a small furniture company, writes down its books, then stores the same business the way SAP does.

Everything is invented: customers, products, prices and exchange rates. The table and field names are SAP's.
Run: python make_company.py OUT_FOLDER
"""
import csv, random, sys
from datetime import date, timedelta
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path

LIVE, TRAINING = "100", "900"
CENT = D("0.01")
# company code: country, name, currency, decimals the currency really has, share of orders
COMPANIES = {"1000": ("CA", "Canada", "CAD", 2, 36), "2000": ("US", "United States", "USD", 2, 28), "3000": ("DE", "Germany", "EUR", 2, 15),
             "4000": ("JP", "Japan", "JPY", 0, 18), "5000": ("KW", "Kuwait", "KWD", 3, 3)}
DECIMALS = {c[2]: c[3] for c in COMPANIES.values()}
# Made-up monthly rates to Canadian dollars, as SAP keeps them: (stored rate, from-units, to-units). A minus sign means "read it the other way round".
START = {"USD": (D("1.37"), 1, 1), "EUR": (D("1.59"), 1, 1), "JPY": (D("0.92"), 100, 1), "KWD": (D("-0.224"), 1, 1)}
WORDS = [("Chair", "Stuhl", "Chaise", "椅子"), ("Desk", "Schreibtisch", "Bureau", "机"), ("Lamp", "Lampe", "Lampe", "ランプ"), ("Shelf", "Regal", "Étagère", "棚"), ("Table", "Tisch", "Table", "テーブル"), ("Cabinet", "Schrank", "Armoire", "キャビネット")]
NAMES = ["Aspen", "Birch", "Cedar", "Elm", "Hazel", "Juniper", "Larch", "Maple", "Oak", "Willow"]
FIRST = ["North", "Harbour", "Summit", "River", "Bright", "Stone", "Lake", "Silver", "Green", "Union"]
SECOND = ["Office", "Hotels", "Clinics", "Schools", "Retail", "Studios", "Partners", "Interiors", "Foods", "Logistics"]


def q(x, places): return x.quantize(D(1).scaleb(-places), ROUND_HALF_UP)
def to_sap(amount, cur): return amount.scaleb(DECIMALS[cur] - 2).quantize(CENT)  # SAP keeps the digits and always writes two decimals
def pad(n, width): return str(n).zfill(width)
def ymd(d): return d.strftime("%Y%m%d")


def rates():
    r, out = random.Random(3), {}
    for cur, (rate, f, t) in START.items():
        for m in range(1, 13):
            rate = q(rate * D(str(round(1 + r.uniform(-.012, .012), 4))), 5)
            out[cur, m] = (rate, f, t)
    return out


def to_cad(amount, cur, when, table):
    if cur == "CAD": return amount
    rate, f, t = table[cur, when.month]
    return q(amount / f * t * rate if rate > 0 else amount / f * t / -rate, 2)


def business(orders=40000):
    """The company in plain terms. Each order line carries its history: what it was on November 30 and what happened after."""
    r = random.Random(34)
    codes, weights = list(COMPANIES), [c[4] for c in COMPANIES.values()]
    products = [dict(no=100000 + i, names=tuple(f"{n} {w}" for w in WORDS[i % 6]), price=D(r.randrange(60, 1400))) for i, n in enumerate(n for n in NAMES for _ in range(6))]
    customers, no = [], 20000
    for code in codes:
        for i in range(max(40, COMPANIES[code][4] * 14)):
            customers.append(dict(no=(no := no + 1), code=code, name=f"{r.choice(FIRST)} {r.choice(SECOND)} {no - 20000}"))
    by_code = {c: [x for x in customers if x["code"] == c] for c in codes}
    base, out = rates(), []
    for n in range(orders):
        code = r.choices(codes, weights)[0]
        land, _, cur, dec, _ = COMPANIES[code]
        late = n >= orders - 900  # typed in after the first copy; two thirds are December orders
        day = date(2026, 12, 1) + timedelta(r.randrange(5)) if late and n % 3 else date(2026, 11, r.randrange(20, 31)) if late else date(2026, 1, 1) + timedelta(r.randrange(334))
        kind = r.choices(["C", "H", "K"], [92, 5, 3])[0]  # order, return, credit
        rate, f, t = base.get((cur, 1), (D(1), 1, 1))
        cad = D(t) / f * rate if rate > 0 else D(t) / f / -rate
        lines = []
        for k in range(r.choices([1, 2, 3, 4], [30, 35, 22, 13])[0]):
            p = r.choice(products)
            price = q(p["price"] / cad * D(str(round(r.uniform(.85, 1.1), 3))), dec)
            qty = r.randrange(1, 13)
            lines.append(dict(line=(k + 1) * 10, product=p, price=price, qty=qty, rejected=r.random() < .03, history=[]))
        out.append(dict(no=1000001 + n, code=code, cur=cur, land=land, day=day, kind=kind, customer=r.choice(by_code[code]), lines=lines, late=late))
    # What happened in the first five days of December to orders already copied
    old = [(o, l) for o in out for l in o["lines"] if not o["late"] and o["day"] >= date(2026, 10, 1)]
    r.shuffle(old)
    for i, (o, l) in enumerate(old[:2400]):
        if i < 1100: l["history"] = [("U", dict(qty=max(1, l["qty"] + r.choice([-3, -2, -1, 1, 2, 3, 6]))))]
        elif i < 1500: l["history"] = [("U", dict(qty=l["qty"] + 5)), ("U", dict(qty=l["qty"] + 1))]  # changed twice
        elif i < 1900: l["history"] = [("U", dict(rejected=True))]
        else: l["history"] = [("D", {})]
    return products, customers, out, base


def final(l):
    now = {k: l[k] for k in ("qty", "rejected")}
    for op, change in l["history"]:
        if op == "D": return None
        now |= change
    return now


def books(products, customers, orders, base):
    """The answer key, straight from the business. Nothing here has been through SAP's layouts."""
    lines = []
    for o in orders:
        for l in o["lines"]:
            now = final(l)
            if not now or now["rejected"]: continue
            amount = l["price"] * now["qty"] * (1 if o["kind"] == "C" else -1)
            lines.append([o["no"], l["line"], o["day"].isoformat(), COMPANIES[o["code"]][1], o["customer"]["no"], o["customer"]["name"], l["product"]["names"][0], o["cur"], amount, to_cad(amount, o["cur"], o["day"], base)])
    return lines


def save(path, head, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(head); w.writerows(rows)
    return len(rows)


VBAK = "MANDT VBELN ERDAT AUDAT VBTYP AUART BUKRS_VF WAERK KUNNR".split()
VBAP = "MANDT VBELN POSNR MATNR ABGRU KWMENG VRKME NETWR WAERK".split()
CHANGE = ["CHANGE_TYPE", "CHANGE_SEQ"]  # added by the copy tool, not by SAP. Names differ from tool to tool.


def sap(out, products, customers, orders, base):
    r = random.Random(9)
    header = lambda c, o: [c, pad(o["no"], 10), ymd(o["day"]), ymd(o["day"]), o["kind"], {"C": "TA", "H": "RE", "K": "G2"}[o["kind"]], o["code"], o["cur"], pad(o["customer"]["no"], 10)]
    item = lambda c, o, l, s: [c, pad(o["no"], 10), pad(l["line"], 6), pad(l["product"]["no"], 18), "Z1" if s["rejected"] else "", s["qty"], "ST", to_sap(l["price"] * s["qty"], o["cur"]), o["cur"]]
    counts, first = {}, [o for o in orders if not o["late"]]
    # The training system: a copy of the live one taken in spring, order numbers included
    copy = [o for o in first if o["day"] < date(2026, 3, 20)]
    vbak = [header(c, o) + ["F", 0] for c, group in ((LIVE, first), (TRAINING, copy)) for o in group]
    vbap = [item(c, o, l, l) + ["F", 0] for c, group in ((LIVE, first), (TRAINING, copy)) for o in group for l in o["lines"]]
    counts["vbak/full_2026-11-30.csv"] = save(out / "landing/vbak/full_2026-11-30.csv", VBAK + CHANGE, vbak)
    counts["vbap/full_2026-11-30.csv"] = save(out / "landing/vbap/full_2026-11-30.csv", VBAP + CHANGE, vbap)
    # The change files. Lines changed twice arrive in the wrong order: the newer change is in the earlier file.
    days = [([], []) for _ in range(5)]
    seq = 0
    for o in orders:
        if o["late"]:
            d = days[r.randrange(5)]; seq += 1
            d[0].append(header(LIVE, o) + ["I", seq])
            for l in o["lines"]: seq += 1; d[1].append(item(LIVE, o, l, l) + ["I", seq])
        for l in o["lines"]:
            if not l["history"]: continue
            state, spot = dict(qty=l["qty"], rejected=l["rejected"]), r.randrange(1, 5)
            for k, (op, change) in enumerate(l["history"]):
                state |= change; seq += 1
                days[spot - k][1].append(item(LIVE, o, l, state) + [op, seq])
    for i, (h, it) in enumerate(days):
        name = f"changes_2026-12-{i + 1:02d}.csv"
        counts[f"vbak/{name}"] = save(out / f"landing/vbak/{name}", VBAK + CHANGE, h)
        counts[f"vbap/{name}"] = save(out / f"landing/vbap/{name}", VBAP + CHANGE, it)
    once = lambda t, head, rows: counts.__setitem__(f"{t}/full_2026-11-30.csv", save(out / f"landing/{t}/full_2026-11-30.csv", head.split(), rows))
    both = (LIVE, TRAINING)
    once("t001", "MANDT BUKRS BUTXT LAND1 WAERS", [[m, c, f"Furniture {v[1]}", v[0], v[2]] for m in both for c, v in COMPANIES.items()])
    once("kna1", "MANDT KUNNR LAND1 NAME1", [[m, pad(c["no"], 10), COMPANIES[c["code"]][0], c["name"]] for m in both for c in customers])
    once("makt", "MANDT MATNR SPRAS MAKTX", [[m, pad(p["no"], 18), s, p["names"][i]] for m in both for p in products for i, s in enumerate("EDFJ")])
    once("tcurx", "CURRKEY CURRDEC", [["JPY", 0], ["KWD", 3]])  # only currencies that don't have two decimals are listed
    first_day = lambda m: 99999999 - int(ymd(date(2026, m, 1)))  # SAP turns the date around so the newest sorts first
    once("tcurr", "MANDT KURST FCURR TCURR GDATU UKURS", [[m, "M", cur, "CAD", first_day(mo), v[0]] for m in both for (cur, mo), v in base.items()])
    once("tcurf", "MANDT KURST FCURR TCURR GDATU FFACT TFACT", [[m, "M", cur, "CAD", 99999999 - 20000101, f, t] for m in both for cur, (_, f, t) in START.items()])
    # Finance: an invoice for each order placed by November 15, and payments for most of them
    bkpf, bseg, owed = [], [], {}
    doc = 1800000000
    for m, group in ((LIVE, first), (TRAINING, copy)):
        for o in group:
            total = sum((l["price"] * l["qty"] for l in o["lines"] if not l["rejected"]), D(0))
            if o["day"] > date(2026, 11, 15) or not total: continue
            doc += 1
            credit = o["kind"] != "C"
            cust, sign = pad(o["customer"]["no"], 10), ("H", "S") if credit else ("S", "H")
            paid = r.random() < (.93 if o["day"] < date(2026, 9, 1) else .55)
            payday = min(o["day"] + timedelta(r.randrange(10, 60)), date(2026, 11, 30))
            pay = pad(doc + 400000000, 10) if paid else ""
            money, row = to_sap(total, o["cur"]), [m, o["code"], pad(doc, 10), 2026]
            bkpf.append(row + ["DR", ymd(o["day"]), o["cur"]])
            bseg += [row + ["001", "D", sign[0], money, "140000", cust, pay, ymd(payday) if paid else "00000000"], row + ["002", "S", sign[1], money, "800000", "", "", "00000000"]]
            if paid:
                row = [m, o["code"], pay, 2026]
                bkpf.append(row + ["DZ", ymd(payday), o["cur"]])
                bseg += [row + ["001", "S", sign[0], money, "113100", "", "", "00000000"], row + ["002", "D", sign[1], money, "140000", cust, pay, ymd(payday)]]
            elif m == LIVE:
                key = (o["customer"]["no"], o["customer"]["name"], COMPANIES[o["code"]][1], o["cur"])
                owed[key] = owed.get(key, D(0)) + (-total if credit else total)
    once("bkpf", "MANDT BUKRS BELNR GJAHR BLART BUDAT WAERS", bkpf)
    once("bseg", "MANDT BUKRS BELNR GJAHR BUZEI KOART SHKZG WRBTR HKONT KUNNR AUGBL AUGDT", bseg)
    return counts, [[*k, v] for k, v in owed.items()]


def make(out):
    out = Path(out)
    company = business()
    counts, owed = sap(out, *company)
    save(out / "books/order_lines.csv", "order_no line order_date country customer_no customer product currency amount amount_cad".split(), books(*company))
    save(out / "books/owed.csv", "customer_no customer country currency amount".split(), owed)
    save(out / "books/files.csv", ["file", "rows"], counts.items())
    return counts


if __name__ == "__main__":
    for name, n in make(sys.argv[1]).items(): print(f"{n:>9,}  {name}")
