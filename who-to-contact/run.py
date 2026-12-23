"""Runs the whole project: python run.py  (a few minutes on a laptop). Writes results/results.json."""
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, train_test_split

import uplift as u

d = u.load()
X_all, visit, arm = d[u.FEATURES].to_numpy(float), d.visit.to_numpy(), d.arm.to_numpy()
GRID = np.round(np.arange(0.05, 1.001, 0.05), 2)
out = {"rows": len(d)}

# 1. Is the experiment fair? Largest standardized gap between any email group and the no-email group.
none = d[d.arm == 0]
out["largest_imbalance"] = max(abs(d.loc[d.arm == a, f].mean() - none[f].mean()) / d[f].std() for a in (1, 2) for f in u.FEATURES)

# 2. What did each email do on average?
out["average_effect"] = {}
for a, name in ((1, "mens"), (2, "womens")):
    s = d[d.arm.isin([0, a])]
    w = (s.arm == a).to_numpy() * 1
    out["average_effect"][name] = {}
    for y in ("visit", "conversion", "spend"):
        v = s[y].to_numpy(float)
        se = np.sqrt(v[w == 1].var(ddof=1) / w.sum() + v[w == 0].var(ddof=1) / (1 - w).sum())
        e = u.difference(v, w)
        out["average_effect"][name][y] = {"none": v[w == 0].mean(), "email": v[w == 1].mean(), "effect": e, "ci": [e - 1.96 * se, e + 1.96 * se]}

# 3. Lock 40% away. Models are compared on the other 60% only.
train, test = train_test_split(np.arange(len(d)), test_size=0.4, random_state=u.SEED, stratify=d.arm.astype(str) + d.visit.astype(str))
out["train"], out["test"] = len(train), len(test)

