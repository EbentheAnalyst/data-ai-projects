"""Uplift modelling: who changes behaviour because we contacted them?

Small, tested building blocks. run.py puts them together.
"""
from __future__ import annotations

import hashlib
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, LGBMRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

DATA_URL = "https://hillstorm1.s3.us-east-2.amazonaws.com/hillstorm_no_indices.csv.gz"  # copy hosted by scikit-uplift
DATA_SHA256 = "00a6a868e05a9ffe7382da51629f6d6dce88c5acfc945e79d314ebc78fd3a2c0"  # of the unzipped file
FEATURES = ["recency", "log_history", "mens", "womens", "newbie", "rural", "urban", "web", "phone"]
ARMS = {"No E-Mail": 0, "Mens E-Mail": 1, "Womens E-Mail": 2}
SEED = 2026


# ---------- data ----------
def load(folder="data") -> pd.DataFrame:
    """Downloads the experiment once, checks it is the file we expect and adds the model inputs."""
    import gzip
    path = Path(folder) / "hillstrom.csv"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(DATA_URL, timeout=60) as r:
            path.write_bytes(gzip.decompress(r.read()))
    if hashlib.sha256(path.read_bytes()).hexdigest() != DATA_SHA256:
        raise ValueError(f"{path} is not the expected file")
    return add_features(pd.read_csv(path))


def add_features(d: pd.DataFrame) -> pd.DataFrame:
    """Every input is something the retailer knew before the email went out."""
    return d.assign(
        log_history=np.log(d.history),
        rural=(d.zip_code == "Rural").astype(int),
        urban=(d.zip_code == "Urban").astype(int),
        web=(d.channel != "Phone").astype(int),
        phone=(d.channel != "Web").astype(int),
        arm=d.segment.map(ARMS),
    )


# ---------- models: each takes training X, w (1 = contacted), y and returns scores for X_new ----------
def _logit():
    return make_pipeline(StandardScaler(), LogisticRegression(alpha=1 / 0.3))


def _boost(kind=LGBMClassifier, **kw):
    base = dict(n_estimators=120, learning_rate=0.03, num_leaves=8, min_child_samples=300,
                subsample=0.8, subsample_freq=1, verbose=-1, random_state=SEED, n_jobs=4)
    return kind(**{**base, **kw})


def _p(model, X):
    return model.predict_proba(X)[:, 1]


def two_models(make):
    """One model per group. The score is the difference."""
    def fit_score(X, w, y, X_new):
        contacted = make().fit(X[w == 1], y[w == 1])
        left_alone = make().fit(X[w == 0], y[w == 0])
        return _p(contacted, X_new) - _p(left_alone, X_new)
    return fit_score


def doubly_robust(X, w, y, X_new):
    """DR-learner: builds an unbiased estimate of each person's uplift, then learns to predict it."""
    p = np.zeros((len(y), 2))
    for fit, held in StratifiedKFold(5, shuffle=True, random_state=SEED).split(X, w * 2 + y):
        for k in (0, 1):
            m = w[fit] == k
            p[held, k] = _p(_logit().fit(X[fit][m], y[fit][m]), X[held])
    e = w.mean()
    pseudo = p[:, 1] - p[:, 0] + w * (y - p[:, 1]) / e - (1 - w) * (y - p[:, 0]) / (1 - e)
    return _boost(LGBMRegressor, n_estimators=80, num_leaves=6, min_child_samples=500).fit(X, pseudo).predict(X_new)


def likely_visitors(X, w, y, X_new):
    """The usual approach, for comparison: rank by chance of visiting, trained on contacted customers."""
    return _p(_logit().fit(X[w == 1], y[w == 1]), X_new)


# Other fair ways to build the usual model, so the comparison doesn't rest on one weak version.
USUAL_MODELS = {
    "Contacted customers, logistic": likely_visitors,
    "Contacted customers, boosted trees": lambda X, w, y, X_new: _p(_boost().fit(X[w == 1], y[w == 1]), X_new),
    "Customers left alone, logistic": lambda X, w, y, X_new: _p(_logit().fit(X[w == 0], y[w == 0]), X_new),
    "All customers, logistic": lambda X, w, y, X_new: _p(_logit().fit(X, y), X_new),
}


UPLIFT_MODELS = {
    "Two logistic models": two_models(_logit),
    "Two boosted-tree models": two_models(_boost),
    "Doubly robust boosted trees": doubly_robust,
}


# ---------- measurement ----------
def difference(y, w, weights=None):
    """Average outcome if contacted minus average outcome if not, per person."""
    k = np.ones(len(y)) if weights is None else weights
    return (k * w * y).sum(-1) / (k * w).sum(-1) - (k * (1 - w) * y).sum(-1) / (k * (1 - w)).sum(-1)


def gain(chosen, y, w, weights=None):
    """Extra outcomes per 1,000 customers if only `chosen` are contacted."""
    k = np.ones(len(y)) if weights is None else weights
    share = (k * chosen).sum(-1) / k.sum(-1)
    return 1000 * share * difference(y, w, k * chosen)


def top_share(score, share):
    """Marks the highest scores. Ties are broken at random so row order can't help."""
    jitter = np.random.default_rng(SEED).random(len(score))
    order = np.lexsort((jitter, -np.asarray(score)))
    out = np.zeros(len(score))
    out[order[: int(round(share * len(score)))]] = 1
    return out


def qini(score, y, w, grid=np.arange(0.05, 1.0, 0.05)):
    """Average gain above random targeting, in extra visits per 1,000 customers. Zero means no better than random."""
    everyone = gain(np.ones(len(y)), y, w)
    return float(np.mean([gain(top_share(score, s), y, w) - s * everyone for s in grid]))


def qini_draws(score, y, w, weights, grid=np.arange(0.05, 1.0, 0.05)):
    """The same measure for every resample of the test set, for a 95% range."""
    everyone = gain(np.ones(len(y)), y, w, weights)
    return np.mean([gain(top_share(score, s), y, w, weights) - s * everyone for s in grid], axis=0)


def bootstrap_weights(n, reps=1000, seed=SEED):
    """How often each customer appears in each resample of the test set."""
    rng = np.random.default_rng(seed)
    return np.stack([np.bincount(rng.integers(0, n, n), minlength=n) for _ in range(reps)]).astype(np.float32)


def interval(draws):
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return [float(lo), float(hi)]
