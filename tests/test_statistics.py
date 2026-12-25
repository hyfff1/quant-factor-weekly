# -*- coding: utf-8 -*-
"""Checks on made-up prices whose right answer is known in advance.

Run from the project folder:  python -m unittest discover tests
"""

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backtest import backtest  # noqa: E402
from config import COST_PER_SIDE, FACTORS, TOP_N  # noqa: E402
from factors import compute_factor_frame, ic_ir_summary, weekly_ic_series  # noqa: E402
from rolling_select import backtest_rolling  # noqa: E402
from validation import (  # noqa: E402
    factor_correlation_matrix,
    rolling_ic_summary,
    significance_flags,
    walk_forward,
)

FACTOR_NAMES = [f["name"] for f in FACTORS]


def make_prices(low_vol_wins: bool, n_stocks: int = 30, n_days: int = 700, seed: int = 7) -> dict:
    """Stock 0 is the calmest, the last one the wildest.  Drift follows calmness."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2020-01-01", periods=n_days).date
    prices = {}
    for i in range(n_stocks):
        rank = i / (n_stocks - 1)
        vol = 0.004 + 0.016 * rank
        drift = 0.004 * (0.5 - rank) * (1 if low_vol_wins else -1)
        path = 100 * np.exp(np.cumsum(rng.normal(drift, vol, n_days)))
        prices[f"S{i:02d}"] = pd.DataFrame({"date": dates, "adj_close": path})
    return prices


def make_factor_frame(n_dates: int, n_stocks: int, score, fwd_ret) -> pd.DataFrame:
    """Factor frame where score(day, stock) ranks stocks the same way in every factor."""
    dates = pd.bdate_range("2021-01-01", periods=n_dates).date
    rows = []
    for d, date in enumerate(dates):
        for s in range(n_stocks):
            row = {"date": date, "ticker": f"S{s:02d}", "fwd_ret_1w": fwd_ret(d, s)}
            for f in FACTORS:
                row[f["name"]] = f["direction"] * score(d, s)
            rows.append(row)
    return pd.DataFrame(rows)


def flat_benchmark(factor_df: pd.DataFrame, daily: float = 0.0) -> pd.DataFrame:
    dates = sorted(factor_df["date"].unique())
    return pd.DataFrame({"adj_close": 100 * (1 + daily) ** np.arange(len(dates))}, index=dates)


class DirectionTest(unittest.TestCase):
    def test_low_vol_factor_is_positive_when_low_vol_wins(self):
        summary = ic_ir_summary(compute_factor_frame(make_prices(low_vol_wins=True)))
        self.assertGreater(summary.set_index("factor").loc["vol_60", "mean_ic"], 0.05)

    def test_low_vol_factor_is_negative_when_high_vol_wins(self):
        summary = ic_ir_summary(compute_factor_frame(make_prices(low_vol_wins=False)))
        self.assertLess(summary.set_index("factor").loc["vol_60", "mean_ic"], -0.05)

    def test_rolling_selection_uses_low_vol_only_when_low_vol_wins(self):
        share = {}
        for low_vol_wins in (True, False):
            df = compute_factor_frame(make_prices(low_vol_wins))
            result = backtest_rolling(df, flat_benchmark(df))
            share[low_vol_wins] = result["selection_frequency"]["vol_60"]
        self.assertGreater(share[True], 0.9)
        self.assertLess(share[False], 0.1)

    def test_correlation_uses_the_intended_direction(self):
        # Every factor gives the same ranking once its direction is applied.
        df = make_factor_frame(10, 20, lambda d, s: s, lambda d, s: s * 0.001)
        corr = factor_correlation_matrix(df)
        self.assertAlmostEqual(corr.loc["vol_60", "mom_12_1"], 1.0)

    def test_significant_the_wrong_way_is_not_reported_as_working(self):
        flags = significance_flags(pd.DataFrame({"factor": ["a", "b"], "t_stat": [-5.0, 5.0]}))
        self.assertEqual(flags, {"a": False, "b": True})


class OverlapTest(unittest.TestCase):
    def test_one_ic_per_non_overlapping_week(self):
        df = compute_factor_frame(make_prices(low_vol_wins=True))
        all_dates = sorted(df["date"].unique())
        ic = weekly_ic_series(df, "mom_12_1")
        gaps = np.diff([all_dates.index(d) for d in ic.index])
        self.assertTrue((gaps == 5).all(), "forward-return windows overlap")
        n_weeks = ic_ir_summary(df).set_index("factor").loc["mom_12_1", "n_weeks"]
        self.assertEqual(n_weeks, int(np.ceil(len(all_dates) / 5)))

    def test_pure_noise_is_rarely_called_significant(self):
        # No factor works here, so about 5% of |t| should pass 1.96.
        hits = []
        for seed in range(30):
            rng = np.random.default_rng(seed)
            dates = pd.bdate_range("2020-01-01", periods=560).date
            prices = {
                f"S{i:02d}": pd.DataFrame(
                    {"date": dates, "adj_close": 100 * np.exp(np.cumsum(rng.normal(0, 0.015, 560)))})
                for i in range(20)
            }
            hits += list(ic_ir_summary(compute_factor_frame(prices))["t_stat"].abs() > 1.96)
        self.assertLess(np.mean(hits), 0.15)

    def test_rolling_window_is_52_weeks(self):
        # 200 trading days are only 40 weeks, too short for a 52-week window.
        df = make_factor_frame(200, 12, lambda d, s: s, lambda d, s: s * 0.001)
        self.assertEqual(rolling_ic_summary(df), [])

    def test_training_ic_does_not_look_into_the_test_window(self):
        # The IC is +1 while the week ends inside the training part, -1 after that.
        n_dates, split = 200, 120
        df = make_factor_frame(
            n_dates, 20, lambda d, s: s,
            lambda d, s: s * 0.001 if d + 5 <= split - 1 else -s * 0.001)
        result = walk_forward(df, flat_benchmark(df))
        self.assertAlmostEqual(result["train_ic"]["mom_12_1"], 1.0)


class BacktestAccountingTest(unittest.TestCase):
    def test_a_swap_pays_for_the_sell_and_the_buy(self):
        # Prices never move and all holdings are replaced every week.
        def score(d, s):
            return s if (d // 5) % 2 == 0 else -s
        df = make_factor_frame(26, 2 * TOP_N, score, lambda d, s: 0.0)
        expected = (1 - COST_PER_SIDE) * (1 - 2 * COST_PER_SIDE) ** 4
        for run in (backtest, backtest_rolling):
            with self.subTest(run.__name__):
                curve = run(df, flat_benchmark(df))["curve"]
                self.assertAlmostEqual(curve[-1]["equity"], expected, places=12)

    def test_portfolio_and_benchmark_cover_the_same_weeks(self):
        # Every stock and the benchmark rise 0.1% a day, so the excess is zero.
        daily = 0.001
        df = make_factor_frame(61, 20, lambda d, s: s, lambda d, s: (1 + daily) ** 5 - 1)
        for run in (backtest, backtest_rolling):
            with self.subTest(run.__name__):
                result = run(df, flat_benchmark(df, daily), cost_per_side=0.0)
                self.assertAlmostEqual(result["excess_return"], 0.0, places=9)


if __name__ == "__main__":
    unittest.main()
