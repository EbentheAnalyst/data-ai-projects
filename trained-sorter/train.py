"""Trains the sorter on complaints that already have a team, then gives a probability for each team to complaints it has never seen.

Run: python train.py            Downloads the public files and trains. Allow about 5 minutes.
"""
import json
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from sample import clean, load, pick

HERE = Path(__file__).parent
STRENGTH = 10  # chosen on the setting group, see tune.py
SMALLER = (1_000, 10_000)  # also trained on less, to see what more examples bring


def runs(story):
    """Every run of eight words in a story."""
    w = re.findall(r"[a-z]+", story.lower().replace("xx", ""))
    return {" ".join(w[i:i + 8]) for i in range(len(w) - 7)}


def near_copies(train, new):
    """True for each training complaint that shares a quarter of its wording, or of the other's, with a complaint in new.

    Many complaints are built from the same template letter. Learning from one and being tested on another would flatter the model.
    """
    where, size = defaultdict(list), []
    for i, s in enumerate(new.story):
        r = runs(s)
        size.append(len(r))
        for x in r:
            where[x].append(i)
    copies = []
    for s in train.story:
        r = runs(s)
        shared = Counter(i for x in r if x in where for i in where[x])
        copies.append(any(n >= 0.25 * min(len(r), size[i]) for i, n in shared.items()))
    return np.array(copies)


def split(d):
    """Training complaints are from January to April, and none is in the setting or checking groups or a near copy of one that is."""
    picked = pick(d)
    train, new = d[(d.received < "2026-05") & ~d.complaint_id.isin(picked.complaint_id)], picked[picked.part != "pilot"]
    return train[~near_copies(train, new)], new


def words():
    """Single words and pairs of words, weighted so that rare ones count more."""
    return TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_features=300_000, sublinear_tf=True, strip_accents="unicode", dtype=np.float32)


def fit_predict(train, new):
    """Learns from train and returns one row of team probabilities for each complaint in new."""
    v = words()
    m = LogisticRegression(C=STRENGTH, max_iter=150, tol=1e-3).fit(v.fit_transform(train.story), train.team)
    return pd.DataFrame(m.predict_proba(v.transform(new.story)), columns=m.classes_, index=new.index)


def main(folder="/tmp/cfpb", out=HERE):
    train, new = split(clean(load(folder)))
    assert not set(train.complaint_id) & set(new.complaint_id)
    assert train.received.max() < new[new.part == "checking"].received.min()
    sizes = []
    for n in (*SMALLER, len(train)):
        t = time.time()
        p = fit_predict(train.sample(n, random_state=0), new)
        wrong = p.idxmax(axis=1) != new.team
        sizes.append({"examples": n, "wrong": int(wrong[new.part == "checking"].sum()), "seconds": round(time.time() - t)})
        print(sizes[-1], flush=True)
    pd.concat([new[["complaint_id", "part", "team"]], p.round(5)], axis=1).to_json(Path(out) / "predictions.jsonl", orient="records", lines=True)
    (Path(out) / "training.json").write_text(json.dumps(sizes, indent=1))
    return sizes


if __name__ == "__main__":
    main()
