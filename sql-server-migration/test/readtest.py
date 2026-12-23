"""Run the converted read-only programs and compare them with SQL Server."""
import json
from canon import summary
from harness import run

W = {"week": ("2016-05-24", "2016-06-01"), "early": ("2013-06-30", "2014-07-02"), "all": ("2012-12-31", "2016-06-01")}


def case_inputs(key):
    """Inputs for a baseline key such as 'GetCityUpdates early'."""
    name, _, rest = key.partition(" ")
    if name.startswith("Get") and rest:
        a, b = rest.split("..") if ".." in rest else W[rest]
        return name, {"LastCutoff": a, "NewCutoff": b}
    if name.startswith("Search"):
        return name, {"SearchText": rest, "MaximumRowsToReturn": 10}
    if name == "GetLastETLCutoffTime":
        return name, {"TableName": "Sale"}
    return name.replace("Website.", ""), {}


def order_ok(cols, rows, col):
    if not col or col not in cols:
        return None
    v = [r[cols.index(col)] for r in rows]
    return all(x is None or y is None or x <= y for x, y in zip(v, v[1:]))


def check(spark, code, catalog, key, base, col=None):
    name, given = case_inputs(key)
    out = run(spark, code, catalog, given)
    res = {"key": key, "error": out["error"], "unused": out["unused"]}
    frames = list(out["shown"])
    if out["exit"]:
        try:
            v = json.loads(out["exit"])
            if isinstance(v, list) and v and isinstance(v[0], dict): frames.append((list(v[0]), [tuple(r.values()) for r in v]))
        except Exception: pass
        res["exit"] = str(out["exit"])[:200]
    if key.startswith("Search"):
        res["shown"] = [(c, [str(x)[:300] for x in r[:3]], len(r)) for c, r in frames]
        return res
    res["same"] = False
    for c, r in frames:
        s = summary(c, r)
        if s["rows"] == base[0] and s["all"] == base[1]:
            res.update(same=True, sorted=order_ok(c, r, col)); break
    else:
        res["got"] = [(c, summary(c, r)["rows"], summary(c, r)["by_column"], [str(x) for x in (r[0] if r else ())]) for c, r in frames][-2:]
    return res
