# -*- coding: utf-8 -*-
"""Current fundamental snapshot for display only.

These metrics are today's values, not point-in-time history.  They are shown in
the report as context but are deliberately NOT used in the historical backtest,
because using current fundamentals to rank past periods would create lookahead
bias and make the backtest results untrustworthy.
"""

import yfinance as yf


METRIC_KEYS = [
    "trailingPE",
    "priceToBook",
    "returnOnEquity",
    "profitMargins",
    "debtToEquity",
]


def fetch_snapshot(tickers: list[str]) -> list[dict]:
    """Fetch a few value/quality metrics for the given tickers."""
    rows = []
    for ticker in tickers:
        try:
            info = yf.Ticker(ticker).info
        except Exception:  # noqa: BLE001
            continue
        rows.append(
            {
                "ticker": ticker,
                "trailing_pe": info.get("trailingPE"),
                "price_to_book": info.get("priceToBook"),
                "return_on_equity": info.get("returnOnEquity"),
                "profit_margin": info.get("profitMargins"),
                "debt_to_equity": info.get("debtToEquity"),
            }
        )
    return rows
