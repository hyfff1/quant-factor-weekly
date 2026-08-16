# -*- coding: utf-8 -*-
"""Long-only weekly factor portfolio backtest compared with a benchmark."""

import numpy as np
import pandas as pd

from config import BENCHMARK, COST_PER_SIDE, FACTORS, REBALANCE_TRADING_DAYS, TOP_N


def _composite_scores(factor_df: pd.DataFrame) -> pd.DataFrame:
    """Cross-sectionally standardise each factor and combine by equal weight."""
    factor_cols = [f["name"] for f in FACTORS]
    z = factor_df.copy()
    for f in FACTORS:
        col = f["name"]
        zscore = z.groupby("date")[col].transform(lambda x: (x - x.mean()) / (x.std() + 1e-12))
        z[col + "_z"] = zscore * f["direction"]
    z["composite"] = z[[f["name"] + "_z" for f in FACTORS]].mean(axis=1)
    return z


def _window_return(prices: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> float:
    """Compounded return of a price series between two dates."""
    idx = prices.index
    mask = (idx >= start) & (idx <= end)
    if mask.sum() < 2:
        return np.nan
    return prices.loc[mask].iloc[-1] / prices.loc[mask].iloc[0] - 1.0


def backtest(factor_df: pd.DataFrame, benchmark_prices: pd.DataFrame,
             cost_per_side: float | None = None,
             min_date=None, max_date=None) -> dict:
    """Run the weekly rebalanced long-only backtest."""
    scored = _composite_scores(factor_df)
    if min_date is not None:
        scored = scored[scored["date"] >= min_date]
    if max_date is not None:
        scored = scored[scored["date"] <= max_date]
    dates = sorted(scored["date"].unique())
    rebalance_dates = dates[::REBALANCE_TRADING_DAYS]
    cost = COST_PER_SIDE if cost_per_side is None else cost_per_side

    holdings = None
    equity = 1.0
    curve = []
    holdings_snapshot = None

    for i, dt in enumerate(rebalance_dates):
        if i + 1 >= len(rebalance_dates):
            break
        row = scored[scored["date"] == dt].dropna(subset=["composite", "fwd_ret_1w"])
        if len(row) < TOP_N:
            continue
        selected = row.nlargest(TOP_N, "composite")
        selected_set = set(selected["ticker"])

        if holdings is None:
            turnover = 1.0
        else:
            added = selected_set - holdings
            turnover = len(added) / TOP_N

        gross_return = selected["fwd_ret_1w"].mean()
        net_return = gross_return - turnover * cost
        equity *= 1.0 + net_return
        curve.append({"date": dt, "equity": equity, "net_return": net_return,
                      "turnover": turnover})
        holdings = selected_set
        holdings_snapshot = selected[["ticker", "composite"]].sort_values(
            "composite", ascending=False
        )

    if not curve:
        raise RuntimeError("backtest produced no observations")

    curve_df = pd.DataFrame(curve)
    start = curve_df["date"].iloc[0]
    end = curve_df["date"].iloc[-1]

    bench_idx = benchmark_prices.index
    bench_ret = _window_return(benchmark_prices["adj_close"], start, end)
    if bench_ret is None or np.isnan(bench_ret):
        bench_ret = np.nan

    bench_series = benchmark_prices["adj_close"]
    bench_mask = (bench_idx >= start) & (bench_idx <= end)
    bench_norm = bench_series[bench_mask] / bench_series[bench_mask].iloc[0] \
        if bench_mask.any() else pd.Series(dtype=float)
    benchmark_curve = [{"date": str(d), "equity": float(v)}
                       for d, v in bench_norm.items()]

    days = max((pd.Timestamp(end) - pd.Timestamp(start)).days, 1)
    ann_return = equity ** (365.0 / days) - 1.0
    ann_bench = (1.0 + bench_ret) ** (365.0 / days) - 1.0 if not np.isnan(bench_ret) else np.nan

    weekly_returns = curve_df["net_return"]
    ann_vol = weekly_returns.std(ddof=1) * np.sqrt(52)
    sharpe = ann_return / ann_vol if ann_vol else np.nan

    running_max = curve_df["equity"].cummax()
    drawdown = curve_df["equity"] / running_max - 1.0
    max_drawdown = drawdown.min()

    latest_holdings = holdings_snapshot.reset_index(drop=True).to_dict(orient="records") \
        if holdings_snapshot is not None else []

    return {
        "start": str(start),
        "end": str(end),
        "portfolio_final": equity,
        "portfolio_annualized_return": ann_return,
        "benchmark_annualized_return": ann_bench,
        "excess_return": ann_return - ann_bench if not np.isnan(ann_bench) else np.nan,
        "annualized_volatility": ann_vol,
        "sharpe": sharpe,
        "max_drawdown": max_drawdown,
        "benchmark_final": 1.0 + bench_ret,
        "beats_benchmark": bool(ann_return > ann_bench) if not np.isnan(ann_bench) else None,
        "n_rebalances": len(curve_df),
        "latest_holdings": latest_holdings,
        "curve": curve_df[["date", "equity"]].to_dict(orient="records"),
        "benchmark_curve": benchmark_curve,
    }
