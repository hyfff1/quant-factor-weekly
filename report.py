# -*- coding: utf-8 -*-
"""Render the weekly factor research result as a self-contained HTML report."""

import html
from datetime import datetime

import pandas as pd

from config import BENCHMARK, COST_PER_SIDE, FACTORS, REBALANCE_TRADING_DAYS, TOP_N


def _fmt_pct(x, digits=2):
    if x is None or pd.isna(x):
        return "—"
    return f"{x * 100:.{digits}f}%"


def _fmt_num(x, digits=3):
    if x is None or pd.isna(x):
        return "—"
    return f"{x:.{digits}f}"


def _line_chart(series_list, width=920, height=360):
    """Render one or more line series as inline SVG."""
    all_x = []
    all_y = []
    for series in series_list:
        for x, y in series["points"]:
            all_x.append(x)
            all_y.append(y)
    if not all_x:
        return "<p class='muted'>暂无图表数据</p>"

    min_x, max_x = min(all_x), max(all_x)
    min_y, max_y = min(all_y), max(all_y)
    if max_x == min_x:
        max_x = min_x + 1
    if max_y == min_y:
        max_y = min_y + 0.01

    pad_left = 48
    pad_right = 16
    pad_top = 18
    pad_bottom = 34
    plot_w = width - pad_left - pad_right
    plot_h = height - pad_top - pad_bottom

    def sx(x):
        return pad_left + (x - min_x) / (max_x - min_x) * plot_w

    def sy(y):
        return pad_top + (max_y - y) / (max_y - min_y) * plot_h

    parts = [f'<svg viewBox="0 0 {width} {height}" width="100%" role="img">']
    parts.append(f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>')
    for i in range(5):
        frac = i / 4
        y = pad_top + frac * plot_h
        parts.append(
            f'<line x1="{pad_left}" y1="{y:.1f}" x2="{width - pad_right}" y2="{y:.1f}" '
            'stroke="#e6e8eb" stroke-width="1"/>'
        )
    parts.append(
        f'<line x1="{pad_left}" y1="{pad_top}" x2="{pad_left}" y2="{height - pad_bottom}" '
        'stroke="#c9cdd4" stroke-width="1"/>'
    )
    parts.append(
        f'<line x1="{pad_left}" y1="{height - pad_bottom}" x2="{width - pad_right}" '
        f'y2="{height - pad_bottom}" stroke="#c9cdd4" stroke-width="1"/>'
    )

    for idx, series in enumerate(series_list):
        points = series["points"]
        coords = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in points)
        color = series.get("color", "#2563eb")
        parts.append(
            f'<polyline fill="none" stroke="{color}" stroke-width="2.2" '
            f'stroke-linejoin="round" stroke-linecap="round" points="{coords}"/>'
        )

    parts.append("</svg>")
    return "".join(parts)


def _to_points(curve):
    if not curve:
        return []
    start = pd.Timestamp(curve[0]["date"])
    out = []
    for item in curve:
        d = pd.Timestamp(item["date"])
        x = (d - start).days
        out.append((float(x), float(item["equity"])))
    return out


def _correlation_table(corr_df: pd.DataFrame) -> str:
    cols = list(corr_df.columns)
    head = "<tr><th></th>" + "".join(f"<th>{html.escape(c)}</th>" for c in cols) + "</tr>"
    body = []
    for r in corr_df.index:
        cells = []
        for c in cols:
            v = corr_df.loc[r, c]
            if pd.isna(v):
                txt = "—"
            else:
                txt = f"{v:.2f}"
            cells.append(f"<td>{txt}</td>")
        body.append(f"<tr><th>{html.escape(str(r))}</th>{''.join(cells)}</tr>")
    return "<table>" + head + "".join(body) + "</table>"


