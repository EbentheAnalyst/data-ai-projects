"""The prediction, the choices and the scoring. Used by the Databricks notebook and by local_check.py, so both run the same steps."""
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

PILOT, SETTINGS, TEST = ("2026-03-02", "2026-05-31"), ("2026-07-01", "2026-08-31"), ("2026-09-01", "2026-11-30")
TRAIN_FROM, TRAIN_TO = "2025-03-01", "2026-06-30"   # the first three months only fill in people's history
CALLS, CALL_COST, REFILL = 6, 4.0, .5
SERVICES = ["Follow-up", "Check-up", "Physiotherapy", "Dental cleaning", "Imaging", "Minor procedure"]
FEATURES = ["age", "distance_km", "hour", "weekday", "minutes", "days_ahead", "booked_online", "confirmed",
            "past_visits", "past_missed", "missed_last", "missed_rate"]


def add_features(bookings, clients):
    """What a front desk knows three days before the visit. The SQL in sql/2_features.sql does the same in Databricks."""
    d = bookings.merge(clients[["client_id", "age", "distance_km", "neighbourhood"]], on="client_id")
    d["visit_date"] = pd.to_datetime(d.visit_date).astype("datetime64[ns]")
    d["weekday"] = d.visit_date.dt.dayofweek
    d = d.sort_values(["client_id", "visit_date"], kind="stable").reset_index(drop=True)
    missed = (d.outcome == "missed").astype(int)
    # Only visits at least four days earlier are known when the prediction is made.
    left = d[["client_id", "visit_date"]].assign(as_of=d.visit_date - pd.Timedelta(days=4), row=d.index)
    past = d[["client_id", "visit_date"]].assign(m=missed)
    past["past_visits"] = past.groupby("client_id").cumcount() + 1
    past["past_missed"] = past.groupby("client_id").m.cumsum()
    known = pd.merge_asof(left.sort_values("as_of"), past.rename(columns={"visit_date": "seen", "m": "missed_last"}).sort_values("seen"),
                          left_on="as_of", right_on="seen", by="client_id").set_index("row").sort_index()
    for c in ("past_visits", "past_missed", "missed_last"): d[c] = known[c].fillna(0).astype(int)
    return d.sort_values("booking_id").reset_index(drop=True)


def inputs(d):
    x = d.copy()
    x["missed_rate"] = (x.past_missed + 1.2) / (x.past_visits + 10)   # pulled towards the average when there is little history
    return x[FEATURES].astype(float)


def between(d, span):
    return d[d.visit_date.between(pd.Timestamp(span[0]), pd.Timestamp(span[1]))]


def train(d):
    """Risk: trained on every booking nobody called. Effect: trained only on the pilot, where a coin flip chose who was called."""
    h = between(d, (TRAIN_FROM, TRAIN_TO))
    quiet = h[~h.called]
    risk = LGBMClassifier(n_estimators=250, learning_rate=.03, num_leaves=12, min_child_samples=200, subsample=.8, subsample_freq=1,
                          colsample_bytree=.8, random_state=7, verbose=-1).fit(inputs(quiet), quiet.outcome == "missed")
    p = between(d, PILOT)
    plain = lambda q, y: make_pipeline(StandardScaler(), LogisticRegression(C=.05, max_iter=500)).fit(with_logs(inputs(q)), y)
    # How much of the value at risk a call wins back, measured in the pilot. This one number sets the "does it pay" line.
    kept = (p[p.called].outcome == "came").mean() - (p[~p.called].outcome == "came").mean()
    moved = (p[p.called].outcome == "moved in time").mean()
    share = float((kept + REFILL * moved) / (p[~p.called].outcome == "missed").mean())
    return {"won_back": share, "risk": risk, "called": plain(p[p.called], p[p.called].outcome == "missed"), "not_called": plain(p[~p.called], p[~p.called].outcome == "missed")}


def with_logs(x):
    return x.assign(days_ahead=np.log(x.days_ahead), missed_rate=np.log(x.missed_rate))


def score(models, d):
    x = inputs(d)
    out = d.assign(risk=models["risk"].predict_proba(x)[:, 1])
    lx = with_logs(x)
    out["gain"] = out.risk * out.price * models["won_back"]   # what a call is expected to win back, in dollars
    out["change"] = models["not_called"].predict_proba(lx)[:, 1] - models["called"].predict_proba(lx)[:, 1]
    return out


