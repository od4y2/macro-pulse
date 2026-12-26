"""Turn a verified MacroPulse ZIP into one offline, printable HTML file."""

from __future__ import annotations

import argparse
import math
import re
from collections import Counter
from html import escape
from pathlib import Path

from macropulse.analysis import research
from macropulse.analysis.pair_evidence import (
    READING_VERSION,
    public_sources,
    refit,
    sample_views,
    view_evidence,
    visible_fit,
    visible_window,
)
from scripts.verify_research import InvalidArchive, VerifiedRun, verify

_LABELS = {
    "unemployment_rate": "失业率",
    "cpi_inflation": "CPI 涨幅",
    "policy_rate": "政策利率",
    "gdp_real_growth": "实际 GDP 增速",
    "gdp_real_level_usa": "美国实际 GDP",
    "internet_users_pct": "互联网使用率",
    "account_ownership_pct": "账户拥有率",
}
_UNITS = {"percent": "%", "percent_per_year": "% / 年"}
_STYLE = """
*{box-sizing:border-box}body{margin:0;background:#e9eeec;color:#173435;font:16px/1.65 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;overflow-wrap:anywhere}
main{margin:24px auto;max-width:900px;background:white;padding:clamp(16px,5vw,60px);border-top:7px solid #09685c}
header,footer,.stats,.legend{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap}
header{font-weight:700;color:#076556;letter-spacing:.08em}header small{color:#485d5b}
h1,h2{font-family:Georgia,"Songti SC",serif;line-height:1.3;text-wrap:balance;break-after:avoid}
h1{font-size:clamp(1.9rem,4vw,2.7rem);margin:1em 0 .25em}h2{margin:1.5em 0 .45em;font-size:1.3rem}
.stats{border-block:1px solid #b3c5c1;padding:16px 0;margin:24px 0;display:grid;grid-template-columns:repeat(4,1fr)}
b{font:600 clamp(1.5rem,3vw,2rem)/1.3 Georgia,serif;display:block;color:#09564d}
small,figcaption,footer,aside{font-size:.88rem;color:#455f5e}figure{margin:0;break-inside:avoid}
svg{width:100%;max-height:390px;display:block;font:16px system-ui;fill:#435c5a}
.legend{font-size:.9rem}.line{color:#a13c13}aside{padding:12px 16px;background:#eff6f4;border-left:3px solid #09685c;margin-top:18px}
table{width:100%;border-collapse:collapse;font-size:.9rem;font-variant-numeric:tabular-nums}
tr{break-inside:avoid;border-bottom:1px solid #dce5e2}td,th{text-align:right;padding:7px 5px}
td:first-child,th:first-child{text-align:left}th{color:#15554e}
summary{cursor:pointer;color:#075f51;font-weight:600;padding:12px 0}code{font-size:.82rem}
footer{border-top:2px solid #173435;margin-top:28px;padding-top:12px}p{margin:8px 0 12px}
@media(max-width:580px){main{margin:0}.stats{grid-template-columns:1fr 1fr}td,th{font-size:.79rem;padding:6px 2px}.legend{display:block}svg{font-size:18px}}
@page{size:A4;margin:16mm}
@media print{body,main{margin:0;padding:0;background:white;font-size:10pt}main{border:0}svg{max-height:87mm}details,footer{display:none}section,aside,.stats{break-inside:avoid}}
"""


def _text(value: object) -> str:
    if not isinstance(value, str) or len(value) > 160:
        raise InvalidArchive("Invalid report field")
    return escape(value)


def _number(value: float | None, digits=2) -> str:
    # Follow researchNumber: never round a nonzero endpoint to zero.
    if value is None:
        return "—"
    if value and abs(value) < 0.5 * 10**-digits:
        return format(value, ".2g")
    return format(value or 0, f".{digits}f").rstrip("0").rstrip(".")


def _coefficient(value):
    return (
        "—"
        if value is None
        else f"{value:.2g}"
        if 0 < abs(value) < 0.0005
        else f"{value or 0:.3f}"
    )


def _leg(indicator: str, transform: str, unit: str) -> str:
    name = _text(_LABELS.get(indicator, indicator))
    if transform == "yoy":
        return name + "同比变化（%）"
    if transform == "pp_change":
        return name + "变动（百分点）"
    return f"{name}（{_text(_UNITS.get(unit, unit))}）"