def _validation_sections(validation: dict | None, fundamentals: list | None) -> str:
    if not validation:
        return ""
    parts = []

    wf = validation.get("walk_forward")
    if wf:
        parts.append(
            '<div class="card"><h2>样本外验证（按 60/40 切一次）</h2>'
            '<p class="muted">把数据按时间切成前后两段，规则事先固定，这里只看后一段的结果。'
            '程序没有从前一段学任何参数，所以这是分段检查，不是滚动训练。</p>'
            '<p class="muted">训练段：' + html.escape(wf["train_start"]) + " 至 " +
            html.escape(wf["train_end"]) + "；测试段：" + html.escape(wf["test_start"]) +
            " 至 " + html.escape(wf["test_end"]) + "</p>"
            '<div class="grid">'
            '<div class="metric"><div class="label">样本外年化收益</div><div class="value">' +
            _fmt_pct(wf["oos_annualized_return"], 2) + "</div></div>"
            '<div class="metric"><div class="label">样本外超额收益</div><div class="value">' +
            _fmt_pct(wf["oos_excess_return"], 2) + "</div></div>"
            '<div class="metric"><div class="label">样本外夏普</div><div class="value">' +
            _fmt_num(wf["oos_sharpe"], 2) + "</div></div>"
            '<div class="metric"><div class="label">样本外最大回撤</div><div class="value">' +
            _fmt_pct(wf["oos_max_drawdown"], 2) + "</div></div>"
            "</div>"
            '<p class="muted">样本外是否跑赢基准：' +
            ("是" if wf.get("oos_beats_benchmark") is True else
             ("否" if wf.get("oos_beats_benchmark") is False else "不可用")) +
            "。</p></div>"
        )

    rolling = validation.get("rolling_ic")
    if rolling:
        rows = []
        for r in rolling:
            label = next((f["label"] for f in FACTORS if f["name"] == r["factor"]), r["factor"])
            rows.append(
                "<tr>"
                f"<td>{html.escape(label)}</td>"
                f"<td>{_fmt_num(r['rolling_ic_last'], 4)}</td>"
                f"<td>{_fmt_num(r['rolling_ic_min'], 4)}</td>"
                f"<td>{_fmt_num(r['rolling_ic_max'], 4)}</td>"
                f"<td>{_fmt_pct(r['rolling_ic_positive_share'], 1)}</td>"
                f"<td>{r['sign_changes']}</td>"
                "</tr>"
            )
        parts.append(
            '<div class="card"><h2>因子稳定性（滚动 52 周 IC）</h2>'
            '<p class="muted">每周一个 IC，52 个一组取平均。IC 越稳定、符号越少翻越好。如果某因子只在特定时期有效，'
            '它更可能是在拟合样本。</p>'
            '<table><thead><tr><th>因子</th><th>最新滚动 IC</th><th>最小</th><th>最大</th>'
            '<th>为正占比</th><th>符号变化次数</th></tr></thead><tbody>' +
            "".join(rows) + "</tbody></table></div>"
        )

    corr = validation.get("correlation")
    if corr is not None and not corr.empty:
        parts.append(
            '<div class="card"><h2>因子相关性</h2>'
            '<p class="muted">因子已按设定方向调整（vol_60 这里代表低波动）。'
            '高相关的因子是重复暴露，应该只保留一个有逻辑代表性的。</p>' +
            _correlation_table(corr) + "</div>"
        )

    costs = validation.get("cost_sensitivity")
    if costs:
        rows = []
        for c in costs:
            rows.append(
                "<tr>"
                f"<td>{_fmt_pct(c['cost_per_side'], 2)}</td>"
                f"<td>{_fmt_pct(c['annualized_return'], 2)}</td>"
                f"<td>{_fmt_pct(c['excess_return'], 2)}</td>"
                f"<td>{_fmt_num(c['sharpe'], 2)}</td>"
                "</tr>"
            )
        parts.append(
            '<div class="card"><h2>成本敏感性</h2>'
            '<p class="muted">如果换成更高的交易成本后超额收益迅速消失，说明策略依赖低成本的假设。</p>'
            '<table><thead><tr><th>单边成本</th><th>年化收益</th><th>超额收益</th><th>夏普</th></tr>'
            '</thead><tbody>' + "".join(rows) + "</tbody></table></div>"
        )

    dq = validation.get("data_quality")
    if dq:
        short = ", ".join(dq.get("short_history_symbols", [])) or "无"
        parts.append(
            '<div class="card"><h2>数据质量</h2>'
            '<p class="muted">下载 ' + str(dq.get("symbols_downloaded", 0)) +
            " 只，进入因子计算 " + str(dq.get("symbols_in_factor_frame", 0)) +
            " 只；数据区间 " + html.escape(str(dq.get("date_min", ""))) + " 至 " +
            html.escape(str(dq.get("date_max", ""))) + "。</p>"
            '<p class="muted">历史过短的标的：' + html.escape(short) + "。</p></div>"
        )

    sig = validation.get("significance")
    if sig:
        survived = [f["name"] for f in FACTORS if sig.get(f["name"])]
        label = "、".join(survived) if survived else "无"
        parts.append(
            '<div class="card"><h2>多重检验提示</h2>'
            '<p class="muted">对因子 t 值做 Bonferroni 校正后，按设定方向仍显著的因子：' +
            html.escape(label) + "。挖的因子越多，越容易靠运气显著，所以要校正。</p></div>"
        )

    if fundamentals:
        rows = []
        for item in fundamentals:
            rows.append(
                "<tr>"
                f"<td>{html.escape(item['ticker'])}</td>"
                f"<td>{_fmt_num(item.get('trailing_pe'), 2)}</td>"
                f"<td>{_fmt_num(item.get('price_to_book'), 2)}</td>"
                f"<td>{_fmt_num(item.get('return_on_equity'), 4)}</td>"
                f"<td>{_fmt_pct(item.get('profit_margin'), 2)}</td>"
                f"<td>{_fmt_num(item.get('debt_to_equity'), 2)}</td>"
                "</tr>"
            )
        parts.append(
            '<div class="card"><h2>上述持仓的基本面快照</h2>'
            '<p class="muted">价值与质量指标只用于当前观察，未参与历史回测，'
            '因为免费数据没有时间点，拿今天的 ROE 去排过去会前视偏差。</p>'
            '<table><thead><tr><th>代码</th><th>PE</th><th>PB</th><th>ROE</th>'
            '<th>净利率</th><th>负债/权益</th></tr></thead><tbody>' +
            "".join(rows) + "</tbody></table></div>"
        )

    return "".join(parts)


