"""Render a captured research result as an offline, printable HTML document."""

from __future__ import annotations

import math
import re
from datetime import date
from html import escape

_COLORS = ("#1956a3", "#087569", "#925100", "#7c3b86")
_DASHES = ("none", "7 4", "2 4", "10 3 2 3")
_URL = re.compile(r"\b(?:https?://|www\.)[^\s<>]+", re.IGNORECASE)
_HEADINGS = ("Chart and sample", "Method", "Sources", "Reproducibility")


def _text(value, fallback="Unavailable"):
    return (
        escape(_URL.sub("[link omitted]", str(value)))
        if value not in (None, "")
        else fallback
    )


def _number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _axis(data, axis):
    label, unit = data.get(f"label_{axis}"), data.get(f"unit_{axis}")
    return f"{label} ({unit})" if unit else label


def _span(values):
    low, high = min(values), max(values)
    if low == high:
        padding = abs(low) * 0.05 or 1
        return low - padding, high + padding
    return low, high


def _chart(data):
    scatter = data["kind"] == "scatter"
    indexed = data["kind"] == "index"
    rows = data["rows"]
    dates = {}
    if not scatter:
        dates = {row["period"]: date.fromisoformat(row["period"]) for row in rows}
    samples = [
        (row["x"] if scatter else dates[row["period"]].toordinal(), row["y"], row)
        for row in rows
        if _number(row["y"]) and (not scatter or _number(row.get("x")))
    ]
    if not samples:
        return '<p class="notice">No observations are available to chart for this sample.</p>'
    series = sorted({row["series"] for _, _, row in samples})
    colors = {
        name: (_COLORS[i % len(_COLORS)], _DASHES[i % len(_DASHES)])
        for i, name in enumerate(series)
    }
    xs = [x for x, _, _ in samples]
    if dates:
        xs = [d.toordinal() for d in dates.values()]
    ys = [y for _, y, _ in samples]
    fit = data.get("fit") or {}
    slope, intercept = fit.get("slope"), fit.get("intercept")
    endpoints = None
    if scatter and _number(slope) and _number(intercept):
        fitted = [slope * x + intercept for x in (min(xs), max(xs))]
        if all(map(_number, fitted)):
            endpoints = fitted
            ys.extend(fitted)
    left, top, width, height = 106, 19, 471, 205
    xmin, xmax = _span(xs)
    ymin, ymax = _span(ys)

    def xp(x):
        return left + width * ((x - xmin) / (xmax - xmin))

    def yp(y):
        return top + height * (1 - (y - ymin) / (ymax - ymin))

    def line(x1, y1, x2, y2, color, dash="none"):
        return (
            f'<line x1="{x1:.3f}" y1="{y1:.3f}" x2="{x2:.3f}" y2="{y2:.3f}" '
            f'stroke="{color}" stroke-dasharray="{dash}" fill="none"/>'
        )

    def segment(start, end, color, dash):
        return line(xp(start[0]), yp(start[1]), xp(end[0]), yp(end[1]), color, dash)

    def tick(x, y, value, anchor):
        return f'<text x="{x:.3f}" y="{y:.3f}" text-anchor="{anchor}">{_text(value)}</text>'

    marks = []
    for i in range(5):
        y = ymin + (ymax - ymin) * i / 4
        screen_y = yp(y)
        marks.append(line(left, screen_y, left + width, screen_y, "#d8e1ec"))
        marks.append(
            tick(
                left - 10,
                screen_y + 5,
                f"{y:,.1f}" if abs(y) >= 1000 else f"{y:.4g}",
                "end",
            )
        )
    marks.append(line(left, top, left, top + height, "#43566d"))
    marks.append(line(left, top + height, left + width, top + height, "#43566d"))
    if scatter:
        tick_values = [xmin + (xmax - xmin) * i / 4 for i in range(5)]
        ticks = [(x, f"{x:.4g}") for x in tick_values]
    else:
        periods = sorted({min(dates.values()), max(dates.values())})
        ticks = [
            (d.toordinal(), str(d.year) if indexed else d.isoformat()) for d in periods
        ]
    for x, label in ticks:
        marks.append(tick(xp(x), 249, label, "middle"))
    if endpoints is not None:
        start, end = (min(xs), endpoints[0]), (max(xs), endpoints[1])
        marks.append(segment(start, end, "#14283f", "5 4"))
    if indexed:
        points = {(row["series"], row["period"]): (x, y) for x, y, row in samples}
        for name, (color, dash) in colors.items():
            previous_date, previous = None, None
            for period, observed in sorted(dates.items()):
                point = points.get((name, period))
                if previous and point and observed.year == previous_date.year + 1:
                    marks.append(segment(previous, point, color, dash))
                previous_date, previous = observed, point
    for x, y, row in samples:
        color, _ = colors[row["series"]]
        marks.append(
            f'<circle cx="{xp(x):.3f}" cy="{yp(y):.3f}" r="3.4" fill="{color}"/>'
        )

    legend = [
        f'<li><i class="key key-{i % len(_COLORS)}" aria-hidden="true"></i>{_text(name)}</li>'
        for i, name in enumerate(series)
    ]
    if endpoints is not None:
        legend.append('<li><i class="key key-fit" aria-hidden="true"></i>OLS fit</li>')
    return f"""<figure><p class="axis">Vertical axis <strong>{_text(_axis(data, "y"))}</strong></p>
<svg viewBox="0 0 640 258" role="img" aria-labelledby="chart-title chart-desc">
<title id="chart-title">{_text(data["title"])} · {_text(data["period"])}</title>
<desc id="chart-desc">{_text(data["finding"])} Exact values appear in the sample table.</desc>
{"".join(marks)}</svg><figcaption>
<p class="axis">Horizontal axis <strong>{_text(_axis(data, "x"))}</strong></p>
<ul class="legend">{"".join(legend)}</ul></figcaption></figure>"""