def lists(d, key):
    """How each choice orders one clinic's day. Highest number gets the first call."""
    k = d[["booking_id"]].merge(key, on="booking_id")
    r = np.random.default_rng(5)
    return {"random": r.random(len(d)), "rule": d.missed_last.to_numpy() * 1000 + d.days_ahead.to_numpy(), "risk": d.risk.to_numpy(),
            "risk_price": (d.risk * d.price).to_numpy(), "change_price": (d.change * d.price).to_numpy(),
            "answer_key": (k.true_kept.to_numpy() + k.true_moved.to_numpy() * REFILL) * d.price.to_numpy()}


def worth(outcome, price, refill=REFILL):
    return np.where(outcome == "came", price, np.where(outcome == "moved in time", price * refill, 0))


def outcomes(d, key, calls=CALLS, refill=REFILL, call_cost=CALL_COST):
    """What each list brings, read from the answer key: what happened with the call minus what would have happened without it."""
    k = d[["booking_id"]].merge(key, on="booking_id")
    a, b = k.outcome_no_call.to_numpy(), k.outcome_call.to_numpy()
    gain = worth(b, d.price.to_numpy(), refill) - worth(a, d.price.to_numpy(), refill)
    rows = {}
    for name, s in lists(d, key).items():
        pos = d.assign(s=s).groupby(["clinic_id", "visit_date"]).s.rank(ascending=False, method="first").to_numpy()
        on = pos <= calls
        rows[name] = tally(a, b, gain, on, call_cost)
    rows["pays"] = tally(a, b, gain, d.gain.to_numpy() > call_cost, call_cost)   # no fixed number: call whenever the gain beats the cost
    ceiling = (k.true_kept.to_numpy() + k.true_moved.to_numpy() * refill) * d.price.to_numpy()
    rows["answer_key_pays"] = tally(a, b, gain, ceiling > call_cost, call_cost)   # the same rule with perfect knowledge: a ceiling, not a choice
    rows["everyone"] = tally(a, b, gain, np.ones(len(d), bool), call_cost)
    return rows


def tally(a, b, gain, on, call_cost):
    n = int(on.sum())
    return {"calls": n, "would_have_missed": int((a[on] == "missed").sum()), "visits_kept": int(((a == "missed") & (b == "came") & on).sum()),
            "moved_in_time": int(((a == "missed") & (b == "moved in time") & on).sum()), "value": round(float(gain[on].sum())),
            "cost": round(n * call_cost), "net": round(float(gain[on].sum() - n * call_cost)), "net_per_call": round(float(gain[on].mean() - call_cost), 2)}


def double_book(d, key, slots=CALLS, seed=11):
    """Gives the riskiest slots a second client. The second client comes as often as the group's average client does."""
    k = d[["booking_id"]].merge(key, on="booking_id")
    first = (k.outcome_no_call == "came").to_numpy()
    second = np.random.default_rng(seed).random(len(d)) < first.mean()
    pos = d.groupby(["clinic_id", "visit_date"]).risk.rank(ascending=False, method="first").to_numpy()
    on, hard = pos <= slots, (d.neighbourhood <= 10).to_numpy()
    both = on & first & second
    bands = []
    for lo, hi in [(0, .1), (.1, .2), (.2, .3), (.3, .4), (.4, .5), (.5, 1)]:
        w = d.risk.between(lo, hi, inclusive="left").to_numpy()
        if w.sum(): bands.append({"from": lo, "to": hi, "bookings": int(w.sum()), "missed": round(float(1 - first[w].mean()), 4), "both_come": round(float((first & second)[w].mean()), 4)})
    return {"slots": int(on.sum()), "both_came": int(both.sum()), "both_share": round(float(both.sum() / on.sum()), 4), "empty_saved": int((on & ~first & second).sum()),
            "minutes_clash": int(d.minutes.to_numpy()[both].sum()), "hard_share_of_bookings": round(float(hard.mean()), 4), "hard_share_of_slots": round(float(hard[on].mean()), 4),
            "hard_share_of_clashes": round(float(hard[both].mean()), 4), "clash_rate_hard": round(float(both[hard].mean()), 4), "clash_rate_other": round(float(both[~hard].mean()), 4), "bands": bands}


