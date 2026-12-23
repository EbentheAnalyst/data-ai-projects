import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parents[1]))
from compare import paired, together, wrong_when_keeping
from train import near_copies

LETTER = "I am writing to dispute this debt because the collector never sent me the notice that the law requires within five days of first contact"


def test_a_template_letter_counts_as_a_near_copy():
    train = pd.DataFrame({"story": ["Hello. " + LETTER + " Please help.", "My mortgage payment was lost by the bank and now they charge me a late fee every single month"]})
    assert near_copies(train, pd.DataFrame({"story": [LETTER]})).tolist() == [True, False]


def test_a_very_short_story_is_never_a_near_copy():
    assert near_copies(pd.DataFrame({"story": ["too short"]}), pd.DataFrame({"story": [LETTER]})).tolist() == [False]


def test_ties_at_the_edge_are_shared_out():
    assert wrong_when_keeping([True, False, True, False], [.9, .5, .5, .1], 2) == 0.5


def test_no_score_goes_last():
    assert wrong_when_keeping([True, False], [.1, np.nan], 1) == 0


def test_paired_counts_only_the_differences():
    r = paired(np.array([True, False, False]), np.array([False, True, True]))
    assert (r["fixed"], r["broken"]) == (2, 1)


def test_together_learns_whom_to_trust():
    rng = np.random.default_rng(0)
    team = rng.choice(["a", "b"], 400)
    d = pd.DataFrame({"team": team, "ai": rng.choice(["a", "b"], 400), "ai_sure": .8, "a": np.where(team == "a", .9, .1)})
    d["b"] = 1 - d.a
    answer, _ = together(d[:200], d[200:], ["a", "b"])
    assert (answer == d.team[200:]).mean() > .95
