# -*- coding: utf-8 -*-
"""Configuration for the weekly US-equity factor research pipeline."""

import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
REPORT_DIR = BASE_DIR / "reports"
REPORT_DIR.mkdir(exist_ok=True)

# A liquid large-cap US universe.  Keeping the universe liquid and familiar is a
# deliberate first-version choice: it keeps data quality high and transaction
# cost estimates realistic while we validate the research loop.
UNIVERSE = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO",
    "JPM", "V", "UNH", "XOM", "MA", "HD", "PG", "COST", "JNJ", "WMT",
    "ABBV", "BAC", "CRM", "CVX", "KO", "MRK", "PEP", "TMO", "AMD", "LIN",
    "ADBE", "MCD", "CSCO", "ACN", "TXN", "NKE", "DIS", "CAT", "AXP",
    "IBM", "AMGN", "PM", "GE", "ISRG", "QCOM", "INTU", "SPGI", "NOW",
    "UBER", "PLD", "ELV", "LOW", "BLK", "GILD", "AMAT", "DE", "SCHW",
    "PANW", "SBUX", "ADI", "LRCX", "MU", "MDLZ", "KMB", "WM",
]

BENCHMARK = "VOO"

# Factor definitions.  Each factor is computed from price data only for this
# first version, but every one maps to an established financial rationale:
# momentum, short-term momentum, low volatility, 52-week high proximity, and
# trend following.
FACTORS = [
    {"name": "mom_12_1", "direction": 1, "label": "12-1 month momentum"},
    {"name": "mom_3_1", "direction": 1, "label": "3-1 month momentum"},
    {"name": "vol_60", "direction": -1, "label": "60-day volatility (inverse)"},
    {"name": "high_52w", "direction": 1, "label": "52-week high proximity"},
    {"name": "trend_50", "direction": 1, "label": "50-day moving-average spread"},
]

TOP_N = 15
REBALANCE_TRADING_DAYS = 5
COST_PER_SIDE = 0.001  # 10 bps one-way, deliberately conservative for large caps.
LOOKBACK_YEARS = 5

# SMTP delivery is optional.  If these variables are not set, the report is
# written to REPORT_DIR and the summary is printed to the console instead.
SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "465"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASS = os.environ.get("SMTP_PASS", "")
TO_EMAIL = os.environ.get("TO_EMAIL", "")
