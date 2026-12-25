# -*- coding: utf-8 -*-
"""Robustness checks that guard against the two classic quant traps:
lookahead bias and overfitting.
"""

import math

import numpy as np
import pandas as pd

from config import FACTORS, REBALANCE_TRADING_DAYS
from factors import DIRECTION, weekly_ic_series
from backtest import backtest


def _two_sided_p(t_stat: float) -> float:
    """Normal approximation of a two-sided p-value."""
    if t_stat is None or math.isnan(t_stat):
        return 1.0
    return math.erfc(abs(t_stat) / math.sqrt(2.0))


def data_quality(factor_df: pd.DataFrame, prices: dict) -> dict:
    """Summarise coverage and flag symbols with suspiciously short history."""
    counts = {k: len(v) for k, v in prices.items()}
    history = factor_df.groupby("ticker")["date"].agg(["min", "max", "count"]).reset_index()
    short_history = history[history["count"] < 400]["ticker"].tolist()
    return {
        "symbols_downloaded": len(counts),
        "symbols_in_factor_frame": int(factor_df["ticker"].nunique()),
        "date_min": str(factor_df["date"].min()),
        "date_max": str(factor_df["date"].max()),
        "short_history_symbols": short_history,
        "symbol_history": {k: int(v) for k, v in counts.items()},
    }


def factor_correlation_matrix(factor_df: pd.DataFrame) -> pd.DataFrame:
    """Average cross-sectional Spearman correlation between factor ranks.

    Factors are turned to their intended direction first, as in the backtest.
    """
    cols = [f["name"] for f in FACTORS]
    mat = pd.DataFrame(index=cols, columns=cols, dtype=float)
    for a in cols:
        for b in cols:
            if a == b:
                mat.loc[a, b] = 1.0
                continue
            corr = factor_df.groupby("date").apply(
                lambda g: (g[a] * DIRECTION[a]).rank().corr((g[b] * DIRECTION[b]).rank()),
                include_groups=False
            ).dropna()
            mat.loc[a, b] = corr.mean() if len(corr) else np.nan
    return mat


def rolling_ic_summary(factor_df: pd.DataFrame, window: int = 52) -> list[dict]:
    """Report rolling-IC stability for each factor; window is in weeks."""
    rows = []
    for f in FACTORS:
        col = f["name"]
        ic = weekly_ic_series(factor_df, col)
        if len(ic) < window:
            continue
        roll = ic.rolling(window).mean().dropna()
        sign_changes = int((np.sign(roll).diff().fillna(0) != 0).sum())
        rows.append(
            {
                "factor": col,
                "rolling_ic_last": float(roll.iloc[-1]),
                "rolling_ic_min": float(roll.min()),
                "rolling_ic_max": float(roll.max()),
                "rolling_ic_positive_share": float((roll > 0).mean()),
                "sign_changes": sign_changes,
            }
        )
    return rows


def cost_sensitivity(factor_df: pd.DataFrame, benchmark_prices: pd.DataFrame,
                     costs=(0.0, 0.0005, 0.001, 0.002)) -> list[dict]:
    """Run the backtest at several cost levels to test robustness."""
    rows = []
    for cost in costs:
        res = backtest(factor_df, benchmark_prices, cost_per_side=cost)
        rows.append(
            {
                "cost_per_side": cost,
                "annualized_return": res["portfolio_annualized_return"],
                "excess_return": res["excess_return"],
                "sharpe": res["sharpe"],
            }
        )
    return rows


def walk_forward(factor_df: pd.DataFrame, benchmark_prices: pd.DataFrame,
                 train_frac: float = 0.6) -> dict:
    """Evaluate a fixed factor composite on a true out-of-sample window."""
    dates = sorted(factor_df["date"].unique())
    split_idx = int(len(dates) * train_frac)
    train_max = dates[split_idx - 1]
    test_min = dates[split_idx]
    test_max = dates[-1]
    # An IC looks one week ahead.  Stop the training ICs a week early so that
    # none of them uses a price from the test window.
    train_ic_max = dates[split_idx - 1 - REBALANCE_TRADING_DAYS]

    train_ic = {}
    test_ic = {}
    for f in FACTORS:
        ic = weekly_ic_series(factor_df, f["name"])
        train_ic[f["name"]] = float(ic[ic.index <= train_ic_max].mean()) \
            if len(ic[ic.index <= train_ic_max]) else np.nan
        test_ic[f["name"]] = float(ic[ic.index >= test_min].mean()) \
            if len(ic[ic.index >= test_min]) else np.nan

    oos = backtest(factor_df, benchmark_prices, min_date=test_min, max_date=test_max)
    return {
        "train_start": str(dates[0]),
        "train_end": str(train_max),
        "test_start": str(test_min),
        "test_end": str(test_max),
        "train_ic": train_ic,
        "test_ic": test_ic,
        "oos_annualized_return": oos["portfolio_annualized_return"],
        "oos_benchmark_annualized_return": oos["benchmark_annualized_return"],
        "oos_excess_return": oos["excess_return"],
        "oos_sharpe": oos["sharpe"],
        "oos_max_drawdown": oos["max_drawdown"],
        "oos_beats_benchmark": oos["beats_benchmark"],
    }


def significance_flags(ic_summary: pd.DataFrame) -> dict[str, bool]:
    """Bonferroni-style flag for how many factors survive multiple testing.

    A factor that is significant the WRONG way round does not count as working.
    """
    n = max(len(ic_summary), 1)
    alpha = 0.05 / n
    flags = {}
    for _, row in ic_summary.iterrows():
        p = _two_sided_p(row["t_stat"])
        flags[row["factor"]] = bool(p < alpha and row["t_stat"] > 0)
    return flags
