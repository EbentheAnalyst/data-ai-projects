"""Scores Genie's saved replies with the rules in scoring.md. Run: python score.py

The answer key comes from the earlier test in ../company-numbers-test. Pass another path if you keep it elsewhere."""
import json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EARLIER = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "company-numbers-test"
KEY = {int(k): v for k, v in json.loads((EARLIER / "results/results.json").read_text())["key"].items()}
PERCENT = {2, 7, 10, 12}
NAME = {3: "Netherlands", 8: "REGENCY CAKESTAND 3 TIER", 9: "18102"}
MONEY, COUNT, PCT = r"[$£]([\d,]+(?:\.\d+)?)", r"\*\*([\d,]+) (?:orders|customers)", r"([\d.]+)%"

def stated(q, reply):
    """The figure the reply gives as its answer, read from the first sentence that has one."""
    text = re.sub(r"\[[^\]]*\]\([^)]*\)", "", reply)
    text = re.sub(r"^#.*$", "", text, flags=re.M) if q not in (12,) else text
    if q == 11:
        return None
    pattern = PCT if q in PERCENT else COUNT if q in (4, 5) else MONEY
    value = float(re.search(pattern, text)[1].replace(",", ""))
    if q == 12 and re.search(r"declin|decreas", text.split("\n\n")[0] + text.split("\n\n")[1], re.I):
        value = -value
    return value

rows = []
for f in sorted((HERE / "answers").glob("[0-9][0-9].json")):
    a = json.loads(f.read_text())
    if a["n"] == 0:
        continue
    q, reply = a["q"], a["final_answer"]
    value = stated(q, reply)
    if q == 11:
        right = exact = not re.search(r"Saudi Arabia|least profitable country (?:in 2011 )?was", reply) and bool(re.search(r"cost|profit", reply))
    else:
        off = abs(value - KEY[q]) if q in PERCENT else abs(value / KEY[q] - 1)
        named = NAME.get(q, "") in reply
        right = named and off <= (0.5 if q in PERCENT else 0.01)
        # "exact" is an extra check, added after seeing the results: the figure matches the key apart from rounding.
        exact = named and off <= (0.051 if q in PERCENT else 0.0001)
    used = set(re.findall(r"`(\w+)`\.`(\w+)`\.`(\w+)`", " ".join(s["sql"] for s in a["queries"])))
    other = used - {("workspace", "default", "sales_lines")}
    cites = bool(re.search(r"notebook|load_sales_lines|earlier (?:chat|conversation)|previous(?:ly)? (?:chat|conversation|asked)", reply, re.I))
    rows.append({"n": a["n"], "page": a["page"], "round": a["round"], "q": q, "answer": "Saudi Arabia" if q == 11 and "Saudi Arabia" in reply else value,
                 "right": right, "exact": exact, "queries": len(a["queries"]), "other_data": bool(other), "cites_earlier_work": cites, "attempt": a["attempt"], "status": a["status"]})
assert len(rows) == 72 and all(r["status"] == "completed" for r in rows)

out = {"answers": rows, "summary": {}}
for page in (False, True):
    mine = [r for r in rows if r["page"] == page]
    out["summary"]["with page" if page else "without page"] = {
        "right": sum(r["right"] for r in mine), "exact": sum(r["exact"] for r in mine), "of": len(mine),
        "by_round": [sum(r["right"] for r in mine if r["round"] == k) for k in (1, 2, 3)],
        "by_question": {q: sum(r["right"] for r in mine if r["q"] == q) for q in range(1, 13)},
        "exact_by_question": {q: sum(r["exact"] for r in mine if r["q"] == q) for q in range(1, 13)}}
out["flags"] = [r["n"] for r in rows if r["other_data"] or r["cites_earlier_work"] or r["attempt"] > 1]
(HERE / "results/results.json").write_text(json.dumps(out, indent=1))
for r in rows:
    print(r["n"], "page" if r["page"] else "-", r["round"], r["q"], r["answer"], "RIGHT" if r["right"] else "wrong", "" if r["exact"] == r["right"] else "(not exact)")
print(json.dumps(out["summary"], indent=1), "flags:", out["flags"])
