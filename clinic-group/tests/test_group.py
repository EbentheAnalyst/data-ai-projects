import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
import local_check, make_group


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    folder = tmp_path_factory.mktemp("group")
    make_group.main(folder)
    return local_check.main(folder)


def test_the_reports_add_up_to_too_many_patients(result):
    assert result["total"]["reported"][0] == 45149


def test_shared_meanings_give_the_published_numbers(result):
    patients, visits, revenue = result["total"]["shared"]
    assert (patients, visits, round(revenue, 2)) == (34523, 79978, 10412668.35)


def test_a_file_needs_two_matches_besides_the_birth_date():
    files = {1: ("1990", "li", "an", "111"), 2: ("1990", "li", "an", "222"), 3: ("1990", "li", "jo", "333"), 4: ("1991", "li", "an", "111")}
    who = local_check.people(files)
    assert who[1] == who[2] and len({who[1], who[3], who[4]}) == 3
