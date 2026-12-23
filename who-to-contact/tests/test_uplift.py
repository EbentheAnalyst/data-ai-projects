"""Checks the method on made-up customers whose true answers are known. Run: python -m pytest"""
import numpy as np
import pytest

import uplift as u


@pytest.fixture(scope="module")
def fake():
    """Contact adds 20 points for people with x0 = 1 and nothing for the rest. x1 only drives visits that happen anyway."""
    g = np.random.default_rng(0)
    n = 40_000
    X = np.column_stack([g.integers(0, 2, n), g.integers(0, 2, n), g.normal(size=n)]).astype(float)
    w = g.integers(0, 2, n)
    y = (g.random(n) < 0.05 + 0.30 * X[:, 1] + 0.20 * w * X[:, 0]).astype(int)
    half = n // 2
    return X[:half], w[:half], y[:half], X[half:], w[half:], y[half:]


def test_difference_and_gain_by_hand():
    y, w = np.array([1, 1, 0, 1, 0, 0]), np.array([1, 1, 1, 0, 0, 0])
    assert u.difference(y, w) == pytest.approx(2 / 3 - 1 / 3)
    chosen = np.array([1, 1, 0, 1, 1, 0])  # contacted: 1, 1; not contacted: 1, 0
    assert u.gain(chosen, y, w) == pytest.approx(1000 * 4 / 6 * 0.5)


def test_weights_match_repeated_rows():
    g = np.random.default_rng(1)
    y, w, c, k = g.integers(0, 2, 500), g.integers(0, 2, 500), g.integers(0, 2, 500), g.integers(0, 4, 500)
    assert u.gain(c, y, w, k) == pytest.approx(u.gain(np.repeat(c, k), np.repeat(y, k), np.repeat(w, k)))


def test_top_share_size_and_order():
    c = u.top_share(np.arange(100), 0.25)
    assert c.sum() == 25 and c[75:].all()


@pytest.mark.parametrize("name", u.UPLIFT_MODELS)
def test_uplift_models_find_the_people_contact_changes(fake, name):
    X, w, y, Xt, wt, yt = fake
    s = u.UPLIFT_MODELS[name](X, w, y, Xt)
    assert s[Xt[:, 0] == 1].mean() == pytest.approx(0.20, abs=0.03)
    assert s[Xt[:, 0] == 0].mean() == pytest.approx(0.00, abs=0.03)
    assert u.qini(s, yt, wt) > 1.5 * u.qini(u.likely_visitors(X, w, y, Xt), yt, wt)


def test_qini_is_zero_for_a_random_score(fake):
    *_, wt, yt = fake
    g = np.random.default_rng(2)
    assert np.mean([u.qini(g.random(len(yt)), yt, wt) for _ in range(20)]) == pytest.approx(0, abs=1.5)


def test_qini_draws_match_qini_without_resampling(fake):
    *_, wt, yt = fake
    s = np.random.default_rng(3).random(len(yt))
    assert u.qini_draws(s, yt, wt, np.ones((1, len(yt))))[0] == pytest.approx(u.qini(s, yt, wt))
