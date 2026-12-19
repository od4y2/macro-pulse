"""Turn a verified MacroPulse ZIP into one offline, printable HTML file."""

from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter
from html import escape
from pathlib import Path

from macropulse.analysis import research
from scripts.verify_research import InvalidArchive, VerifiedRun, verify

_LABELS = {
    "unemployment_rate": "失业率",
    "cpi_inflation": "CPI 通胀率",
    "policy_rate": "政策利率",
    "gdp_real_growth": "实际 GDP 增速",
    "gdp_real_level_usa": "美国实际 GDP",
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


def _number(value: float | None) -> str:
    return "—" if value is None else format(value, ".5g")


def _leg(indicator: str, transform: str, unit: str) -> str:
    name = _text(_LABELS.get(indicator, indicator))
    if transform == "yoy":
        return name + "同比变化（%）"
    if transform == "pp_change":
        return name + "变动（百分点）"
    return f"{name}（{_text(_UNITS.get(unit, unit))}）"


def _sources(records: tuple[str, ...]) -> str:
    # Only show short provider and series identifiers. Never render source
    # payloads, server names, raw data locations or URLs.
    labels = set()
    for raw in records:
        try:
            item = json.loads(raw)
        except (TypeError, ValueError, RecursionError):
            continue
        if not isinstance(item, dict):
            continue
        pair = (item.get("system"), item.get("code"))
        if all(
            isinstance(s, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", s)
            for s in pair
        ):
            labels.add(" / ".join(pair))
    return "、".join(sorted(labels)) or "未提供可显示的来源编号"


def _range(values: list[float]) -> tuple[float, float]:
    low, high = min(values), max(values)
    pad = (high - low) * 0.07 if high > low else max(abs(low) * 0.05, 1)
    return low - pad, high + pad


def _chart(
    points: tuple[research.PairedPoint, ...], fit: research.RegressionFit | None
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
        title = f"{_text(p.country_iso3)} · {_text(p.y_period)} · X {p.x_value} / Y {p.y_value}"
        svg.append(
            f'<circle cx="{px(p.x_value):.2f}" cy="{py(p.y_value):.2f}" r="4.4" fill="#057469" fill-opacity=".66"><title>{title}</title></circle>'
        )
    if ends:
        coords = " ".join(f"{px(x):.2f},{py(y):.2f}" for x, y in ends)
        svg.append(
            f'<polyline points="{coords}" fill="none" stroke="#b34617" stroke-width="2.6"/>'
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


def _windows(windows: tuple[research.WindowFit, ...]) -> str:
    if not windows:
        return ""
    rows = []
    for w in windows:
        f = w.fit
        span = f"{w.actual_start_year}–{w.actual_end_year}" if f.n else "—"
        rows.append(
            f"<tr><td>{_text(w.window.label)}</td><td>{span}</td><td>{f.n}</td><td>{_number(f.slope)}</td><td>{_number(f.r_squared)}</td></tr>"
        )
    return (
        "<section><h2>分段比较</h2><table><thead><tr><th>窗口</th><th>实有年份</th>"
        "<th>配对</th><th>斜率</th><th>R²</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></section>"
    )


def _table(sample: research.PairSample) -> str:
    if not sample.points:
        return ""
    rows = "".join(
        f"<tr><td>{_text(p.country_iso3)}</td><td>{_text(p.x_period)}</td><td>{p.x_value}</td>"
        f"<td>{_text(p.y_period)}</td><td>{p.y_value}</td></tr>"
        for p in sample.points
    )
    return (
        '<details class="records"><summary>查看全部配对值</summary><table><thead><tr><th>经济体</th><th>X 期间</th>'
        "<th>X 值</th><th>Y 期间</th><th>Y 值</th></tr></thead><tbody>"
        + rows
        + "</tbody></table></details>"
    )


def render(run: VerifiedRun) -> str:
    """Build one deterministic page from the same bytes used by the verifier."""
    s, f = run.sample, run.fit
    x = _leg(s.x_indicator, s.x_transform, s.x_unit)
    y = _leg(s.y_indicator, s.y_transform, s.y_unit)
    countries = sorted({_text(p.country_iso3) for p in s.points})
    period = s.matched_y_periods
    span = f"{_text(period[0])} 至 {_text(period[-1])}" if period else "无匹配期间"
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
        finding = f"无法估计斜率。拟合状态为 {_text(f.status)}。"
        legend = ""
    else:
        finding = f"每增加 1 个 X 单位，拟合的 Y 变化 {_number(f.slope)} 个单位。截距为 {_number(f.intercept)}。"
        legend = '<span class="line">━ 最小二乘拟合</span>'
    if f.slope_ci_low is not None and f.slope_ci_high is not None:
        finding += f"斜率的 95% 区间为 [{_number(f.slope_ci_low)}, {_number(f.slope_ci_high)}]。"
    else:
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
<div class="stats"><div>有效配对<b>{f.n}</b></div><div>排除记录<b>{len(s.exclusions)}</b></div>
<div>回归斜率<b>{_number(f.slope)}</b></div><div>拟合优度 R²<b>{_number(f.r_squared)}</b></div></div>
<figure><div class="legend"><span>● Y　{y}</span>{legend}</div>{_chart(s.points, f)}
<figcaption>X　{x}　·　{fit_label}</figcaption></figure>
{_detail(s.points, x, y)}
<aside>{finding}{pooled}序列相关性及极端值会影响结果。区间仅供描述，不能推断因果。</aside>
{_windows(run.windows)}
<section><h2>样本与方法</h2><p>按{kind}配对，频率为{frequency}，X 滞后 {int(s.lag_steps)} 期。
版本策略为{strategy}，聚合规则 {_text(s.aggregation or "无")}，年度策略 {_text(run.annual_policy or "无")}。
对有效配对进行含截距的一元最小二乘拟合。破折号表示无法计算。</p>
<p>排除原因　{excluded}</p>
<p>来源 X　{_sources(run.x_sources)}<br>来源 Y　{_sources(run.y_sources)}<br>证据标签　{evidence}</p></section>
{_table(s)}
<section><h2>复核记录</h2><p>已按归档中的配对记录重新计算并核对两个 CSV。数据来源未经签名认证。原 ZIP 保留完整精度、日期、排除明细与版本信息。</p>
<small>算法　{_text(research.ALGORITHM_VERSION)}　·　数据库版本{"已记录" if run.snapshot else "未记录"}<br>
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
