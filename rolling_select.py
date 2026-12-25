# -*- coding: utf-8 -*-
"""Rolling factor selection backtest.

Every rebalance date we choose factors using only trailing IC that was fully
realised before that date.  The selection decision lags the IC series by one
rebalance period, so no future information leaks into the backtest.  The IC is
already turned to each factor's intended direction, so "positive" means that
the factor worked the way the composite uses it.
"""

import numpy as np
import pandas as pd

from config import COST_PER_SIDE, FACTORS, REBALANCE_TRADING_DAYS, TOP_N
from backtest import traded_fraction
from factors import daily_ic_series


def _zscore(series: pd.Series) -> pd.Series:
    return (series - series.mean()) / (series.std() + 1e-12)


def _window_return(prices: pd.Series, start, end) -> float:
    mask = (prices.index >= start) & (prices.index <= end)
    if mask.sum() < 2:
        return np.nan
    window = prices.loc[mask]
    return window.iloc[-1] / window.iloc[0] - 1.0


def backtest_rolling(factor_df: pd.DataFrame, benchmark_prices: pd.DataFrame,
                     ic_lookback_days: int = 252,
                     min_ic_obs: int = 20,
                     cost_per_side: float | None = None) -> dict:
    """Run a long-only backtest where the active factor set changes over time."""
    cost = COST_PER_SIDE if cost_per_side is None else cost_per_side
    factor_cols = [f["name"] for f in FACTORS]
    all_dates = sorted(factor_df["date"].unique())
    date_pos = {d: i for i, d in enumerate(all_dates)}
    ic_series = {c: daily_ic_series(factor_df, c) for c in factor_cols}

    rebalance_dates = all_dates[::REBALANCE_TRADING_DAYS]
    holdings = None
    equity = 1.0
    curve = []
    selection_log = []

    for i, dt in enumerate(rebalance_dates):
        if i + 1 >= len(rebalance_dates):
            break
        cutoff_pos = max(date_pos[dt] - REBALANCE_TRADING_DAYS, 0)
        cutoff_date = all_dates[cutoff_pos]

        selected = []
        for col in factor_cols:
            avail = ic_series[col][ic_series[col].index <= cutoff_date]
            if len(avail) < min_ic_obs:
                continue
            if avail.tail(ic_lookback_days).mean() > 0:
                selected.append(col)
        if not selected:
            selected = list(factor_cols)

        row = factor_df[factor_df["date"] == dt].copy()
        z_parts = []
        for f in FACTORS:
            if f["name"] not in selected:
                continue
            z_parts.append(_zscore(row[f["name"]]) * f["direction"])
        if not z_parts:
            continue
        row["composite"] = sum(z_parts) / len(z_parts)
        row = row.dropna(subset=["composite", "fwd_ret_1w"])
        if len(row) < TOP_N:
            continue

        top = row.nlargest(TOP_N, "composite")
        top_set = set(top["ticker"])
        if holdings is None:
            turnover = 1.0
        else:
            turnover = len(top_set - holdings) / TOP_N

        gross = top["fwd_ret_1w"].mean()
        net = gross - traded_fraction(top_set, holdings) * cost
        equity *= 1.0 + net
        curve.append({"date": rebalance_dates[i + 1], "equity": equity, "net_return": net,
                      "turnover": turnover})
        holdings = top_set
        selection_log.append({"date": dt, "selected": selected})

    if not curve:
        raise RuntimeError("rolling backtest produced no observations")

    curve_df = pd.DataFrame(curve)
    start = selection_log[0]["date"]
    end = curve_df["date"].iloc[-1]
    bench_ret = _window_return(benchmark_prices["adj_close"], start, end)
    days = max((pd.Timestamp(end) - pd.Timestamp(start)).days, 1)
    ann_return = equity ** (365.0 / days) - 1.0
    ann_bench = (1.0 + bench_ret) ** (365.0 / days) - 1.0 if not np.isnan(bench_ret) else np.nan
    weekly = curve_df["net_return"]
    ann_vol = weekly.std(ddof=1) * np.sqrt(52)
    sharpe = ann_return / ann_vol if ann_vol else np.nan
    running_max = curve_df["equity"].cummax().clip(lower=1.0)
    max_dd = (curve_df["equity"] / running_max - 1.0).min()

    n = len(selection_log)
    selection_frequency = {
        c: float(sum(1 for s in selection_log if c in s["selected"]) / n) for c in factor_cols
    }

    return {
        "start": str(start),
        "end": str(end),
        "portfolio_annualized_return": ann_return,
        "benchmark_annualized_return": ann_bench,
        "excess_return": ann_return - ann_bench if not np.isnan(ann_bench) else np.nan,
        "sharpe": sharpe,
        "max_drawdown": max_dd,
        "beats_benchmark": bool(ann_return > ann_bench) if not np.isnan(ann_bench) else None,
        "n_rebalances": len(curve_df),
        "selection_frequency": selection_frequency,
        "curve": [{"date": start, "equity": 1.0}]
                 + curve_df[["date", "equity"]].to_dict(orient="records"),
        "benchmark_curve": [
            {"date": str(d), "equity": float(v)}
            for d, v in benchmark_prices["adj_close"][
                (benchmark_prices.index >= start) & (benchmark_prices.index <= end)
            ].div(benchmark_prices["adj_close"][
                (benchmark_prices.index >= start) & (benchmark_prices.index <= end)
            ].iloc[0]).items()
        ],
    }