def _sources(records: tuple[str, ...]) -> str:
    return "、".join(public_sources(records)) or "未提供可显示的来源编号"


def _range(values: list[float]) -> tuple[float, float]:
    low, high = min(values), max(values)
    pad = (high - low) * 0.07 if high > low else max(abs(low) * 0.05, 1)
    return low - pad, high + pad


def _chart(
    points: tuple[research.PairedPoint, ...],
    fit: research.RegressionFit | None,
    marked=(),
) -> str:
    if not points:
        return "<p>没有可配对的观测，无法绘制散点或拟合线。</p>"
    xs = [p.x_value for p in points]
    ys = [p.y_value for p in points]
    ends = []
    if fit is not None and fit.slope is not None and fit.intercept is not None:
        ends = [(x, fit.slope * x + fit.intercept) for x in (min(xs), max(xs))]
    left, right = _range(xs)
    bottom, top = _range(ys + [y for _, y in ends])
    if not all(math.isfinite(v) and v > 0 for v in (right - left, top - bottom)):
        raise InvalidArchive("Values exceed chart range")

    def px(x):
        return 87 + 440 * ((x - left) / (right - left))

    def py(y):
        return 260 - 238 * ((y - bottom) / (top - bottom))

    svg = [
        '<svg viewBox="0 0 560 305" role="img" aria-label="配对观测散点图，逐点数值可在文末展开">'
    ]
    for i in range(5):
        y = bottom + (top - bottom) * (i / 4)
        svg.append(
            f'<path d="M87 {py(y):.1f}h440" stroke="#d5e3e0"/><text x="79" y="{py(y) + 5:.1f}" text-anchor="end">{y:.3g}</text>'
        )
    lo, hi = min(xs), max(xs)
    for i in range(4):
        x = lo + (hi - lo) * (i / 3)
        if i and lo == hi:
            break
        svg.append(f'<text x="{px(x):.1f}" y="287" text-anchor="middle">{x:.3g}</text>')
    for p in points:
        title = f"{_pair_scope(p)} · X {_text(p.x_period)} = {p.x_value} / Y {_text(p.y_period)} = {p.y_value}"
        svg.append(
            f'<circle cx="{px(p.x_value):.2f}" cy="{py(p.y_value):.2f}" r="4.4" fill="#057469" fill-opacity=".66"><title>{title}</title></circle>'
        )
    if ends:
        coords = " ".join(f"{px(x):.2f},{py(y):.2f}" for x, y in ends)
        svg.append(
            f'<polyline points="{coords}" fill="none" stroke="#b34617" stroke-width="2.6"/>'
        )
    for p in marked:
        svg.append(
            f'<ellipse cx="{px(p.x_value):.2f}" cy="{py(p.y_value):.2f}" rx="8" ry="8" fill="none" stroke="#09564d" stroke-width="2"/>'
        )
    return "".join(svg) + "</svg>"


def _detail(points: tuple[research.PairedPoint, ...], x: str, y: str) -> str:
    """Offer a second visual scale only if the tails compress the bulk."""
    tail = len(points) // 20
    if not tail:
        return ""
    values = sorted(p.y_value for p in points)
    low, high = values[tail], values[-tail - 1]
    if high <= low or values[-1] - values[0] < 5 * (high - low):
        return ""
    inside = tuple(p for p in points if low <= p.y_value <= high)
    return f"""<details class="zoom"><summary>放大密集区域 · {len(inside)} 个点</summary>
    <figure><small>Y　{y}　·　{_number(low)} 至 {_number(high)}</small>
    {_chart(inside, None)}
    <figcaption>X　{x}　·　按 Y 排序，两端各取约 5% 作为边界，同值保留。
    此图省略 {len(points) - len(inside)} 个点。上方全图和回归结果仍使用全部 {len(points)} 对观测。</figcaption></figure></details>"""