def _rolling_section(results: dict, rolling: dict | None) -> str:
    if not rolling:
        return ""
    freq = rolling.get("selection_frequency", {})
    rows = []
    for f in FACTORS:
        name = f["name"]
        rows.append(
            "<tr>"
            f"<td>{html.escape(f['label'])}</td>"
            f"<td>{_fmt_pct(freq.get(name, 0), 1)}</td>"
            "</tr>"
        )
    beats = rolling.get("beats_benchmark")
    verdict = "是" if beats is True else ("否" if beats is False else "不可用")
    return (
        '<div class="card"><h2>滚动选因子 vs 固定因子</h2>'
        '<p class="muted">滚动版每周只用过去一年（252 个交易日）平均 IC 为正的因子，并滞后一个再平衡周期决策，'
        '避免用到未来信息。下面是两个版本的对比。</p>'
        '<div class="grid">'
        '<div class="metric"><div class="label">滚动版年化收益</div><div class="value">' +
        _fmt_pct(rolling["portfolio_annualized_return"], 2) + "</div></div>"
        '<div class="metric"><div class="label">滚动版超额收益</div><div class="value">' +
        _fmt_pct(rolling["excess_return"], 2) + "</div></div>"
        '<div class="metric"><div class="label">滚动版夏普</div><div class="value">' +
        _fmt_num(rolling["sharpe"], 2) + "</div></div>"
        '<div class="metric"><div class="label">固定版超额收益</div><div class="value">' +
        _fmt_pct(results["excess_return"], 2) + "</div></div>"
        "</div>"
        '<p class="muted">滚动版是否跑赢基准：' + verdict + "。</p>"
        '<table><thead><tr><th>因子</th><th>被选中比例</th></tr></thead><tbody>' +
        "".join(rows) + "</tbody></table></div>"
    )


def render_html(results: dict, ic_df: pd.DataFrame, meta: dict,
                validation: dict | None = None,
                fundamentals: list | None = None,
                rolling: dict | None = None) -> str:
    """Build the full report HTML."""
    generated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    p_curve = [{"label": "Factor Portfolio", "color": "#2563eb", "points": _to_points(results["curve"])}]
    b_curve = [{"label": BENCHMARK, "color": "#64748b", "points": _to_points(results["benchmark_curve"])}]
    chart = _line_chart(p_curve + b_curve)

    factor_rows = []
    for _, row in ic_df.iterrows():
        label = next((f["label"] for f in FACTORS if f["name"] == row["factor"]), row["factor"])
        factor_rows.append(
            "<tr>"
            f"<td>{html.escape(label)}</td>"
            f"<td>{_fmt_num(row['mean_ic'], 4)}</td>"
            f"<td>{_fmt_num(row['std_ic'], 4)}</td>"
            f"<td>{_fmt_num(row['ir_annualized'], 2)}</td>"
            f"<td>{_fmt_num(row['t_stat'], 2)}</td>"
            f"<td>{_fmt_pct(row['ic_hit_rate'], 1)}</td>"
            f"<td>{int(row['n_weeks'])}</td>"
            "</tr>"
        )

    holdings_rows = []
    for item in results.get("latest_holdings", []):
        holdings_rows.append(
            f"<tr><td>{html.escape(item['ticker'])}</td>"
            f"<td>{_fmt_num(item['composite'], 3)}</td></tr>"
        )

    beats = results.get("beats_benchmark")
    if beats is True:
        verdict = f"样本内跑赢 {BENCHMARK}（仍需样本外验证，不等于未来收益）"
    elif beats is False:
        verdict = f"样本内未跑赢 {BENCHMARK}"
    else:
        verdict = "基准收益暂不可用，未作对比"

    factor_defs = "".join(
        f"<li>{html.escape(f['label'])}（方向 {'+1' if f['direction'] > 0 else '-1'}）</li>"
        for f in FACTORS
    )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>美股因子周报</title>
