"""Does generative AI make the predictions better? Compares models on the 2,000 complaints from January to June 2026."""
import numpy as np
import pandas as pd
from scipy.special import logit
from scipy.stats import rankdata
from sklearn.linear_model import LogisticRegressionCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import complaints as c

YES_NO = ["wants_money", "customer_paid", "promise_broken", "bank_admitted", "claim_denied", "already_refunded", "proof", "hardship"]


def facts(answers):
    """The AI's answers as columns a model can use. Its own guess is kept apart."""
    a = answers
    return pd.concat([a[YES_NO], np.log1p(a.money.fillna(0)).rename("money"), a.money.notna().astype(int).rename("money_given"), np.log1p(a.money.fillna(0)).pow(2).rename("money_squared"),
                      pd.get_dummies(a.problem, dtype=int), pd.get_dummies(a.contacts, prefix="contacts", dtype=int)], axis=1)


def learn(X, y):
    return make_pipeline(StandardScaler(), LogisticRegressionCV(Cs=np.logspace(-4, 1, 16), cv=10, scoring="neg_log_loss", max_iter=2000, l1_ratios=(0,), use_legacy_attributes=False)).fit(X, y)


def compare(s):
    """`s` has the sample, the AI's answers and the scores of the models trained on the full history. Returns a score per approach for the test part."""
    F, guess = facts(s), logit(s.payout_chance.clip(0.5, 99.5) / 100).rename("guess")
    base = {k: logit(s[k]).rename(k) for k in ("form", "words", "full")}
    L, T = s.part == "learn", s.part == "test"
    fit = lambda *cols: (lambda X: learn(X[L], s.paid[L]).predict_proba(X[T])[:, 1])(pd.concat(cols, axis=1))
    out = {"form": s.form[T], "words": s.words[T], "full": s.full[T], "guess": s.payout_chance[T] / 100,
           "form+ai": fit(base["form"], F, guess), "full+facts": fit(base["full"], F), "full+guess": fit(base["full"], guess), "full+ai": fit(base["full"], F, guess),
           "small_ai": fit(F, guess), "small_facts": fit(F), "small_words": c.Words().fit(s[L], s.paid[L]).predict(s[T]), "small_form": c.Form().fit(s[L], s.paid[L]).predict(s[T])}
    return {k: np.asarray(v, float) for k, v in out.items()}


def quick(y, p):
    """AUC and share found in the top fifth, computed quickly for resampling."""
    n1 = y.sum()
    top = np.argsort(-p, kind="stable")[: round(0.2 * len(y))]
    return (rankdata(p)[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(y) - n1)), y[top].sum() / n1


def ranges(y, preds, pairs, B=2000):
    """95% ranges from resampling the test complaints, for each approach and for the gap between pairs."""
    y, rng = np.asarray(y), np.random.default_rng(c.SEED)
    draws = {k: [] for k in preds}
    for _ in range(B):
        i = rng.integers(0, len(y), len(y))
        for k, p in preds.items():
            draws[k].append(quick(y[i], p[i]))
    draws = {k: np.array(v) for k, v in draws.items()}
    q = lambda v: [float(x) for x in np.percentile(v, [2.5, 97.5])]
    out = {k: {**c.scores(y, p), "auc_range": q(draws[k][:, 0]), "recall_range": q(draws[k][:, 1])} for k, p in preds.items()}
    gaps = {f"{a} - {b}": {"auc": out[a]["auc"] - out[b]["auc"], "auc_range": q(draws[a][:, 0] - draws[b][:, 0]), "recall": out[a]["recall_top"] - out[b]["recall_top"], "recall_range": q(draws[a][:, 1] - draws[b][:, 1])} for a, b in pairs}
    return out, gaps


def pairs(d, names):
    """AUC within company: of all pairs with one paid and one unpaid complaint at the same company, how often is the paid one ranked higher? Returns a function of row weights, so ranges are quick."""
    groups = []
    for _, g in d.groupby("company"):
        i, j = np.where(g.paid == 1)[0], np.where(g.paid == 0)[0]
        if len(i) and len(j):
            groups.append((g.index[i], g.index[j], [(lambda v: (v[i][:, None] > v[j]) + 0.5 * (v[i][:, None] == v[j]))(g[k].to_numpy()) for k in names]))

    def auc(w):
        hit, total = np.zeros(len(names)), 0
        for i, j, tables in groups:
            total += w[i].sum() * w[j].sum()
            hit += [w[i] @ t @ w[j] for t in tables]
        return hit / total
    return auc


def top_fifth_by_company(d, name):
    """Share of payouts found when every company reads its own top fifth."""
    company, score, paid = d.company.to_numpy(), d[name].to_numpy(), d.paid.to_numpy()
    codes = np.unique(company, return_inverse=True)[1]
    order = np.lexsort((np.arange(len(d)), -score, codes))
    size = np.bincount(codes)
    place = np.arange(len(d)) - np.repeat(np.cumsum(size) - size, size)
    return float(paid[order][place < np.round(0.2 * size[codes[order]])].sum() / paid.sum())


def within(d, names, against="full", B=2000):
    d, rng = d.reset_index(drop=True), np.random.default_rng(c.SEED)
    auc, n = pairs(d, names), len(d)
    point = auc(np.ones(n))
    draws = np.array([auc(rng.multinomial(n, np.full(n, 1 / n)).astype(float)) for _ in range(B)])
    tops = {k: [] for k in names}
    for _ in range(500):
        r = d.iloc[rng.integers(0, n, n)].reset_index(drop=True)
        for k in names:
            tops[k].append(top_fifth_by_company(r, k))
    q = lambda v: [float(x) for x in np.percentile(v, [2.5, 97.5])]
    ref = names.index(against)
    return {k: {"auc": float(point[i]), "auc_range": q(draws[:, i]), "gap": float(point[i] - point[ref]), "gap_range": q(draws[:, i] - draws[:, ref]),
                "recall_top": top_fifth_by_company(d, k), "recall_range": q(tops[k]), "recall_gap_range": q(np.subtract(tops[k], tops[against]))} for i, k in enumerate(names)}


def confirm(s):
    """The second reading. Weights come from the first 3,000 complaints only."""
    guess = logit(s.payout_chance.clip(0.5, 99.5) / 100).rename("guess")
    X = pd.concat([logit(s.full).rename("full_model"), guess, facts(s)], axis=1)
    first, new = s.part != "confirm", s.part == "confirm"
    d = s[new].assign(guess=guess[new])
    for name, cols in (("full+guess", ["full_model", "guess"]), ("full+ai", list(X))):
        d[name] = learn(X.loc[first, cols], s.paid[first]).predict_proba(X.loc[new, cols])[:, 1]
    return d, within(d, ["full", "form", "guess", "full+guess", "full+ai"])