def _table(data):
    scatter = data["kind"] == "scatter"
    replay = data["kind"] == "replay"
    headers = [
        ("series", "Series"),
        ("period", "Release date" if replay else "Observation period"),
    ]
    if scatter:
        headers.extend((("x_period", "X observation period"), ("x", _axis(data, "x"))))
    headers.append(("y", _axis(data, "y")))
    headings = "".join(
        f'<th scope="col">{_text(heading)}</th>' for _, heading in headers
    )
    lines = []
    for row in data["rows"]:
        cells = "".join(
            f'<td class="numeric">{_text(row.get(key))}</td>'
            if key in ("x", "y")
            else f"<td>{_text(row.get(key))}</td>"
            for key, _ in headers
        )
        lines.append(f"<tr>{cells}</tr>")
    if not lines:
        empty_row = (
            f'<tr><td colspan="{len(headers)}">No sample rows available.</td></tr>'
        )
        lines.append(empty_row)
    return f"""<div class="table-wrap" tabindex="0" role="region" aria-label="Data table">
<table><caption>Sample data</caption><thead><tr>{headings}</tr></thead>
<tbody>{"".join(lines)}</tbody></table></div>"""


def _list(values):
    return "<ul>" + "".join(f"<li>{_text(value)}</li>" for value in values) + "</ul>"


def _metadata(items):
    return (
        "<dl>"
        + "".join(
            f"<div><dt>{_text(label)}</dt><dd>{_text(value)}</dd></div>"
            for label, value in items
        )
        + "</dl>"
    )