<style>
  :root {{ color-scheme: light; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: #f6f7f9; color: #1a1f27; font-family: "Segoe UI", "Microsoft YaHei", system-ui, sans-serif; }}
  .page {{ max-width: 1000px; margin: 0 auto; padding: 28px 20px 48px; }}
  h1 {{ font-size: 24px; margin: 0 0 4px; letter-spacing: 0; }}
  .sub {{ color: #667085; font-size: 13px; margin-bottom: 20px; }}
  .card {{ background: #fff; border: 1px solid #e6e8eb; border-radius: 8px; padding: 18px 20px; margin-bottom: 18px; }}
  .card h2 {{ font-size: 16px; margin: 0 0 12px; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
  th, td {{ text-align: left; padding: 8px 9px; border-bottom: 1px solid #eef0f3; }}
  th {{ color: #667085; font-weight: 600; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; }}
  .metric {{ background: #f8fafc; border-radius: 8px; padding: 12px; }}
  .metric .label {{ color: #667085; font-size: 12px; }}
  .metric .value {{ font-size: 20px; font-weight: 650; margin-top: 4px; }}
  .verdict {{ padding: 10px 12px; border-radius: 8px; font-weight: 600; background: #eef2ff; color: #3730a3; }}
  ul {{ margin: 8px 0 0; padding-left: 20px; }}
  li {{ margin: 3px 0; }}
  .muted {{ color: #98a2b3; }}
  .legend {{ display: flex; gap: 18px; font-size: 12px; color: #475467; margin-bottom: 8px; }}
  .legend span::before {{ content: ""; display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 6px; background: var(--c); }}
</style>
</head>
<body>
<div class="page">
  <h1>美股因子周报</h1>
  <div class="sub">生成时间：{generated} · 股票池 {meta['universe_size']} 只 · 每周再平衡 · 单边成本 {_fmt_pct(COST_PER_SIDE, 2)} · 持有前 {TOP_N} 只 · 买入卖出都计成本</div>

  <div class="card">
    <h2>回测结果 vs {html.escape(BENCHMARK)}</h2>
    <div class="grid">
      <div class="metric"><div class="label">组合年化收益</div><div class="value">{_fmt_pct(results['portfolio_annualized_return'], 2)}</div></div>
      <div class="metric"><div class="label">{html.escape(BENCHMARK)} 年化收益</div><div class="value">{_fmt_pct(results['benchmark_annualized_return'], 2)}</div></div>
      <div class="metric"><div class="label">超额收益</div><div class="value">{_fmt_pct(results['excess_return'], 2)}</div></div>
      <div class="metric"><div class="label">年化波动</div><div class="value">{_fmt_pct(results['annualized_volatility'], 2)}</div></div>
      <div class="metric"><div class="label">夏普比率（未扣无风险利率）</div><div class="value">{_fmt_num(results['sharpe'], 2)}</div></div>
      <div class="metric"><div class="label">最大回撤</div><div class="value">{_fmt_pct(results['max_drawdown'], 2)}</div></div>
    </div>
    <p class="verdict">{verdict}</p>
    <p class="muted">回测区间 {html.escape(results['start'])} 至 {html.escape(results['end'])}，共 {results['n_rebalances']} 次再平衡。</p>
  </div>

  <div class="card">
    <h2>累计净值</h2>
    <div class="legend">
      <span style="--c:#2563eb">因子组合</span>
      <span style="--c:#64748b">{html.escape(BENCHMARK)}</span>
    </div>
    {chart}
  </div>

  {_rolling_section(results, rolling)}

  <div class="card">
    <h2>因子 IC / IR</h2>
    <p class="muted">IC 为因子与未来一周收益的横截面秩相关，已按因子的设定方向调整：为正代表因子按设定方向有效，为负代表反过来才对。每周只取一个 IC，周与周不重叠，IR 已年化。这里展示的是全样本统计，仅作参考。</p>
    <table>
      <thead><tr><th>因子</th><th>平均 IC</th><th>IC 标准差</th><th>年化 IR</th><th>t 值</th><th>IC 胜率</th><th>周数</th></tr></thead>
      <tbody>{''.join(factor_rows)}</tbody>
    </table>
  </div>

  <div class="card">
    <h2>最近一次计入回测的持仓（{html.escape(results['latest_holdings_date'])}）</h2>
    <p class="muted">要等未来一周的收益走完才能计入回测，所以会比今天早一到两周。</p>
    <table>
      <thead><tr><th>代码</th><th>综合得分</th></tr></thead>
      <tbody>{''.join(holdings_rows)}</tbody>
    </table>
  </div>

  {_validation_sections(validation, fundamentals)}

  <div class="card">
    <h2>因子定义</h2>
    <ul>{factor_defs}</ul>
    <p class="muted">本报告仅为研究用途，不构成任何投资建议。样本内结果不代表未来表现。</p>
  </div>
</div>
</body>
</html>"""