def fairness(d, key):
    k = d[["booking_id"]].merge(key, on="booking_id")
    miss, hard = (k.outcome_no_call == "missed").to_numpy(), (d.neighbourhood <= 10).to_numpy()
    out = {g: {"bookings": int(w.sum()), "missed": round(float(miss[w].mean()), 4), "predicted": round(float(d.risk[w].mean()), 4)} for g, w in (("hard", hard), ("other", ~hard))}
    for name, s in lists(d, key).items():
        on = d.assign(s=s).groupby(["clinic_id", "visit_date"]).s.rank(ascending=False, method="first").to_numpy() <= CALLS
        after = np.where(on, k.outcome_call == "missed", miss)
        out[name] = {"share_of_calls_hard": round(float(hard[on].mean()), 4), "missed_after_hard": round(float(after[hard].mean()), 4), "missed_after_other": round(float(after[~hard].mean()), 4)}
    return out


def quality(d, key):
    k = d[["booking_id"]].merge(key, on="booking_id")
    y = (k.outcome_no_call == "missed").to_numpy()
    q = pd.qcut(d.risk, 10, labels=False).to_numpy()
    flag = d.groupby(["clinic_id", "visit_date"]).risk.rank(ascending=False, method="first").to_numpy() <= CALLS
    return {"auc": round(roc_auc_score(y, d.risk), 4), "auc_best_possible": round(roc_auc_score(y, k.true_risk), 4), "average_precision": round(average_precision_score(y, d.risk), 4),
            "missed": round(float(y.mean()), 4), "listed_and_missed": round(float(y[flag].mean()), 4), "missed_that_were_listed": round(float(flag[y].mean()), 4),
            "tenths": [{"predicted": round(float(d.risk[q == t].mean()), 4), "missed": round(float(y[q == t].mean()), 4)} for t in range(10)]}


def report(s, key, models):
    """Everything the article uses, from one scored set of bookings."""
    k = s[["booking_id"]].merge(key, on="booking_id")
    miss = (k.outcome_no_call == "missed").to_numpy()
    out = {"bookings": len(s), "value_booked": int(s.price.sum()), "value_missed": int(s.price[miss].sum()), "missed": int(miss.sum()), "won_back": round(models["won_back"], 4),
           "quality": quality(s, key), "choices": outcomes(s, key), "double_booking": double_book(s, key), "fairness": fairness(s, key)}
    out["by_number_of_calls"] = {n: {c: v["net"] for c, v in outcomes(s, key, calls=n).items() if c not in ("pays", "everyone")} for n in (1, 2, 3, 4, 6, 8, 10, 15)}
    on = (s.gain > CALL_COST).to_numpy()
    hard = (s.neighbourhood <= 10).to_numpy()
    a, b = k.outcome_no_call.to_numpy(), k.outcome_call.to_numpy()
    out["pays"] = {"by_service": s[on].service.value_counts().to_dict(), "line": {x: round(CALL_COST / models["won_back"] / p, 4) for x, p in zip(*[s.drop_duplicates("service")[c] for c in ("service", "price")])},
                   "per_clinic_day": round(float(on.sum() / s.groupby(["clinic_id", "visit_date"]).ngroups), 2), "hard_share_of_calls": round(float(hard[on].mean()), 4),
                   "missed_despite_call": int(((a == "missed") & (b == "missed") & on).sum()), "called_but_coming_anyway": int(((a == "came") & on).sum()), "missed_not_listed": int((miss & ~on).sum())}
    lead = pd.cut(s.days_ahead, [0, 7, 14, 28, 60, 200], labels=["up to 7", "8 to 14", "15 to 28", "29 to 60", "over 60"])
    out["missed_by_wait"] = pd.Series(miss).groupby(lead.to_numpy()).mean().round(4).to_dict()
    out["missed_by_last"] = {str(g): round(float(miss[(s.missed_last == g).to_numpy()].mean()), 4) for g in (0, 1)}
    out["missed_by_text"] = {str(g): round(float(miss[(s.confirmed == g).to_numpy()].mean()), 4) for g in (False, True)}
    return out
