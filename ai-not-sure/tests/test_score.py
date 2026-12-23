import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent.parent
sys.path.insert(0, str(HERE))
import sample
import score


def made(rows):
    return pd.DataFrame(rows, columns=["sure", "right"])


def test_no_score_goes_to_a_person():
    assert score.handled(made([(.9, True), (None, False), (.5, False)]), 0) == {"limit": 0.0, "alone": 2, "wrong": 1}


def test_limit_is_the_lowest_that_meets_the_goal():
    d = made([(.9, True)] * 100 + [(.8, True)] * 10 + [(.7, False)] * 50)
    assert score.choose(d, 5) == .71
    assert score.choose(d[:50], 5) is None  # too few complaints left


def test_answers_are_complete():
    d = score.load()
    assert d.groupby(["part", "run"]).size().to_dict() == {("setting", "score"): 1000, ("checking", "score"): 2000, ("checking", "button"): 2000, ("checking", "repeat"): 300}
    assert not d.duplicated(["complaint_id", "run"]).any() and d.sure.dropna().between(0, 1).all()


def test_saved_results_match_the_answers():
    r, d = json.loads((HERE / "results/results.json").read_text()), score.load()
    late = d[(d.part == "checking") & (d.run == "score")]
    assert r["curve"] == score.curve(late) and r["checking"]["right"] == late.right.sum()


def test_cleaning_drops_copies_and_short_stories():
    story = "They charged me twice for the same thing and nobody at the company will answer my calls or my letters about getting it back. "
    raw = pd.DataFrame({"complaint_id": ["1", "2", "3", "3"], "received": ["2026-01-01"] * 4, "product": ["Mortgage"] * 4, "story": [story * 2, story.upper() * 2 + "More.", "Too short", "Too short"]})
    assert list(sample.clean(raw).complaint_id) == ["1"]
