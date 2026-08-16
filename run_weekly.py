# -*- coding: utf-8 -*-
"""Run one full weekly factor research cycle."""

import json
from datetime import datetime

from config import BENCHMARK, LOOKBACK_YEARS, REPORT_DIR, UNIVERSE
from data import download_prices
from factors import compute_factor_frame, ic_ir_summary
from backtest import backtest
from report import render_html
from send_email import send_report
from validation import (
    cost_sensitivity,
    data_quality,
    factor_correlation_matrix,
    rolling_ic_summary,
    significance_flags,
    walk_forward,
)
from fundamentals import fetch_snapshot
from rolling_select import backtest_rolling


def main():
    symbols = list(dict.fromkeys([*UNIVERSE, BENCHMARK]))
    print("[run] downloading prices ...")
    prices = download_prices(symbols, lookback_years=LOOKBACK_YEARS)
    if BENCHMARK not in prices:
        raise RuntimeError(f"benchmark {BENCHMARK} could not be downloaded")
    if len(prices) < 30:
        raise RuntimeError(f"only {len(prices)} symbols downloaded, aborting")

    universe_prices = {k: v for k, v in prices.items() if k != BENCHMARK}
    factor_df = compute_factor_frame(universe_prices)
    ic_df = ic_ir_summary(factor_df)
    if ic_df.empty:
        raise RuntimeError("no IC statistics could be computed")

    benchmark_prices = prices[BENCHMARK].set_index("date")[["adj_close"]].sort_index()
    results = backtest(factor_df, benchmark_prices)
    rolling_results = backtest_rolling(factor_df, benchmark_prices)

    validation = {
        "data_quality": data_quality(factor_df, prices),
        "rolling_ic": rolling_ic_summary(factor_df),
        "correlation": factor_correlation_matrix(factor_df),
        "cost_sensitivity": cost_sensitivity(factor_df, benchmark_prices),
        "walk_forward": walk_forward(factor_df, benchmark_prices),
        "significance": significance_flags(ic_df),
    }
    latest_tickers = [h["ticker"] for h in results.get("latest_holdings", [])]
    fundamentals = fetch_snapshot(latest_tickers)

    meta = {
        "universe_size": len(factor_df["ticker"].unique()),
        "benchmark": BENCHMARK,
    }
    html_text = render_html(results, ic_df, meta, validation=validation,
                            fundamentals=fundamentals, rolling=rolling_results)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    report_path = REPORT_DIR / f"factor_weekly_{stamp}.html"
    report_path.write_text(html_text, encoding="utf-8")

    summary = {
        "report": str(report_path),
        "portfolio_annualized_return": results["portfolio_annualized_return"],
        "benchmark_annualized_return": results["benchmark_annualized_return"],
        "excess_return": results["excess_return"],
        "sharpe": results["sharpe"],
        "max_drawdown": results["max_drawdown"],
        "beats_benchmark": results["beats_benchmark"],
        "ic_ir": ic_df.to_dict(orient="records"),
        "walk_forward": validation["walk_forward"],
        "rolling_ic": validation["rolling_ic"],
        "cost_sensitivity": validation["cost_sensitivity"],
        "data_quality": validation["data_quality"],
        "rolling_selection": {
            "portfolio_annualized_return": rolling_results["portfolio_annualized_return"],
            "benchmark_annualized_return": rolling_results["benchmark_annualized_return"],
            "excess_return": rolling_results["excess_return"],
            "sharpe": rolling_results["sharpe"],
            "max_drawdown": rolling_results["max_drawdown"],
            "beats_benchmark": rolling_results["beats_benchmark"],
            "selection_frequency": rolling_results["selection_frequency"],
        },
    }
    summary_path = report_path.with_suffix(".json")
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    sent = send_report("美股因子周报", report_path)
    print("[run] report written:", report_path)
    print("[run] email sent:", sent)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
