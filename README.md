# quant-factor-weekly

Weekly factor research on 63 large US stocks. The program downloads five years of daily prices, scores every stock on five price factors, backtests an equal-weight portfolio of the top 15 against VOO (an S&P 500 fund), and writes one HTML report.

[中文说明](#中文说明)

## Results

**None of the five factors holds up, and the portfolio did not beat VOO.** These are the corrected results, run on 25 December 2026. The period is 27 December 2022 to 15 December 2026, 199 weekly rebalances, with 10 bps charged on each buy and each sell.

![Growth of $1: the factor portfolio ends at $1.68 and VOO at $1.90. The shaded area is the last 40% of dates.](docs/backtest-2026-12-25.svg)

| Annualised return after costs | Factor portfolio | VOO |
| --- | ---: | ---: |
| Full period | 14.0% | 17.5% |
| First 60% (to 15 May 2025) | about 11% | about 22% |
| Last 40% (from 16 May 2025) | 21.8% | 12.8% |

Over the full period the portfolio's Sharpe ratio is 0.84 (risk-free rate not deducted) and its worst fall is 18.1%. The two figures marked "about" are read off the report's chart.

- **Factors:** with five tested at once, |t| has to pass 2.58. The largest is low volatility at -1.84, and it points the wrong way.
- **The last 40% is not proof of skill.** The first 60% went the other way, and the weekly gap to VOO is not statistically significant in either part.
- **Picking factors from past IC** did no better: 13.8% a year.

### What was wrong in the first version

The first version had three mistakes. All three are fixed, each has a test in `tests/`, and the backtest was rerun on real prices.

1. **Direction:** the statistics ignored each factor's intended direction, so low volatility looked significant when it was working backwards.
2. **Overlapping weeks:** t-statistics used a one-week return measured every day, which counted the same week about five times. Now there is one value per week, with no overlap.
3. **Trading cost:** replacing a stock was charged once. It now pays for the sale and the purchase.

## How it works

1. **Prices:** adjusted daily closes from Yahoo Finance.
2. **Factors:** 12-1 and 3-1 month momentum, 60-day volatility (lower is better), distance from the 52-week high, and distance from the 50-day average.
3. **Portfolio:** each factor is standardised across stocks on the day, the five are averaged with equal weight, and the top 15 are held for five trading days.
4. **Checks:** a held-out period, factor correlation, trading costs from 0 to 20 bps, and data quality.

**What "held-out" means here:** one out-of-sample split by date, with the last 40% of dates reported separately. The factor list, directions and weights are fixed in `config.py`, and nothing is fitted on the first 60%. That list dates from August 2026, when most of the held-out period had already happened, so this tests stability and is not a true forecast.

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
| `tests/` | Checks on the statistics: `python -m unittest discover tests` |

## Limits

- **Survivorship bias:** the 63 stocks are today's large companies, picked by hand. That flatters past returns.
- **Timing:** scores and trades use the same closing price, which is not possible in practice.
- **Costs:** 10 bps on each side, so replacing one stock costs 20 bps of its weight. The small weekly trades back to equal weight are not charged.
- **Data:** Yahoo's free prices can have gaps or be revised later.
- **Scope:** price factors only. No value or quality factors in the backtest.

For research only. It places no orders and is not investment advice.

---

## 中文说明

每周跑一次的美股因子研究程序。它下载 63 只美国大盘股五年的日线价格，按五个价格因子给每只股票打分，等权持有得分最高的 15 只，和 VOO（标普 500 基金）比较，最后生成一份 HTML 报告。

### 结果

**五个因子没有一个站得住，组合也没有跑赢 VOO。** 这是改正之后的结果，2026 年 12 月 25 日重跑，时间从 2022 年 12 月 27 日到 2026 年 12 月 15 日，共 199 次每周换股，买卖各收 10 个基点。

| 扣成本后的年化收益 | 因子组合 | VOO |
| --- | ---: | ---: |
| 全程 | 14.0% | 17.5% |
| 前 60%（到 2025 年 5 月 15 日） | 约 11% | 约 22% |
| 后 40%（从 2025 年 5 月 16 日起） | 21.8% | 12.8% |

全程夏普 0.84（未扣无风险利率），最大回撤 18.1%。写“约”的两个数是从报告的图上读出来的。

- **因子：** 同时检验五个因子，|t| 要超过 2.58 才算显著。最大的是低波动，−1.84，而且方向是反的。
- **后 40% 领先不能当成绩：** 前 60% 正好相反，两段里和 VOO 的每周差距都不显著。
- **按过去的 IC 滚动选因子** 也没有更好，年化 13.8%。

第一版有三个错误，都已改正，各有测试（在 `tests/`），并用真实价格重跑过：

1. **方向：** 统计时没有按每个因子的设定方向调整，低波动其实是反着起作用，却显示为显著有效。
2. **重叠的周：** t 值用的是每天都算一次的未来一周收益，同一周被重复数了大约五次。现在每周只取一个，互不重叠。
3. **交易成本：** 换一只股票只收了一次费用，现在卖出和买入各收一次。

### 做法

1. **价格：** Yahoo Finance 的复权日收盘价。
2. **因子：** 12-1 月动量、3-1 月动量、60 日波动率（越低越好）、离 52 周高点的距离、离 50 日均线的距离。
3. **组合：** 当天把每个因子在股票之间标准化，五个等权平均，持有前 15 只，五个交易日后再换。
4. **检查：** 留出后段、因子相关性、0 到 20 个基点的交易成本、数据质量。

**“留出的后段”是什么：** 按时间切一次的样本外检查，最后 40% 的日期单独计算。因子、方向和权重都写死在 `config.py`，没有用前 60% 的数据拟合任何东西。这份因子清单写于 2026 年 8 月，当时后段大部分已经发生，所以它检验的是稳定性，不是真正的预测。

### 安装和运行

需要 Python 3.10 或以上，并能访问 Yahoo Finance。命令见上面的 Install and run。报告和 JSON 摘要写到 `reports/`。想自动发邮件，先设好 `SMTP_HOST`、`SMTP_PORT`、`SMTP_USER`、`SMTP_PASS`、`TO_EMAIL` 这几个环境变量。

### 局限

- **幸存者偏差：** 63 只股票是现在的大公司，手工挑选，会把过去的收益抬高。
- **时点：** 打分和成交用同一个收盘价，实际做不到。
- **成本：** 买卖各收 10 个基点，换一只股票共 20 个基点。每周调回等权的小额买卖没有收。
- **数据：** Yahoo 的免费价格可能有缺失，也可能事后修改。
- **范围：** 回测只用价格因子，没有价值和质量因子。

仅供研究，不会自动下单，也不构成投资建议。