def _windows(windows: tuple[research.WindowFit, ...], points) -> str:
    if not windows:
        return ""
    rows = []
    for w in windows:
        f = visible_window(w, points)
        span = f"{w.actual_start_year}–{w.actual_end_year}" if f.n else "—"
        rows.append(
            f"<tr><td>{_text(w.window.label)}</td><td>{span}</td><td>{f.n}</td><td>{_number(f.slope)}</td><td>{_coefficient(f.r_squared)}</td></tr>"
        )
    return (
        "<section><h2>分段比较</h2><table><thead><tr><th>窗口</th><th>实有年份</th>"
        "<th>配对</th><th>斜率</th><th>R²</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table><small>每段至少需要 3 组配对，且两项指标均有变化，才显示拟合结果。</small></section>"
    )


def _pair_scope(point) -> str:
    if isinstance(point, research.CrossCountryPoint):
        return f"X {_text(point.country_iso3)} / Y {_text(point.y_country_iso3)}"
    return _text(point.country_iso3)


def _table(points) -> str:
    if not points:
        return ""
    rows = "".join(
        f"<tr><td>{_pair_scope(p)}</td><td>{_text(p.x_period)}</td><td>{p.x_value}</td>"
        f"<td>{_text(p.y_period)}</td><td>{p.y_value}</td></tr>"
        for p in points
    )
    return (
        '<details class="records"><summary>查看图中配对值</summary><table><thead><tr><th>经济体</th><th>X 期间</th>'
        "<th>X 值</th><th>Y 期间</th><th>Y 值</th></tr></thead><tbody>"
        + rows
        + "</tbody></table></details>"
    )


def _checks(sample, fit, view, x, y, views, marked):
    """Only a mode is supplied by the reader. All numbers come from the ZIP."""
    r = fit.pearson_r
    cross = sample.mode == "cross_section"
    points = sorted(
        sample.points, key=lambda p: p.country_iso3 if cross else p.y_period
    )
    if r is None or len(points) < 3:
        if view != "all":
            raise ValueError("No valid check")
        return "<p>配对不足或指标缺乏变化，未计算探索性对照。</p>", ()

    def month(period):
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])-01", period):
            raise ValueError("Not a regular period")
        return int(period[:4]) * 12 + int(period[5:7])

    step = {"annual": 12, "quarterly": 3, "monthly": 1}.get(sample.frequency)
    try:
        aligned = step and all(
            month(p.y_period) - month(p.x_period) == step * sample.lag_steps
            for p in points
        )
    except ValueError:
        aligned = False
    if not aligned:
        if view != "all":
            raise ValueError("Unsupported calendar")
        return "<p>配对日历无法重建，未计算探索性对照。</p>", ()

    def date(p):
        return _text(p.y_period[:4] if sample.frequency == "annual" else p.y_period)

    def row(label, estimate, current=False):
        value = estimate.pearson_r
        cells = (
            f"<td>{_coefficient(value)}</td><td>{_coefficient(value - r)}</td>"
            if value is not None
            else '<td colspan="2">剩余样本变动不足</td>'
        )
        return f"<tr><th>{label}{' · 当前' if current else ''}</th><td>{estimate.n}</td>{cells}</tr>"

    rows = [row("完整样本", fit, view == "all")]
    note = ""
    choices = {}
    if (
        cross
        and not sample.lag_steps
        and len(sample.matched_y_periods) == 1
        and 5 <= fit.n <= 300
    ):
        shifts = []
        for p in points:
            remaining = [q for q in points if p is not q]
            check = refit(remaining)
            rows.append(row("去掉 " + _text(p.country_iso3), check))
            if check.pearson_r is not None:
                shifts.append((abs(check.pearson_r - r), p, check.pearson_r))
        note = "每次排除一个经济体，其他配对保持不变。"
        if len(shifts) == fit.n:
            largest = max(shifts, key=lambda item: item[0])
            if largest[0] >= 0.001:
                marked = [largest[1]]
                similar = [
                    f"{_text(p.country_iso3)}（r = {_coefficient(value)}）"
                    for size, p, value in shifts
                    if largest[0] - size < 0.005
                ]
                note += (
                    "变化幅度最大或与最大幅度相差不足 0.005 的有"
                    + "、".join(similar)
                    + "。"
                )
    if sample.mode == "time_series" and len(sample.countries) == 1:
        if marked:
            dates = "、".join(date(p) for p in marked)
            note = f"完整样本图中标记的 Y 期为 {dates}。"
        if "marked" in views:
            choices["marked"] = ("仅去掉标记点", *views["marked"])
        if "later" in views:
            later, shifted = views["later"]
            choices["later"] = (f"从 {date(later[0])} 起", later, shifted)
            note += f"首个有效 Y 日期后移五个日历年，共排除 {fit.n - shifted.n} 组，保留原始 X 配对。"
            if abs(shifted.pearson_r) < 0.1:
                note += "后移后线性相关接近零。"
        for key, (name, _, estimate) in choices.items():
            rows.append(row(name, estimate, view == key))
    chart = ""
    if view != "all":
        if view not in choices:
            raise ValueError("Unavailable sample check")
        name, selected, estimate = choices[view]
        chart = f"""<figure><h2>当前探索性对照 · {name}</h2>
        <p>{date(selected[0])} 至 {date(selected[-1])} · {estimate.n} 组 · r = {_coefficient(estimate.pearson_r)}
        · X 均值 {estimate.x_mean:.2f} · Y 均值 {estimate.y_mean:.2f}</p>
        <small>Y　{y}</small>{_chart(tuple(selected), estimate)}
        <figcaption>X　{x}　·　仅展示对照样本与重新拟合的直线。</figcaption></figure>"""
    direction = (
        "线性相关接近零"
        if abs(r) < 0.1
        else (
            "呈" + ("弱" if abs(r) < 0.3 else "") + ("正" if r > 0 else "负") + "相关"
        )
    )
    if len(rows) == 1:
        return (
            f"<p>完整样本 {fit.n} 组 · r = {_coefficient(r)}。{note}"
            "当前样本未提供可复算的对照。</p>"
        ), marked
    return (
        f"""<h2>完整样本中，两项指标{direction} · r = {_coefficient(r)}</h2>
    <table><thead><tr><th>样本</th><th>n</th><th>r</th><th>Δr</th></tr></thead>
    <tbody>{"".join(rows)}</tbody></table><p>{note}</p>
    <small>各项均从核验后的完整配对独立重算，Δr 为相对完整样本的系数差。对照仅供探索，不能证明稳健性或因果关系。ZIP 不记录历史浏览选择。</small>{chart}""",
        marked,
    )


