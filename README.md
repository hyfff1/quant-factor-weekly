# 美股因子周报流水线

一个基于金融逻辑的周度量化研究流水线：下载美股价格数据，计算一组经典因子，统计横截面 IC / IR，构建每周再平衡的多头组合，回测并与 VOO 对比，最后生成一份自包含 HTML 报告。

![Python](https://img.shields.io/badge/Python-3.9%2B-blue)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey)
![Use](https://img.shields.io/badge/Use-Research%20Only-orange)

## Overview (English)

A weekly automated US-equity factor research pipeline. It downloads adjusted daily prices from Yahoo Finance, computes a set of financially motivated factors, measures cross-sectional IC / IR, builds a weekly-rebalanced long-only portfolio, backtests it against VOO, and produces a self-contained HTML report.

Key features:

- Factor selection driven by economic logic rather than data mining.
- Robustness checks: walk-forward out-of-sample validation, rolling IC stability, factor correlation, cost sensitivity, data quality, and multiple-testing correction.
- Rolling factor selection that uses only trailing positive-IC factors, lagged to avoid lookahead.
- Optional SMTP email delivery.
- Research use only; not investment advice.

## 目录结构

```text
quant-factor-weekly/
  config.py        股票池、因子、成本、报告目录等配置
  data.py          用标准库下载 Yahoo Finance 复权日线
  factors.py       因子计算与 IC / IR 统计
  backtest.py      周度再平衡回测与基准对比
  validation.py    样本外、稳定性、相关性、成本敏感性与数据质量检查
  fundamentals.py  当前基本面快照（仅展示，不用于历史回测）
  report.py        生成 HTML 报告
  send_email.py    可选 SMTP 邮件投递
  run_weekly.py    一次完整周度运行入口
  reports/         每期 HTML 报告与 JSON 摘要
```

## 当前因子

第一版只使用价格数据，每个因子都对应一个可解释的金融逻辑：

- 12-1 月动量：过去 12 个月收益，剔除最近 1 个月。
- 3-1 月动量：较短期的动量。
- 60 日波动率（反向）：低波动股票得分更高。
- 52 周高点接近度：价格越接近一年高点得分越高。
- 50 日均线偏离：趋势因子。

组合把每个因子在截面上标准化后等权相加，选取得分最高的前 15 只股票等权持有，每周再平衡，单边交易成本按 10 bps 估算。

## 因子怎么选

不是看哪个因子回测收益高，而是先看金融逻辑，再单独验证，最后才组合：

1. 经济逻辑优先：只纳入价值、质量、动量、低波动这类有风险或行为解释的因子。
2. 单因子先看 IC / IR：平均 IC 为正、t 值足够、IC 胜率稳定，比收益更可靠。
3. 看稳定性：滚动 52 周 IC 不能只靠某一段行情，符号不能经常翻。
4. 看冗余：相关性过高的因子只保留一个有逻辑代表性的。
5. 最后才看组合回测，并强制做样本外和成本敏感性。

## 安全与准确检查

每次运行会额外输出：

- 样本外 walk-forward：把数据切成训练段和测试段，只在测试段算收益。
- 滚动 52 周 IC：检查因子是不是只在一段时间有效。
- 因子相关性：提示重复暴露。
- 成本敏感性：在 0、5、10、20 bps 下分别回测。
- 数据质量：标的数量、历史长度、异常短历史标的。
- 多重检验：对因子 t 值做 Bonferroni 校正。

基本面快照（PE、PB、ROE、净利率、负债率）只在“当前持仓”里展示，不参与历史回测，因为免费数据没有时间点，直接回测会前视偏差。

## 滚动选因子

报告会同时给出两套结果：

- 固定因子：五个因子始终等权，方向固定。
- 滚动选因子：每个再平衡日只使用过去 52 周 IC 为正的因子，并滞后一个再平衡周期决策，避免未来信息泄漏。

报告里展示每个因子被选中的频率，用来判断哪些因子持续有效、哪些只是偶尔出现。

## 运行

```powershell
cd quant-factor-weekly
python run_weekly.py
```

基本面快照需要 `yfinance`：

```powershell
python -m pip install yfinance
```

结果写入 `reports/`，HTML 可直接用浏览器打开，JSON 是本次运行的摘要。

## 每周自动运行

已经注册了 Windows 计划任务 `QuantFactorWeekly`，每周一 09:00 运行。机器在那个时间需要处于开机且已登录状态。

```powershell
Get-ScheduledTask -TaskName QuantFactorWeekly
Start-ScheduledTask -TaskName QuantFactorWeekly
```

## 邮件投递

默认只把报告保存到本地。要自动发送到邮箱，先配置以下环境变量，然后重新运行：

```powershell
$env:SMTP_HOST = "smtp.gmail.com"
$env:SMTP_PORT = "465"
$env:SMTP_USER = "your_account@gmail.com"
$env:SMTP_PASS = "your_app_password"
$env:TO_EMAIL = "recipient@example.com"
```

## 重要限制

- 这是研究用途，不是投资建议，也不自动下单。
- 回测结果全部是样本内数字，不能代表未来表现。
- 当前只用价格因子，尚未加入价值、质量、盈利等基本面因子。
- 当前股票池是手工挑选的流动大盘股，未做完整的退市股和幸存者偏差校正。
- 免费行情源可能有缺失或延迟，正式使用前应换成更可靠的数据源。
