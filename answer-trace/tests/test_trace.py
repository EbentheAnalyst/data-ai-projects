import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from trace_answers import ANSWERS, SOURCE, average_check, said, traced


def test_reads_figures():
    assert said("$4.92 billion has been paid") == (Decimal("4920000000"), Decimal("10000000"))
    assert said("88.48% of claims") == (Decimal("88.48"), Decimal("0.01"))
    assert said("The average was $110,066.\n\nBased on 48,833") == (Decimal("110066"), Decimal(1))


def test_a_wrong_figure_is_not_traced():
    a = dict(ANSWERS[0], answer="$4.93 billion has been paid")
    assert not traced(a)


def test_every_answer_is_traced():
    assert len(ANSWERS) == 28
    assert all(traced(a) for a in ANSWERS)


def test_the_groups_add_up():
    assert int(SOURCE["ian_blank"]) + int(SOURCE["ian_zero"]) + int(SOURCE["ian_paid"]) == int(SOURCE["q2_claims"])


def test_genies_average_leaves_out_the_blank_claims():
    v = average_check()
    assert round(v["claims with an amount, zero or more"], 2) == Decimal(SOURCE["q4_average_gross"])
    assert round(v["all claims"]) == 100742 and round(v["claims that were paid"]) == 125472


def test_made_up_update_moves_the_average_as_expected():
    paid = 39195
    moved = (Decimal("4916804954.53") + 50 * 10000) / paid
    assert round(moved, 2) == Decimal(SOURCE["replay"]["after_made_up_update"])
