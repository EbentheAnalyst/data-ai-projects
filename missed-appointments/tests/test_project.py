"""Run python make_bookings.py out and python local_check.py out first, then python -m pytest."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import decide

read = lambda n: json.loads((ROOT / f"results/{n}.json").read_text())


@pytest.fixture(scope="module")
def data():
    b, c, k = (pd.read_parquet(ROOT / f"out/{n}.parquet") for n in ("bookings", "clients", "answer_key"))
    return b, c, k, decide.add_features(b, c)


def test_nothing_later_than_four_days_before_the_visit_is_used(data):
    d = data[3]
    for client in d.client_id.drop_duplicates().sample(150, random_state=1):
        mine = d[d.client_id == client]
        for r in mine.itertuples():
            seen = mine[mine.visit_date <= r.visit_date - pd.Timedelta(days=4)]
            assert r.past_visits == len(seen)
            assert r.past_missed == (seen.outcome == "missed").sum()


def test_answer_key_agrees_with_what_was_booked(data):
    b, _, k, _ = data
    m = b.merge(k, on="booking_id")
    assert len(m) == len(b) == b.booking_id.nunique()
    assert (m.outcome == np.where(m.called, m.outcome_call, m.outcome_no_call)).all()


def test_pilot_was_a_coin_flip(data):
    d = data[3]
    p = decide.between(d, decide.PILOT)
    assert abs(p.called.mean() - .5) < .02
    assert abs(p[p.called].days_ahead.mean() - p[~p.called].days_ahead.mean()) < 1


def test_neighbourhood_stays_out_of_the_model():
    assert "neighbourhood" not in decide.FEATURES


def test_money_adds_up():
    for name, c in read("results")["choices"].items():
        assert c["net"] == pytest.approx(c["value"] - c["cost"]), name
        assert c["cost"] == c["calls"] * decide.CALL_COST


def test_databricks_and_local_runs_agree():
    ours, theirs = read("local"), read("results")
    for name, c in theirs["choices"].items():
        assert ours["choices"][name] == pytest.approx(c), name
    for part in ("quality", "double_booking"):
        for key, v in theirs[part].items():
            if isinstance(v, (int, float)): assert ours[part][key] == pytest.approx(v), key