def _evidence(d):
    """Keep the selected sample visible when PDF printing omits raw tables."""

    def labels(values):
        return "、".join(_text(str(v)) for v in values) or "无"

    def dates(values):
        return labels([v[:4] if d["annual"] else v for v in values])

    n, r = d["n"], d["r"]
    parts = [
        "<h2>图中样本核对</h2>",
        f"<p>{labels(d['countries'])} · {n} / {d['full']} 组 · r = {_coefficient(r)}。以未舍入值判断，r 与 R² 通常显示三位小数，斜率与区间通常保留两位。</p>",
    ]
    if d["removed"]:
        parts.append(
            f"<p>本次筛选排除的 Y 期　{dates(d['removed'])}。原始配对保持不变。</p>"
        )
    if d["gaps"]:
        parts.append(
            f"<p>完整样本中间缺少配对的年份　{labels(d['gaps'])}。滞后和变化按日历计算，缺年不补零、不跨缺口接续。</p>"
        )
    for leg in d["aggregation"]:
        axis = leg["axis"].upper()
        size = leg["size"]
        units = "个月" if size == 12 else "个季度"
        policy = (
            "需要全年观测" if d["complete"] else "仅按实际观测期求年均，允许不足全年"
        )
        years = labels(
            [
                f"{m['country']} {m['year']} ({m['count'] or '—'}/{size})"
                for m in leg["members"]
            ]
        )
        parts.append(f"<p>{axis} · {policy}。每年纳入多少{units}　{years}。</p>")
        if size == 12:
            parts.append(
                "<small>跨国比较页要求每年 12 个月齐全，同一年在两处可能有不同的入样结果。</small>"
            )
    if d["opposite"] is not None:
        opposite = d["opposite"]
        rule = "都高于或都低于各自均值" if r < 0 else "一项高于均值而另一项低于均值"
        parts.append(
            f"<p>与图中总体方向相反的配对 {len(opposite)}/{n} 组，两项{rule}。对应 Y 期或经济体　{dates(opposite)}。</p>"
        )
    else:
        parts.append(
            "<p>不足 5 组、无有效系数或 |r| 小于 0.1 时，不判断方向或统计反例。</p>"
        )
    if d["annual"] and n:
        if d["outliers"]:
            values = labels(
                [
                    f"{event['year']} 年 {event['axis'].upper()} = {_number(event['value'], 3)}（前期中位数 {_number(event['median'], 3)}，MAD {_number(event['mad'], 3)}，{event['n']} 年）"
                    for event in d["outliers"]
                ]
            )
            parts.append(
                f"<p>异常观测　{values}。标记不改变样本，不能据此断定数据有误。</p>"
            )
            parts.append(
                "<small>各轴独立对照此前十个日历年，至少八年有值且中位绝对偏差 MAD 大于零，偏离中位数超过 3 × 1.4826 × MAD 时标记。</small>"
            )
        if d["opposite"] is not None:
            trial = d["sensitivity"]
            if trial:
                extra = (
                    "紧邻次年共用变化基期时一并剔除。"
                    if len(trial["years"]) > 1
                    else ""
                )
                parts.append(
                    f"<p>首次触发敏感性检查的 Y 年为 {trial['years'][0]}。试删 {labels(trial['years'])} 年，n = {n} → {trial['n']}，r = {_coefficient(r)} → {_coefficient(trial['r'])}。{extra}</p>"
                )
            else:
                parts.append("<p>逐年试删未触发敏感性条件。</p>")
            parts.append(
                "<small>按 Y 年先后复算，r 变号、归零、无法计算或变化幅度超过原绝对值的一半时停止。敏感性与单项异常分开判断，均不能证明因果。</small>"
            )
    pace = d["pace"]
    if pace:
        parts.append("<h2>增长速度与失业率年度变化</h2>")
        for key, name in (("slower", "正增长且放缓"), ("steady", "正增长且持平或加快")):
            group = pace[key]
            years = group["years"]
            mean = group["mean"]
            change = (
                f"，失业率平均变化 {_number(mean, 3)} 个百分点"
                if mean is not None
                else ""
            )
            parts.append(f"<p>{name} {len(years)} 年　{labels(years)}{change}。</p>")
        parts.append(
            f"<p>零增长或负增长 {len(pace['nonpositive'])} 年　{labels(pace['nonpositive'])}。缺少相邻年份　{labels(pace['unmatched'])}。</p>"
        )
        parts.append(
            "<small>与上一公历年实际 GDP 增速相比。任一正增长组少于 3 年时不比较均值。描述性分组不能划定官方经济周期或证明因果。</small>"
        )
    return "".join(parts)