for a, name in ((1, "mens"), (2, "womens")):
    r = out[name] = {}
    i = train[np.isin(arm[train], [0, a])]
    X, w, y = X_all[i], (arm[i] == a) * 1, visit[i]
    contenders = {**u.UPLIFT_MODELS, "Likely visitors": u.likely_visitors, "Bought women's before": lambda X, w, y, Z: Z[:, u.FEATURES.index("womens")]}
    cv = {k: [] for k in contenders}
    for rep in range(3):
        for fit, held in StratifiedKFold(5, shuffle=True, random_state=rep).split(X, w * 2 + y):
            for k, model in contenders.items():
                cv[k].append(u.qini(model(X[fit], w[fit], y[fit], X[held]), y[held], w[held]))
    r["cv_qini"] = {k: float(np.mean(v)) for k, v in cv.items()}
    best = r["model"] = max(u.UPLIFT_MODELS, key=lambda k: r["cv_qini"][k])

    # 4. One look at the locked-away customers.
    j = test[np.isin(arm[test], [0, a])]
    Xt, wt, yt = X_all[j], (arm[j] == a) * 1, visit[j]
    score = u.UPLIFT_MODELS[best](X, w, y, Xt)
    usual = u.likely_visitors(X, w, y, Xt)
    B = u.bootstrap_weights(len(j))
    everyone = np.ones(len(j))
    rule = Xt[:, u.FEATURES.index("womens")]
    share = r["rule_share"] = float(rule.mean())
    r["test_rows"] = len(j)

    def report(chosen, y=yt):
        g, draws = u.gain(chosen, y, wt), u.gain(chosen, y, wt, B)
        return {"gain": float(g), "ci": u.interval(draws)}, draws

    r["everyone"], all_draws = report(everyone)
    picks = {"uplift": u.top_share(score, share), "usual": u.top_share(usual, share), "rule": rule}
    r["same_size"], draws = {}, {}
    for k, c in picks.items():
        r["same_size"][k], draws[k] = report(c)
        r["same_size"][k] |= {"kept": r["same_size"][k]["gain"] / r["everyone"]["gain"], "kept_ci": u.interval(draws[k] / all_draws),
                              "effect_chosen": float(u.difference(yt, wt, c)), "effect_skipped": float(u.difference(yt, wt, 1 - c)),
                              "effect_chosen_ci": u.interval(u.difference(yt, wt, B * c)), "effect_skipped_ci": u.interval(u.difference(yt, wt, B * (1 - c)))}
    r["same_size"]["random"] = {"gain": share * r["everyone"]["gain"], "kept": share}
    for p, q in (("uplift", "usual"), ("rule", "usual"), ("uplift", "rule")):
        r[f"{p}_minus_{q}"] = {"gain": r["same_size"][p]["gain"] - r["same_size"][q]["gain"], "ci": u.interval(draws[p] - draws[q])}
    r["test_qini"] = {"uplift": u.qini(score, yt, wt), "usual": u.qini(usual, yt, wt)}

    # Placebo: shuffle who was emailed, so there is nothing to find. A sound method should score about zero.
    fake = []
    for seed in range(100):
        g = np.random.default_rng(seed)
        fw, ft = g.permutation(w), g.permutation(wt)
        fake.append(u.qini(u.UPLIFT_MODELS[best](X, fw, y, Xt), yt, ft))
    r["placebo"] = {"mean": float(np.mean(fake)), "highest": float(np.max(fake)), "as_good_as_real": int(np.sum(np.array(fake) >= r["test_qini"]["uplift"])), "runs": len(fake)}

    # Standard scores: how well does each model predict who visits, among customers who got the email?
    # A good score here doesn't mean the email changed anything, which is why uplift needs its own measure.
    got = wt == 1
    r["standard_scores"] = {"accuracy_if_you_say_nobody_visits": float(1 - yt[got].mean())}
    for k, z in (("uplift", score), ("usual", usual)):
        top = u.top_share(z, share)[got]
        r["standard_scores"][k] = {"auc": float(roc_auc_score(yt[got], z[got])), "recall": float(yt[got][top == 1].sum() / yt[got].sum()), "precision": float(yt[got][top == 1].mean())}
    q = {k: u.qini_draws(z, yt, wt, B) for k, z in (("uplift", score), ("usual", usual))}
    r["test_qini_ci"] = {k: u.interval(v) for k, v in q.items()} | {"uplift_minus_usual": u.interval(q["uplift"] - q["usual"])}

    # Would a different version of the usual model close the gap?
    r["usual_versions"] = {}
    for k, make in u.USUAL_MODELS.items():
        z = make(X, w, y, Xt)
        c = u.top_share(z, share)
        r["usual_versions"][k] = {"kept": float(u.gain(c, yt, wt) / r["everyone"]["gain"]), "qini": u.qini(z, yt, wt),
                                  "uplift_lead": r["same_size"]["uplift"]["gain"] - float(u.gain(c, yt, wt)), "ci": u.interval(draws["uplift"] - u.gain(c, yt, wt, B))}

    r["curve"] = []
    for s in GRID:
        c, z = u.top_share(score, s), u.top_share(usual, s)
        r["curve"].append({"share": float(s), "uplift": float(u.gain(c, yt, wt)), "uplift_ci": u.interval(u.gain(c, yt, wt, B)),
                           "usual": float(u.gain(z, yt, wt)), "random": float(s * r["everyone"]["gain"]), "cutoff": float(score[c == 1].min()),
                           "lead_ci": u.interval(u.gain(c, yt, wt, B) - u.gain(z, yt, wt, B))})
    r["fifths"] = []
    for f in range(5):
        c = u.top_share(score, (f + 1) / 5) - (u.top_share(score, f / 5) if f else 0)
        r["fifths"].append({"predicted": float(score[c == 1].mean()), "actual": float(u.difference(yt, wt, c)), "ci": u.interval(u.difference(yt, wt, B * c)),
                            "bought_womens": float(rule[c == 1].mean()), "visit_if_emailed": float(yt[(c == 1) & (wt == 1)].mean()), "visit_if_not": float(yt[(c == 1) & (wt == 0)].mean())})
    r["usual_fifths"] = []
    for f in range(5):
        c = u.top_share(usual, (f + 1) / 5) - (u.top_share(usual, f / 5) if f else 0)
        r["usual_fifths"].append({"actual": float(u.difference(yt, wt, c)), "visit_if_not": float(yt[(c == 1) & (wt == 0)].mean())})
    for y in ("conversion", "spend"):
        v = d[y].to_numpy(float)[j]
        r[y] = {"everyone": report(everyone, v)[0], "uplift": report(picks["uplift"], v)[0], "skipped": report(1 - picks["uplift"], v)[0]}

