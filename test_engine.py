"""
Test suite for Baccarat Simulator API
Run: pytest tests/ -v
"""

import pytest
import numpy as np
from app.engine import (
    simulate_hands, run_monte_carlo,
    stress_test_table_limits, STRATEGIES
)


# ---------------------------------------------------------------------------
# Engine Tests
# ---------------------------------------------------------------------------

class TestSimulateHands:
    def test_output_shape(self):
        n = 10_000
        result = simulate_hands(n, seed=42)
        for key in ("player_wins", "banker_wins", "ties"):
            assert result[key].shape == (n,)

    def test_outcomes_mutually_exclusive(self):
        result = simulate_hands(10_000, seed=0)
        overlap = (result["player_wins"] & result["banker_wins"]).sum()
        assert overlap == 0, "Player and Banker cannot both win"

    def test_outcomes_exhaustive(self):
        result = simulate_hands(10_000, seed=1)
        total = (result["player_wins"] | result["banker_wins"] | result["ties"]).sum()
        assert total == 10_000

    def test_banker_edge(self):
        """Banker should win slightly more than player (house edge)."""
        result = simulate_hands(500_000, seed=99)
        banker_pct = result["banker_wins"].mean()
        player_pct = result["player_wins"].mean()
        assert banker_pct > player_pct, "Banker should have edge over player"
        assert 0.44 < banker_pct < 0.48, f"Unexpected banker win rate: {banker_pct}"

    def test_tie_rate(self):
        result = simulate_hands(500_000, seed=7)
        tie_rate = result["ties"].mean()
        assert 0.09 < tie_rate < 0.11, f"Unexpected tie rate: {tie_rate}"

    def test_reproducible_with_seed(self):
        r1 = simulate_hands(1000, seed=42)
        r2 = simulate_hands(1000, seed=42)
        np.testing.assert_array_equal(r1["player_wins"], r2["player_wins"])

    def test_performance(self):
        import time
        t0 = time.perf_counter()
        simulate_hands(1_000_000)
        elapsed = time.perf_counter() - t0
        assert elapsed < 5.0, f"1M hands took {elapsed:.2f}s — too slow"


# ---------------------------------------------------------------------------
# Strategy Tests
# ---------------------------------------------------------------------------

class TestStrategies:
    @pytest.mark.parametrize("strategy", list(STRATEGIES.keys()))
    def test_strategy_runs(self, strategy):
        result = run_monte_carlo(
            strategy_name=strategy,
            bankroll=5000,
            bet_unit=25,
            n_hands=100,
            n_simulations=50,
            seed=42,
        )
        assert 0 <= result.ruin_probability <= 100
        assert result.max_drawdown >= 0
        assert result.execution_time_ms > 0

    def test_flat_betting_low_ruin(self):
        """Flat betting should have very low ruin rate."""
        result = run_monte_carlo("flat", 10000, 10, 200, 500, seed=42)
        assert result.ruin_probability < 5.0

    def test_martingale_high_ruin_low_limit(self):
        """Martingale with tiny table limit should be catastrophic."""
        result = run_monte_carlo(
            "martingale", 1000, 10, 200, 500,
            table_limit=100, seed=42
        )
        # With only 10x limit, ruin should be significant
        assert result.ruin_probability > 20.0

    def test_negative_ev(self):
        """All strategies should show negative EV (house always wins long-term)."""
        for strat in STRATEGIES:
            result = run_monte_carlo(strat, 5000, 25, 500, 200, seed=0)
            assert result.expected_value_per_hand < 0.1, \
                f"{strat} showed suspiciously positive EV"


# ---------------------------------------------------------------------------
# Stress Test
# ---------------------------------------------------------------------------

class TestStressTest:
    def test_table_limit_stress(self):
        results = stress_test_table_limits("martingale", 5000, 25, 200, 100)
        assert len(results) == 6
        for r in results:
            assert "table_limit" in r
            assert "ruin_probability" in r

    def test_higher_limit_lower_ruin_martingale(self):
        """For Martingale, higher table limit → lower ruin probability."""
        results = stress_test_table_limits("martingale", 5000, 25, 300, 200)
        ruin_rates = [r["ruin_probability"] for r in results]
        # Ruin should decrease as limit increases
        assert ruin_rates[0] > ruin_rates[-1], \
            "Martingale ruin should decrease with higher table limits"