def render(run: VerifiedRun, *, view: str = "all") -> str:
    """Build one deterministic page from the same bytes used by the verifier."""
    s = run.sample
    f = visible_fit(run.fit, s.points)
    x = _leg(s.x_indicator, s.x_transform, s.x_unit)
    y = _leg(s.y_indicator, s.y_transform, s.y_unit)
    if isinstance(s, research.CrossCountrySample):
        x = _text(s.countries[0]) + " " + x
        y = _text(s.y_country_iso3) + " " + y
    views, marked = sample_views(s, f)
    checks, marked = _checks(s, f, view, x, y, views, marked)
    selected, estimate = views[view]
    current = view_evidence(s, selected, estimate, run.annual_policy)
    banner = (
        "<aside><strong>合成数据练习</strong> · 数值仅用于演示方法，不能当作真实经济观测。</aside>"
        if current["synthetic"]
        else ""
    )
    countries = sorted({_pair_scope(p) for p in s.points})
    period = s.matched_y_periods
    span = f"{_text(period[0])} 至 {_text(period[-1])}" if period else "无匹配期间"
    bounds = (
        " 至 ".join(_text(v) for v in s.date_range) if s.date_range else "全部可用期间"
    )
    scope = "、".join(countries) or "无配对经济体"
    pooled = "合并样本可能掩盖经济体之间的差异。" if len(countries) > 1 else ""
    reasons = Counter(_text(e.reason) for e in s.exclusions)
    excluded = (
        "，".join(f"{reason} × {n}" for reason, n in sorted(reasons.items())) or "无"
    )
    evidence = (
        "、".join(
            sorted(
                {
                    _text(k)
                    for p in s.points
                    for k in (p.x_evidence_label, p.y_evidence_label)
                }
            )
        )
        or "无"
    )
    if f.slope is None:
        finding = "少于 3 组配对。" if f.n < 3 else "至少一项指标缺少变化。"
        finding += "无法估计斜率或判断相关强度，仅展示观测值。"
        legend = ""
    else:
        finding = f"每增加 1 个 X 单位，拟合的 Y 变化 {_number(f.slope)} 个单位。截距为 {_number(f.intercept)}。"
        legend = '<span class="line">━ 最小二乘拟合</span>'
    if f.slope_ci_low is not None and f.slope_ci_high is not None:
        finding += f"斜率的 95% 区间为 [{_number(f.slope_ci_low)}, {_number(f.slope_ci_high)}]。"
    elif f.slope is not None:
        finding += "当前样本无法计算斜率区间。"
    title = f"{x} 与 {y} 如何关联？"
    fit_label = (
        "范围内没有配对观测。"
        if not f.n
        else "每个点代表一对实际入样值，重叠点可在明细中核对。"
    )
    strategy = {"latest": "各期最新版本"}.get(s.vintage_policy, _text(s.vintage_policy))
    kind = {"time_series": "时间序列", "cross_section": "横截面"}.get(
        s.mode, _text(s.mode)
    )
    frequency = {"annual": "年度", "quarterly": "季度", "monthly": "月度"}.get(
        s.frequency, _text(s.frequency)
    )
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{title} · MacroPulse</title><style>{_STYLE}</style></head>
<body><main><header>MacroPulse / 研究札记 <small>离线快照 · {run.sample_id[:10]}</small></header>
<h1>{title}</h1><small>{scope}　·　Y 期间 {span}</small>
<p>筛选范围　{bounds}　·　{kind}　·　{frequency}　·　X 滞后 {int(s.lag_steps)} 期</p>
{banner}{checks}
{_evidence(current)}
{_table(selected)}
<h2>正式运行 · 完整样本</h2>
<div class="stats"><div>有效配对<b>{f.n}</b></div><div>排除记录<b>{len(s.exclusions)}</b></div>
<div>回归斜率<b>{_number(f.slope)}</b></div><div>拟合优度 R²<b>{_coefficient(f.r_squared)}</b></div></div>
<figure><div class="legend"><span>● Y　{y}</span>{legend}</div>{_chart(s.points, f, marked)}
<figcaption>X　{x}　·　{fit_label}</figcaption></figure>
{_detail(s.points, x, y)}
<aside>{finding}{pooled}序列相关性及极端值会影响结果。区间仅供描述，不能推断因果。</aside>
{_windows(run.windows, s.points)}
<section><h2>样本与方法</h2><p>按{kind}配对，频率为{frequency}，X 滞后 {int(s.lag_steps)} 期。
版本策略为{strategy}，聚合规则 {_text(s.aggregation or "无")}，年度策略 {_text(run.annual_policy or "无")}。
对有效配对进行含截距的一元最小二乘拟合。破折号表示无法计算。</p>
<p>排除原因　{excluded}</p>
<p>来源 X　{_sources(run.x_sources)}<br>来源 Y　{_sources(run.y_sources)}<br>证据标签　{evidence}</p></section>
<section><h2>复核记录</h2><p>已按归档中的配对记录重新计算并核对两个 CSV。数据来源未经签名认证。ZIP 保存完整样本及原始精度，复核从完整样本开始。当前解释按 {_text(READING_VERSION)} 重新生成。ZIP 不保存原网页解读或浏览选择，核对时请恢复相同筛选。</p>
<small>算法　{_text(research.ALGORITHM_VERSION)}　·　数据库版本{"已记录" if run.snapshot else "未记录"}<br>
归档代码版本　<code>{_text(run.code_sha or "未锁定")}</code><br>
样本　<code>{run.sample_id}</code><br>运行　<code>{run.run_id}</code></small></section>
<footer>MacroPulse / 本地生成 <span>浏览器打印可另存为 PDF，明细保留在 HTML 和原 ZIP 中。</span></footer>
</main></body></html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.suffix.lower() != ".html":
        parser.error("Output must end in .html")
    try:
        page = render(verify(args.archive))
        with args.output.open("x", encoding="utf-8") as f:
            f.write(page)
    except FileExistsError:
        parser.error("Output already exists")
    except (InvalidArchive, OSError, ValueError, TypeError, ArithmeticError):
        parser.error("Cannot verify the input or write the report")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