# What moves the women's email score? Change one input, hold the rest, and average the change in predicted uplift.
i = train[np.isin(arm[train], [0, 2])]
X, w, y = X_all[i], (arm[i] == 2) * 1, visit[i]
SWITCH = {  # name: (from, to)
    "Bought women's items before": ({"womens": 0}, {"womens": 1}),
    "Bought men's items before": ({"mens": 0}, {"mens": 1}),
    "New customer this year": ({"newbie": 0}, {"newbie": 1}),
    "Shops online": ({"web": 0}, {"web": 1}),
    "Shops by phone": ({"phone": 0}, {"phone": 1}),
    "Lives in a rural area, not a suburb": ({"rural": 0, "urban": 0}, {"rural": 1, "urban": 0}),
    "Lives in a city, not a suburb": ({"rural": 0, "urban": 0}, {"rural": 0, "urban": 1}),
    "Last purchase: 2 vs. 10 months ago": ({"recency": 10}, {"recency": 2}),
    "Spent $500 vs. $50 in the past year": ({"log_history": np.log(50)}, {"log_history": np.log(500)}),
}
def switched(X, w, y, Z):
    both = []
    for pair in SWITCH.values():
        for setting in pair:
            both.append(Z.copy())
            for f, v in setting.items():
                both[-1][:, u.FEATURES.index(f)] = v
    s = u.UPLIFT_MODELS[out["womens"]["model"]](X, w, y, np.vstack(both)).reshape(len(both), -1).mean(1)
    return s[1::2] - s[::2]
Z = X[np.random.default_rng(u.SEED).choice(len(X), 2000, replace=False)]
g = np.random.default_rng(u.SEED)
draws = np.array([switched(X[k], w[k], y[k], Z) for k in (g.integers(0, len(X), len(X)) for _ in range(200))])
out["drivers"] = {n: {"effect": float(e), "ci": u.interval(draws[:, m])} for m, (n, e) in enumerate(zip(SWITCH, switched(X, w, y, Z)))}

# 5. Does the answer depend on one lucky split? Repeat the women's email test with 30 other splits.
i = np.flatnonzero(np.isin(arm, [0, 2]))
X, w, y = X_all[i], (arm[i] == 2) * 1, visit[i]
runs = []
for seed in range(30):
    a, b = train_test_split(np.arange(len(i)), test_size=0.4, random_state=seed, stratify=w * 2 + y)
    c = u.top_share(u.UPLIFT_MODELS[out["womens"]["model"]](X[a], w[a], y[a], X[b]), out["womens"]["rule_share"])
    z = u.top_share(u.likely_visitors(X[a], w[a], y[a], X[b]), out["womens"]["rule_share"])
    full, rule = u.gain(np.ones(len(b)), y[b], w[b]), X[b][:, u.FEATURES.index("womens")]
    runs.append([u.gain(v, y[b], w[b]) / full for v in (c, z, rule)])
runs = np.array(runs)
out["repeat"] = {k: {"median": float(np.median(runs[:, n])), "min": float(runs[:, n].min()), "max": float(runs[:, n].max())} for n, k in enumerate(("uplift", "usual", "rule"))}
out["repeat"]["uplift_beats_usual"] = int((runs[:, 0] > runs[:, 1]).sum())

# 6. Which email for whom? Judged on the locked-away customers, all three groups.
P = {"No one": np.zeros(len(test)), "Women's email to all": np.full(len(test), 2), "Men's email to all": np.ones(len(test))}
gains = {}
for a in (1, 2):
    i = train[np.isin(arm[train], [0, a])]
    gains[a] = u.UPLIFT_MODELS[out[{1: "mens", 2: "womens"}[a]]["model"]](X_all[i], (arm[i] == a) * 1, visit[i], X_all[test])
P["Best email for each person"] = np.where(gains[2] > gains[1], 2, 1)
B = u.bootstrap_weights(len(test))
out["policy"] = {}
base = {}
for k, choice in P.items():
    m = (arm[test] == choice) * 1.0
    val = {}
    for y in ("visit", "spend"):
        v = d[y].to_numpy(float)[test]
        if k == "Best email for each person":  # average within each choice, weighted by its share
            def value(K):
                return sum((K * (choice == c)).sum(-1) / K.sum(-1) * (K * m * (choice == c) * v).sum(-1) / (K * m * (choice == c)).sum(-1) for c in (1, 2))
        else:
            def value(K):
                return (K * m * v).sum(-1) / (K * m).sum(-1)
        dr = value(B)
        val[y] = {"value": float(value(np.ones(len(test)))), "ci": u.interval(dr)}
        base[k, y] = dr
    out["policy"][k] = val
out["policy_best_vs_mens"] = {y: u.interval(base["Best email for each person", y] - base["Men's email to all", y]) for y in ("visit", "spend")}
out["share_given_womens"] = float((P["Best email for each person"] == 2).mean())

Path("results").mkdir(exist_ok=True)
Path("results/results.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