_CSS = """
:root { color-scheme: light; font-family: system-ui,sans-serif; color: #14283f; background: #f6f8fb; }
* { box-sizing: border-box; }
body { margin: 0; line-height: 1.55; }
main { max-width: 56rem; margin: 2rem auto; background: white; border-top: .35rem solid #1956a3;
       padding: clamp(1rem,4vw,3rem); }
h1,h2,h3,p,li,dd,td,th { overflow-wrap: anywhere; }
h1,h2,h3 { line-height: 1.2; margin: 0; }
h1 { font-size: clamp(1.8rem,4vw,2.65rem); letter-spacing: -.025em; max-width: 24ch; }
h2 { font-size: 1.42rem; } h3 { font-size: 1.08rem; margin-top: 1.2rem; }
p,ul { margin: .55em 0 .85em; }
section { margin-top: 1.65rem; }
.brand { color: #1956a3; font-weight: 700; margin: 0 0 .55rem; }
.question { font-size: 1.15rem; } .finding { font-size: 1.12rem; font-weight: 600; }
.note,.axis,dt { color: #43566d; font-size: .9rem; }
.notice { background: #f6f8fb; border-left: .2rem solid #1956a3; padding: .55rem .85rem; }
figure { margin: .75rem 0 1.2rem; padding: .65rem; border: 1px solid #d8e1ec; }
svg { width: 100%; height: auto; display: block; color: #14283f; }
svg text { font-size: 15px; fill: currentColor; font-variant-numeric: tabular-nums; }
svg line { stroke-width: 1.5; } .axis { margin: 0; } figcaption .axis { text-align: center; }
.legend { list-style: none; padding: 0; display: flex; flex-wrap: wrap; gap: .3rem 1rem; margin-bottom: 0; }
.legend li { display: flex; align-items: center; gap: .35rem; }
.key { display: inline-block; width: 1.5em; border-top: 3px solid #1956a3; flex: none; }
.key-1 { border-color: #087569; border-top-style: dashed; }
.key-2 { border-color: #925100; border-top-style: dotted; }
.key-3 { border-color: #7c3b86; border-top-style: double; }
.key-fit { border-top: 2px dashed #14283f; }
.table-wrap { overflow-x: auto; max-width: 100%; }
:focus-visible { outline: 3px solid #1956a3; outline-offset: -3px; }
table { min-width: 30rem; border-collapse: collapse; width: 100%; font-size: .9rem; }
caption { text-align: left; font-weight: 700; padding: .45rem 0; }
th,td { text-align: left; vertical-align: top; padding: .4rem .55rem; border-bottom: 1px solid #d8e1ec; }
th { background: #f6f8fb; }
.numeric { font-variant-numeric: tabular-nums; text-align: right; }
dl { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(100%,13rem),1fr)); gap: .6rem 1rem; }
dd { margin: 0; }
@media (max-width: 42rem) { main { margin: 0 auto; } }
@page { size: A4; margin: 15mm; }
@media print {
  :root { background: white; } body { font-size: 10pt; } main { margin: 0; padding: 0; max-width: none; }
  .print-help { display: none; } .table-wrap { overflow: visible; }
  h1,h2,h3,caption { break-after: avoid; } figure,tr,dl > div { break-inside: avoid; }
  table { font-size: 9pt; } th,td { padding: .22rem .38rem; } thead { display: table-header-group; } p,li { orphans: 3; widows: 3; }
}
"""


def render_case(data: dict, *, sections=()) -> str:
    """Render one snapshot, with optional explicitly supplied plain-text sections."""
    headings = {heading.casefold() for heading in _HEADINGS}
    extra = []
    for heading, render in sections:
        if not isinstance(heading, str) or not heading.strip() or not callable(render):
            raise ValueError("Report sections require a heading and a callable")
        name = heading.strip().casefold()
        if name in headings:
            raise ValueError(f"Duplicate report section heading: {heading!r}")
        headings.add(name)
        extra.append((heading.strip(), render))
    fit = data.get("fit") or {}
    slope, lower, upper = (
        fit.get(key) for key in ("slope", "slope_ci_low", "slope_ci_high")
    )
    uncertainty = ""
    if data["kind"] == "scatter":
        interval = (
            f"{lower:.6g} to {upper:.6g}"
            if _number(lower) and _number(upper)
            else "Unavailable"
        )
        uncertainty = _metadata(
            (("OLS slope", slope), ("95% slope confidence interval", interval))
        )
    sources = data.get("sources") or []
    warnings = data.get("warnings") or []
    params = sorted((data.get("parameters") or {}).items())
    reproducibility = (
        ("Case ID", data.get("case_id")),
        ("Sample ID", data.get("sample_id")),
        ("Report ID", data.get("report_id")),
        ("Report version", data.get("version")),
        ("Snapshot", data.get("snapshot")),
        ("Code revision", data.get("code_sha")),
        ("Excluded items", len(data.get("exclusions") or [])),
    )
    title = _text(data["title"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | MacroPulse</title><style>{_CSS}</style></head>
<body><main><header><p class="brand">MacroPulse Research</p><h1>{title}</h1>
<p class="question">{_text(data["question"])}</p><p class="finding">{_text(data["finding"])}</p>
{_metadata((("Sample period", data["period"]), ("Information cutoff", data.get("cutoff") or "Latest available")))}
<p class="note print-help">To save a PDF, open your browser’s Print menu, select A4 and choose Save as PDF.</p>
</header>
<section><h2>Chart and sample</h2>{_chart(data)}<p class="notice"><strong>Caveat</strong> {_text(data["caveat"])}</p>
{_table(data)}</section>
<section><h2>Method</h2><p>{_text(data["method"])}</p>{uncertainty}
{("<h3>Sample notes</h3>" + _list(warnings)) if warnings else ""}</section>
<section><h2>Sources</h2>{_list(sources) if sources else "<p>Source metadata is unavailable for this sample.</p>"}</section>
{"".join(f"<section><h2>{_text(heading)}</h2><p>{_text(render(data))}</p></section>" for heading, render in extra)}
<section><h2>Reproducibility</h2>{_metadata(reproducibility)}
{("<h3>Analysis parameters</h3>" + _metadata(params)) if params else ""}</section>
</main></body></html>"""
