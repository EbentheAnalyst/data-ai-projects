"""Compares the trained model with the AI, alone and together, on the 2,000 checking complaints. Run: python compare.py"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold

HERE = Path(__file__).parent
AI_KEEPS = 1144  # what the AI handled alone in the first article, at 80% sure or more


def load(folder=HERE):
    """One row per complaint: the right team, the AI's answer and score, and the trained model's probability for each team."""
    ai = pd.read_json(folder / "answers.jsonl", lines=True, dtype={"complaint_id": str})
    ai = ai[ai.run == "score"].rename(columns={"answer": "ai", "score": "ai_sure"}).drop(columns="run")
    ml = pd.read_json(folder / "predictions.jsonl", lines=True, dtype={"complaint_id": str})
    return ai.merge(ml.drop(columns=["team", "part"]), on="complaint_id", validate="1:1")


def features(d, teams):
    """Log probabilities from the trained model, plus the AI's score in the column of the team it chose."""
    ai = (d.ai.to_numpy()[:, None] == np.array(teams)).astype(float)
    return np.hstack([np.log(d[teams].to_numpy() + 1e-4), ai, ai * d.ai_sure.fillna(0).to_numpy()[:, None]])


def together(setting, checking, teams):
    """Weighs both opinions. Fitted on the setting group only."""
    folds = StratifiedKFold(5, shuffle=True, random_state=0)
    m = GridSearchCV(LogisticRegression(max_iter=5000), {"C": [0.01, 0.03, 0.1, 0.3, 1]}, cv=folds).fit(features(setting, teams), setting.team)
    p = m.predict_proba(features(checking, teams))
    return m.classes_[p.argmax(1)], p.max(1)


def wrong_when_keeping(right, sure, n):
    """Expected mistakes among the n answers with the highest scores. A tie at the edge is shared out evenly."""
    right, sure = np.asarray(right), np.nan_to_num(np.asarray(sure, float), nan=-1)
    edge = np.sort(sure)[::-1][n - 1]
    above, tie = sure > edge, sure == edge
    return round(float((~right[above]).sum() + (~right[tie]).mean() * (n - above.sum())), 1)


def paired(a, b):
    """McNemar's exact test on two sets of right and wrong answers to the same complaints."""
    fixed, broken = int((~a & b).sum()), int((a & ~b).sum())
    return {"fixed": fixed, "broken": broken, "p": float(binomtest(fixed, fixed + broken).pvalue) if fixed + broken else 1.0}


def interval(a, b, rounds=5000):
    """95% bootstrap range for how many fewer mistakes b makes than a."""
    gain = (b.astype(int) - a.astype(int))
    pick = np.random.default_rng(0).integers(0, len(gain), (rounds, len(gain)))
    return [int(x) for x in np.percentile(gain[pick].sum(1), [2.5, 97.5])]


def main():
    d = load()
    teams = sorted(d.team.unique())
    setting, late = d[d.part == "setting"], d[d.part == "checking"].copy()
    assert len(setting) == 1000 and len(late) == 2000
    late["both"], late["both_sure"] = together(setting, late, teams)
    late["ml"], late["ml_sure"] = late[teams].idxmax(axis=1), late[teams].max(axis=1)
    right = {k: (late[k] == late.team).to_numpy() for k in ("ai", "ml", "both")}
    out = {"checking": len(late), "wrong": {k: int((~v).sum()) for k, v in right.items()}}
    out["against_ai"] = {k: {**paired(right["ai"], right[k]), "fewer_range": interval(right["ai"], right[k])} for k in ("ml", "both")}
    out["against_ml"] = {"both": {**paired(right["ml"], right["both"]), "fewer_range": interval(right["ml"], right["both"])}}
    out["same_work"] = {"kept": AI_KEEPS, **{k: wrong_when_keeping(right[k], late[f"{k}_sure"], AI_KEEPS) for k in right}}
    agree = (late.ai == late.ml).to_numpy()
    out["agree"] = {"alone": int(agree.sum()), "wrong": int((~right["ai"][agree]).sum())}
    out["agree"]["same_number_kept"] = {k: wrong_when_keeping(right[k], late[f"{k}_sure"], int(agree.sum())) for k in right}
    out["all_wrong"] = int((~right["ai"] & ~right["ml"]).sum())
    out["teams"] = {t: {"n": int((late.team == t).sum()), **{k: int((right[k] & (late.team == t)).sum()) for k in right}} for t in teams}
    out["balanced"] = {k: round(float(np.mean([v[k] / v["n"] for v in out["teams"].values()])), 4) for k in right}
    out["curve"] = {k: [wrong_when_keeping(right[k], late[f"{k}_sure"], n) for n in range(20, 2001, 20)] for k in right}
    sizes = json.loads((HERE / "training.json").read_text())
    out["training"] = sizes
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results/results.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "curve"}, indent=1))


if __name__ == "__main__":
    main()
