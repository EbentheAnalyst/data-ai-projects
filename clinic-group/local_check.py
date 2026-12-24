"""Works out the same numbers in Python, as a second opinion on Databricks. Run: python local_check.py OUT  (after make_group.py)"""
import csv, json, re, sys, unicodedata
from collections import defaultdict
from datetime import datetime
from pathlib import Path

SYSTEMS = {  # date format, seen codes, void code, cents, tax, then the column names
 "A": ("%Y-%m-%d", {"COMP"}, "Y", 1, 0, "appt_id invoice_id patient_no visit_date status amount - is_void".split(), "patient_no birth_date phone".split(), lambda d: (d["first_name"], d["last_name"])),
 "B": ("%d/%m/%Y", {"3"}, "1", 100, 5, "APPTNO INVNO PTID SVCDT STAT AMT_CENTS - VOIDED".split(), "PTID DOB TEL".split(), lambda d: tuple(reversed(d["PTNAME"].split(", ")))),
 "C": ("%m/%d/%Y", {"Arrived", "Done"}, "VOID", 1, 0, "Booking Receipt ChartID Date Outcome Price Discount Flag".split(), ["ChartID", "Birthday", "Contact Number"], lambda d: tuple(d["Full Name"].split(" ", 1))),
 "D": ("%Y%m%d", {"F"}, "R", 1, 0, "APPT INV FILE_NO DT ST AMT - TYP".split(), "FILE_NO BIRTH PH1".split(), lambda d: (d["GIVEN"], d["SURNAME"])),
 "E": ("%d-%b-%Y", {"Attended"}, "Reversed", 1, 5, "Encounter Bill MRN SvcDay Disposition ChargeIncTax - Posting".split(), "MRN Born Mobile".split(), lambda d: (d["Forename"], d["Family"])),
}
plain = lambda t: unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
money = lambda t, div: round(float(re.sub(r"[^0-9.]", "", t)) * 100 / div)  # in cents


def people(files):
    """Same birth date, and at least two of last name, first two letters and phone."""
    parent = {k: k for k in files}
    def top(k):
        while parent[k] != k: k = parent[k]
        return k
    by_born = defaultdict(list)
    for k, v in files.items(): by_born[v[0]].append(k)
    for ks in by_born.values():
        for i, a in enumerate(ks):
            for b in ks[i + 1:]:
                x, y = files[a], files[b]
                if (x[1] == y[1]) + (x[2] == y[2]) + (x[3] == y[3]) >= 2: parent[max(top(a), top(b))] = min(top(a), top(b))
    return {k: top(k) for k in files}


def main(out, clinics=range(1, 41)):
    land, files, rows = Path(out) / "landing", {}, []
    for c in clinics:
        path = next((land / "patients").glob(f"clinic_{c:02d}_*.csv")); s = path.stem[-1]
        fmt, seen, void, div, tax, col, pcol, name = SYSTEMS[s]
        for d in csv.DictReader(open(path, encoding="utf-8")):
            first, last = name(d)
            files[c, d[pcol[0]]] = (datetime.strptime(d[pcol[1]], fmt), plain(last), plain(first)[:2], re.sub(r"\D", "", d[pcol[2]])[-10:])
        for d in csv.DictReader(open(land / "visits" / path.name, encoding="utf-8")):
            sent = money(d[col[5]], div); off = money(d[col[6]], div) if col[6] in d else 0
            rows.append((c, s, d[col[0]], d[col[1]], d[col[2]], datetime.strptime(d[col[3]], fmt).date().isoformat(), d[col[4]] in seen, d[col[7]] == void, round((sent - off) * 100 / (100 + tax)), sent))
    who = people(files)
    rep = {c: {"s": None, "active": set(), "visits": set(), "rev": 0} for c in clinics}
    grp = {c: {"active": set(), "visits": set(), "rev": 0} for c in clinics}
    for i, (c, s, appt, inv, f, day, seen, void, net, sent) in enumerate(rows):
        year, g, r, p = day >= "2025-12-01", grp[c], rep[c], who[c, f]
        r["s"] = s
        if seen and day >= "2025-06-01": g["active"].add(p)
        if seen and year: g["visits"].add((p, day))
        if seen and year and not void: g["rev"] += net
        if seen and {"A": year, "B": True, "C": day >= "2024-12-01"}.get(s): r["active"].add(f)
        if year and (seen or s == "C"): r["visits"].add({"A": appt, "B": inv, "C": appt}.get(s, i))
        if year and seen and (not void or s == "D"): r["rev"] += sent
    for c in clinics:
        if rep[c]["s"] == "D": rep[c]["active"] = [f for f in files if f[0] == c]
    table = [dict(clinic=c, system=rep[c]["s"], reported=[len(rep[c]["active"]), len(rep[c]["visits"]), rep[c]["rev"] / 100], shared=[len(grp[c]["active"]), len(grp[c]["visits"]), grp[c]["rev"] / 100]) for c in clinics]
    total = dict(reported=[sum(t["reported"][i] for t in table) for i in range(3)], shared=[len(set().union(*(g["active"] for g in grp.values()))), sum(t["shared"][1] for t in table), sum(t["shared"][2] for t in table)])
    return dict(total=total, clinics=table)


if __name__ == "__main__":
    res = main(sys.argv[1] if len(sys.argv) > 1 else "out")
    print(json.dumps(res["total"]))
    if len(sys.argv) > 2: Path(sys.argv[2]).write_text(json.dumps(res))
