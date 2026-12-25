# quant-factor-weekly

Weekly factor research on 63 large US stocks. The program downloads five years of daily prices, scores every stock on five price factors, backtests an equal-weight portfolio of the top 15 against VOO (an S&P 500 fund), and writes one HTML report.

[See a full report](https://hyfff1.github.io/report/index.html) (in Chinese) · [中文说明](#中文说明)

## Results of one run

From the run of 29 November 2026, after costs:

![Growth of $1 in the factor portfolio and in VOO, November 2022 to November 2026](docs/backtest-2026-11-29.svg)

| Period | Portfolio, per year | VOO, per year | Max drawdown | Sharpe ratio |
| --- | --- | --- | --- | --- |
| Full sample, 29 Nov 2022 to 10 Nov 2026 | 18.62% | 19.25% | -17.65% | 1.17 |
| Held-out part, from 21 Apr 2025 | 33.39% | 27.53% | -8.66% | 2.03 |

The portfolio fell slightly short of VOO over the full sample and beat it in the held-out part. That part is only 19 months long, which is too short to prove an edge.

**Factor statistics (IC, t-statistics, rolling selection):** being recalculated after a fix, and added here once they are ready.

## How it works

1. **Prices:** adjusted daily closes from Yahoo Finance.
2. **Factors:** 12-1 and 3-1 month momentum, 60-day volatility (lower is better), distance from the 52-week high, and distance from the 50-day average.
3. **Portfolio:** each factor is standardised across stocks on the day, the five are averaged with equal weight, and the top 15 are held for five trading days.
4. **Checks:** a held-out period, factor correlation, trading costs from 0 to 20 bps, and data quality.

**What "held-out" means here:** the last 40% of dates, reported on their own. The factor list, directions and weights are fixed in `config.py`, and nothing is fitted on the first 60%. That list dates from August 2026, when most of the held-out period had already happened, so this tests stability and is not a true forecast.

## Install and run

Python 3.10 or later, with internet access to Yahoo Finance.

```bash
git clone https://github.com/hyfff1/quant-factor-weekly.git
cd quant-factor-weekly
python -m pip install -r requirements.txt
python run_weekly.py
```

The HTML report and a JSON summary go to `reports/`. To have the report emailed, set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS` and `TO_EMAIL` as environment variables first.

## Files

| File | What it does |
| --- | --- |
| `config.py` | Stock list, factors, costs and holding period |
| `data.py`, `fundamentals.py` | Price download; current valuation figures, shown in the report only |
| `factors.py` | Factor values and IC |
| `backtest.py`, `rolling_select.py` | Fixed-factor backtest; a version that picks factors from past IC |
| `validation.py` | Held-out period and the other checks |
| `report.py`, `send_email.py` | HTML report and optional email |
| `run_weekly.py` | Runs everything once |

## Limits

- **Survivorship bias:** the 63 stocks are today's large companies, picked by hand. That flatters past returns.
- **Timing:** scores and trades use the same closing price, which is not possible in practice.
- **Costs:** 10 bps for each stock replaced, covering the sale and the purchase together.
- **Data:** Yahoo's free prices can have gaps or be revised later.
- **Scope:** price factors only. No value or quality factors in the backtest.

For research only. It places no orders and is not investment advice.

---

## 中文说明

每周跑一次的美股因子研究程序。它下载 63 只美国大盘股五年的日线价格，按五个价格因子给每只股票打分，等权持有得分最高的 15 只，和 VOO（标普 500 基金）比较，最后生成一份 HTML 报告。[看一份完整报告](https://hyfff1.github.io/report/index.html)

### 一次运行的结果

数字来自 2026 年 11 月 29 日的运行，已扣交易成本，走势见上面的图。

| 区间 | 组合年化 | VOO 年化 | 最大回撤 | 夏普比率 |
| --- | --- | --- | --- | --- |
| 全样本，2022-11-29 至 2026-11-10 | 18.62% | 19.25% | -17.65% | 1.17 |
| 留出的后段，从 2025-04-21 起 | 33.39% | 27.53% | -8.66% | 2.03 |

全样本略微跑输 VOO，后段跑赢。后段只有 19 个月，还不足以证明策略有优势。

**因子统计（IC、t 值、滚动选因子）：** 程序修正后正在重算，算好再补上。

### 做法

1. **价格：** Yahoo Finance 的复权日收盘价。
2. **因子：** 12-1 月动量、3-1 月动量、60 日波动率（越低越好）、离 52 周高点的距离、离 50 日均线的距离。
3. **组合：** 当天把每个因子在股票之间标准化，五个等权平均，持有前 15 只，五个交易日后再换。
4. **检查：** 留出后段、因子相关性、0 到 20 个基点的交易成本、数据质量。

**“留出的后段”是什么：** 最后 40% 的日期单独计算。因子、方向和权重都写死在 `config.py`，没有用前 60% 的数据拟合任何东西。这份因子清单写于 2026 年 8 月，当时后段大部分已经发生，所以它检验的是稳定性，不是真正的预测。

### 安装和运行

需要 Python 3.10 或以上，并能访问 Yahoo Finance。命令见上面的 Install and run。报告和 JSON 摘要写到 `reports/`。想自动发邮件，先设好 `SMTP_HOST`、`SMTP_PORT`、`SMTP_USER`、`SMTP_PASS`、`TO_EMAIL` 这几个环境变量。

### 局限

- **幸存者偏差：** 63 只股票是现在的大公司，手工挑选，会把过去的收益抬高。
- **时点：** 打分和成交用同一个收盘价，实际做不到。
- **成本：** 每换一只股票扣 10 个基点，买卖合计。
- **数据：** Yahoo 的免费价格可能有缺失，也可能事后修改。
- **范围：** 回测只用价格因子，没有价值和质量因子。

仅供研究，不会自动下单，也不构成投资建议。
