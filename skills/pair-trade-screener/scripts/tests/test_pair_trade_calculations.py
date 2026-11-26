"""Tests for pair-trade-screener calculation helpers (offline, no API calls)"""

import find_pairs
import numpy as np
import pandas as pd
import pytest


def _series(values, start="2024-01-01"):
    idx = pd.date_range(start, periods=len(values), freq="D")
    return pd.Series(values, index=idx)


def _cointegrated_pair(n=300, seed=0):
    rng = np.random.default_rng(seed)
    b = _series(100 + np.cumsum(rng.normal(0, 1, n)))
    noise = _series(rng.normal(0, 0.5, n))
    a = 2.0 * b + noise
    return a, b


def test_get_api_key_prefers_argument(monkeypatch):
    monkeypatch.setenv("FMP_API_KEY", "env_key")
    assert find_pairs.get_api_key("arg_key") == "arg_key"


def test_get_api_key_from_env(monkeypatch):
    monkeypatch.setenv("FMP_API_KEY", "env_key")
    assert find_pairs.get_api_key(None) == "env_key"


def test_get_api_key_missing_exits(monkeypatch):
    monkeypatch.delenv("FMP_API_KEY", raising=False)
    with pytest.raises(SystemExit) as exc:
        find_pairs.get_api_key(None)
    assert exc.value.code == 1


def test_correlation_high_for_related_series():
    a, b = _cointegrated_pair()
    assert find_pairs.calculate_correlation(a, b) > 0.95


def test_correlation_requires_enough_overlap():
    a = _series(np.arange(50, dtype=float))
    b = _series(np.arange(50, dtype=float))
    assert find_pairs.calculate_correlation(a, b) is None


def test_beta_recovers_hedge_ratio():
    a, b = _cointegrated_pair()
    result = find_pairs.calculate_beta(a, b)
    assert result["beta"] == pytest.approx(2.0, abs=0.1)
    assert result["r_squared"] > 0.9


def test_cointegration_detects_stationary_spread():
    a, b = _cointegrated_pair()
    beta = find_pairs.calculate_beta(a, b)["beta"]
    result = find_pairs.test_cointegration(a, b, beta)
    assert result is not None
    assert result["is_cointegrated"] is True
    assert result["p_value"] < 0.05


def test_zscore_of_constant_spread_is_none():
    assert find_pairs.calculate_current_zscore(_series([1.0] * 100)) is None


def test_zscore_sign_for_high_last_value():
    values = [0.0, 1.0] * 50 + [10.0]
    assert find_pairs.calculate_current_zscore(_series(values)) > 2


def test_half_life_none_for_random_walk_like_series():
    # phi >= 1 (strong trend) -> no mean reversion
    assert find_pairs.calculate_half_life(_series(np.arange(200, dtype=float))) is None
