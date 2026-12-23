"""Works out the sales figure from the SAP-style files without Databricks, with any of the six rules on or off. A second opinion on the SQL.
Run: python local_check.py OUT_FOLDER
"""
import csv, sys
from collections import Counter
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path

RULES = ("live only", "returns", "decimals", "dollars", "one language", "changes")


def read(path): return list(csv.DictReader(open(path, encoding="utf-8")))


def newest(rows, keys):
    best = {}
    for r in rows:
        k = tuple(r[x] for x in keys)
        if k not in best or int(r["CHANGE_SEQ"]) >= int(best[k]["CHANGE_SEQ"]): best[k] = r
    return [r for r in best.values() if r["CHANGE_TYPE"] != "D"]


class Files:
    def __init__(self, out):
        land = Path(out) / "landing"
        once = lambda t: read(land / t / "full_2026-11-30.csv")
        raw = {t: [r for p in sorted((land / t).glob("*.csv")) for r in read(p)] for t in ("vbak", "vbap")}
        self.before = {t: [r for r in rows if r["CHANGE_TYPE"] == "F"] for t, rows in raw.items()}
        self.after = {"vbak": newest(raw["vbak"], ("MANDT", "VBELN")), "vbap": newest(raw["vbap"], ("MANDT", "VBELN", "POSNR"))}
        self.decimals = {r["CURRKEY"]: int(r["CURRDEC"]) for r in once("tcurx")}
        self.units = {r["FCURR"]: (D(r["FFACT"]), D(r["TFACT"])) for r in once("tcurf")}
        self.rates = {(r["FCURR"], str(99999999 - int(r["GDATU"]))[:6]): D(r["UKURS"]) for r in once("tcurr") if r["MANDT"] == "100"}
        self.languages = Counter((r["MANDT"], r["MATNR"]) for r in once("makt"))

    def total(self, live, returns, decimals, dollars, language, changes):
        version, total = self.after if changes else self.before, D(0)
        heads = {(r["MANDT"], r["VBELN"]): r for r in version["vbak"]}
        for r in version["vbap"]:
            h, cur, amount = heads[r["MANDT"], r["VBELN"]], r["WAERK"], D(r["NETWR"])
            if h["AUDAT"] > "20261130" or live and r["MANDT"] != "100" or returns and r["ABGRU"]: continue
            if decimals: amount = amount.scaleb(2 - self.decimals.get(cur, 2))
            if returns and h["VBTYP"] != "C": amount = -amount
            if dollars and cur != "CAD":
                rate, (f, t) = self.rates[cur, h["AUDAT"][:6]], self.units[cur]
                amount = (amount * t * rate / f if rate > 0 else amount * t / -rate / f).quantize(D("0.01"), ROUND_HALF_UP)
            total += amount * (1 if language else self.languages[r["MANDT"], r["MATNR"]])
        return total


if __name__ == "__main__":
    sap = Files(sys.argv[1])
    print(f"{sap.total(*[False] * 6):>20,.2f}  no rules, currencies mixed together")
    for i, name in enumerate(RULES): print(f"{sap.total(*[j != i for j in range(6)]):>20,.2f}  everything except: {name}")
    print(f"{sap.total(*[True] * 6):>20,.2f}  all six rules")
