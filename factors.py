# -*- coding: utf-8 -*-
"""Factor computation and cross-sectional IC / IR statistics."""

import numpy as np
import pandas as pd

from config import FACTORS, REBALANCE_TRADING_DAYS


DIRECTION = {f["name"]: f["direction"] for f in FACTORS}


def compute_factor_frame(prices: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Build a long factor frame with forward one-week returns."""
    frames = []
    for ticker, df in prices.items():
        if df.empty:
            continue
        p = df.set_index("date")["adj_close"].astype(float).sort_index()
        p = p[~p.index.duplicated(keep="last")]
        if len(p) < 280:
            continue

        ret_1d = p.pct_change()
        f = pd.DataFrame(index=p.index)
        f["ticker"] = ticker
        f["ret_1d"] = ret_1d
        f["fwd_ret_1w"] = p.shift(-5) / p - 1.0
        f["mom_12_1"] = p.shift(21) / p.shift(252) - 1.0
        f["mom_3_1"] = p.shift(21) / p.shift(63) - 1.0
        f["vol_60"] = ret_1d.rolling(60).std()
        f["high_52w"] = p / p.rolling(252).max()
        f["trend_50"] = p / p.rolling(50).mean() - 1.0
        frames.append(f.reset_index())

    if not frames:
        raise RuntimeError("no valid price series after factor computation")
    factor_df = pd.concat(frames, ignore_index=True)
    factor_cols = [x["name"] for x in FACTORS]
    factor_df = factor_df.dropna(subset=factor_cols + ["fwd_ret_1w"])
    return factor_df


def _cross_sectional_rank_ic(group: pd.DataFrame, factor: str) -> float:
    """Spearman rank IC, with the factor turned to its intended direction.

    vol_60 has direction -1, so a positive IC means that LOW volatility stocks
    earned more, the same way the backtest scores them.
    """
    if len(group) < 10 or group[factor].nunique() < 3 or group["fwd_ret_1w"].nunique() < 3:
        return np.nan
    x = (group[factor] * DIRECTION[factor]).rank()
    y = group["fwd_ret_1w"].rank()
    return x.corr(y)


def daily_ic_series(factor_df: pd.DataFrame, factor: str) -> pd.Series:
    """Return the rank IC on every trading day, indexed by date.

    Neighbouring days share four of their five forward-return days, so these
    values are fine for an average but must not be counted as independent
    observations.  Use weekly_ic_series for t-stats.
    """
    return factor_df.groupby("date").apply(
        lambda g: _cross_sectional_rank_ic(g, factor), include_groups=False
    ).dropna()


def weekly_ic_series(factor_df: pd.DataFrame, factor: str) -> pd.Series:
    """Return one rank IC per week, on the same dates the backtest rebalances.

    The forward-return windows do not overlap, so one row is one real week.
    """
    dates = sorted(factor_df["date"].unique())[::REBALANCE_TRADING_DAYS]
    return daily_ic_series(factor_df[factor_df["date"].isin(dates)], factor)


def ic_ir_summary(factor_df: pd.DataFrame, min_dates: int = 30) -> pd.DataFrame:
    """Return factor-level IC / IR statistics over non-overlapping weeks."""
    factor_cols = [x["name"] for x in FACTORS]
    rows = []
    for factor in factor_cols:
        ic = weekly_ic_series(factor_df, factor)
        if len(ic) < min_dates:
            continue
        mean_ic = ic.mean()
        std_ic = ic.std(ddof=1)
        ir_annual = mean_ic / std_ic * np.sqrt(52) if std_ic else np.nan
        t_stat = mean_ic / (std_ic / np.sqrt(len(ic))) if std_ic else np.nan
        hit_rate = (ic > 0).mean()
        rows.append(
            {
                "factor": factor,
                "mean_ic": mean_ic,
                "std_ic": std_ic,
                "ir_annualized": ir_annual,
                "t_stat": t_stat,
                "ic_hit_rate": hit_rate,
                "n_weeks": len(ic),
            }
        )
    return pd.DataFrame(rows)
