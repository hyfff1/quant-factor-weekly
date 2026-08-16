# -*- coding: utf-8 -*-
"""Download adjusted daily prices from Yahoo Finance's public chart API.

No third-party Python package is required; we use the standard library so the
pipeline can run inside the bundled Codex runtime without pip installs.
"""

import concurrent.futures
import json
import time
import urllib.request
from datetime import datetime, timezone

import pandas as pd


USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
)


def _fetch_one(symbol: str, lookback_years: int = 5) -> pd.DataFrame:
    """Fetch one symbol and return a tidy daily OHLCV frame."""
    range_str = f"{lookback_years}y"
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        f"?range={range_str}&interval=1d&events=div%2Csplit"
    )
    last_error = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            result = payload["chart"]["result"][0]
            timestamps = result["timestamp"]
            quote = result["indicators"]["quote"][0]
            adjclose = result["indicators"].get("adjclose", [{}])[0].get("adjclose", [])
            df = pd.DataFrame(
                {
                    "date": [datetime.fromtimestamp(ts, tz=timezone.utc).date() for ts in timestamps],
                    "open": quote.get("open"),
                    "high": quote.get("high"),
                    "low": quote.get("low"),
                    "close": quote.get("close"),
                    "adj_close": adjclose,
                    "volume": quote.get("volume"),
                }
            )
            df["ticker"] = symbol
            df = df.dropna(subset=["adj_close"]).sort_values("date")
            df["adj_close"] = pd.to_numeric(df["adj_close"], errors="coerce")
            df = df.dropna(subset=["adj_close"])
            if df.empty:
                raise ValueError("empty series")
            return df[["ticker", "date", "open", "high", "low", "close", "adj_close", "volume"]]
        except Exception as exc:  # noqa: BLE001 - we retry transient network failures
            last_error = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"failed to fetch {symbol}: {last_error}")


def download_prices(symbols: list[str], lookback_years: int = 5) -> dict[str, pd.DataFrame]:
    """Download several symbols concurrently and return {symbol: DataFrame}."""
    out = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(_fetch_one, s, lookback_years): s for s in symbols}
        for future in concurrent.futures.as_completed(futures):
            symbol = futures[future]
            try:
                out[symbol] = future.result()
            except Exception as exc:  # noqa: BLE001
                print(f"[data] skipped {symbol}: {exc}")
    return out
