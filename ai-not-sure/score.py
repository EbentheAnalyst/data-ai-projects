"""Scores the saved answers against the product each customer chose. Run: python score.py"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
GOALS = (5, 10)  # wrong answers allowed in every 100 that AI handles alone
FEWEST = 100  # a limit has to leave AI at least this many complaints


def load(path=HERE / "answers.jsonl"):
    d = pd.read_json(path, lines=True, dtype={"complaint_id": str})
    d["sure"] = d.score.round(2)  # empty when the AI gave no score
    d["right"] = d.answer == d.team
    return d


def handled(d, limit):
    """What AI keeps when it only acts at or above the limit. No score means a person checks."""
    keep = d[d.sure >= limit]
    return {"limit": round(float(limit), 2), "alone": len(keep), "wrong": int((~keep.right).sum())}


def curve(d):
    return [handled(d, i / 100) for i in range(101)]


def choose(d, goal):
    """The lowest limit that keeps mistakes within the goal, or None."""
    good = [c["limit"] for c in curve(d) if c["alone"] >= FEWEST and c["wrong"] <= goal / 100 * c["alone"]]
    return min(good) if good else None


def interval(k, n):
    """95% Wilson range for a share."""
    p, z = k / n, 1.96
    mid, half = (p + z * z / 2 / n) / (1 + z * z / n), z * np.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / (1 + z * z / n)
    return [round(float(mid - half), 4), round(float(mid + half), 4)]


def bands(d, edges=(0, .6, .7, .8, .85, .9, 1.01)):
    out = []
    for a, b in zip(edges, edges[1:]):
        g = d[(d.sure >= a) & (d.sure < b)]
        if len(g):
            out.append({"from": a, "to": round(b, 2), "n": len(g), "said": round(float(g.sure.mean()), 4), "right": round(float(g.right.mean()), 4), "range": interval(int(g.right.sum()), len(g))})
    return out


def separates(d):
    """How often a right answer has a higher score than a wrong one. 0.5 is a coin toss."""
    r, w = d[d.right].sure.dropna().to_numpy()[:, None], d[~d.right].sure.dropna().to_numpy()
    return round(float(((r > w) + .5 * (r == w)).mean()), 4)


def button(score, press):
    """The not_sure label against the score, with the same number of complaints sent to a person."""
    keep = press[press.answer != "not_sure"]
    n = len(press) - len(keep)
    # Tied scores are common, so the expected number of mistakes is used inside a tie.
    s = score.assign(sure=score.sure.fillna(-1)).sort_values("sure")
    cut = s.sure.iloc[n - 1] if n else -2
    below, tie = s[s.sure < cut], s[s.sure == cut]
    sent_wrong = (~below.right).sum() + (~tie.right).mean() * (n - len(below)) if n else 0
    return {"sent": n, "alone": len(keep), "wrong_button": int((~keep.right).sum()), "wrong_score": round(float((~score.right).sum() - sent_wrong), 1),
            "wrong_no_limit": int((~score.right).sum())}


def main():
    d = load()
    part = lambda p, r="score": d[(d.part == p) & (d.run == r)]
    early, late, press, again = part("setting"), part("checking"), part("checking", "button"), part("checking", "repeat")
    out = {"setting": {"n": len(early), "right": int(early.right.sum())}, "checking": {"n": len(late), "right": int(late.right.sum()), "range": interval(int(late.right.sum()), len(late)), "no_score": int(late.sure.isna().sum())}}
    out["goals"] = []
    for g in GOALS:
        limit = choose(early, g)
        row = {"goal": g, "limit": limit}
        if limit is not None:
            row["setting"], row["checking"] = handled(early, limit), handled(late, limit)
            row["checking"]["range"] = interval(row["checking"]["wrong"], row["checking"]["alone"])
        out["goals"].append(row)
    out["bands"], out["separates"] = bands(late), separates(late)
    out["curve"] = curve(late)
    out["teams"] = {t: {"n": len(g), "right": round(float(g.right.mean()), 4), "sure": round(float(g.sure.mean()), 4)} for t, g in late.groupby("team")}
    miss = late[~late.right].groupby(["team", "answer"]).size().sort_values(ascending=False)
    out["mixups"] = [[*k, int(v)] for k, v in miss.head(12).items()]
    out["button"] = button(late, press)
    both = again.merge(late, on="complaint_id", suffixes=("_2", "_1"), validate="1:1")
    out["repeat"] = {"n": len(both), "same_answer": int((both.answer_1 == both.answer_2).sum()), "same_score": int((both.sure_1 == both.sure_2).sum()), "biggest_move": round(float((both.sure_1 - both.sure_2).abs().max()), 2)}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results/results.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "curve"}, indent=1))


if __name__ == "__main__":
    main()
