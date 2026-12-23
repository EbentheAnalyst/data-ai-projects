"""Checks the cleaning and the models on made-up complaints whose true answers are known."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parents[1]))
import complaints as c


def made_up(n=1500):
    r = np.random.default_rng(1)
    fee = r.random(n) < 0.5
    paid = r.random(n) < np.where(fee, 0.6, 0.05)
    return pd.DataFrame({"Complaint ID": np.arange(n), "Date received": "2024-01-05", "Product": "Checking or savings account", "Sub-product": None, "Issue": "Managing an account",
        "Sub-issue": None, "Company": r.choice(["A", "B"], n), "State": "NY", "Tags": None, "Company public response": "x", "Company response to consumer": np.where(paid, c.PAID, "Closed with explanation"),
        "Consumer complaint narrative": [f"They {'charged a late fee' if f else 'closed my account'} {' '.join(r.choice(list('abcdefghijk'), 12))}" for f in fee]})


def test_cleaning_drops_what_it_should():
    raw = made_up(50)
    extra = raw.iloc[[0, 1, 2, 3]].copy()
    extra["Complaint ID"] = [0, 900, 901, 902]                         # a repeated number, then a copied story
    extra.iloc[2, extra.columns.get_loc("Consumer complaint narrative")] = " "
    extra.iloc[3, extra.columns.get_loc("Company response to consumer")] = "In progress"
    d, steps = c.clean(pd.concat([raw, extra]))
    assert [n for _, n in steps] == [54, 53, 52, 51, 50]


def test_words_find_what_the_form_cannot():
    d, _ = c.clean(made_up())
    a, b = d[:1000], d[1000:]
    auc = lambda m: c.scores(b.paid, m().fit(a, a.paid).predict(b))["auc"]
    assert min(auc(c.Words), auc(c.Full)) > 0.7 > 0.6 > auc(c.Form)


def test_cues_read_dollar_amounts():
    q = c.cues(pd.DataFrame({"story": ["They took {$1,200.50} and $35", "No money here!"]}))
    assert np.allclose(np.expm1(q.largest_amount), [1200.5, 0]) and np.allclose(np.expm1(q.smallest_amount), [35, 0]) and list(q.exclamations) == [0, 1]


def test_auc_within_company_ignores_differences_between_companies():
    import compare as m
    d = pd.DataFrame({"company": ["A"] * 4 + ["B"] * 4, "paid": [1, 1, 1, 0, 0, 0, 0, 1], "which_company": [1.0] * 4 + [0.0] * 4, "perfect": [1.0, 1, 1, 0, 0, 0, 0, 1]})
    assert list(m.pairs(d, ["which_company", "perfect"])(np.ones(8))) == [0.5, 1.0]
    assert c.scores(d.paid, d.which_company)["auc"] == 0.75


def test_every_saved_answer_is_complete():
    root = Path(__file__).parents[1] / "ai"
    a, s = pd.read_json(root / "answers.jsonl", lines=True), pd.read_csv(root / "sample.csv", dtype=str)
    assert len(a) == 4000 and a.id.is_unique and set(a.id) == set(s.id) and s.complaint_id.is_unique
    assert a.payout_chance.between(0, 100).all() and a.drop(columns="money").notna().all().all()
