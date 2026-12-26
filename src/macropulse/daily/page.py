"""Render the frozen Daily issue as a standalone reading page."""

from __future__ import annotations

import json
import math
import re
from datetime import date
from html import escape

from .ledger import valid_source_url
from .policy_watch import policy_watch
from .sources import SOURCES

_ARCHIVE_FILE = re.compile(r"\d{4}-\d{2}-\d{2}(?:-[A-Za-z0-9_-]+)?\.html")
_WEEKDAYS = "一二三四五六日"
_METRICS = {
    "fuel_policy": {
        "gasoline": ("标准品汽油调价", "元/吨"),
        "diesel": ("标准品柴油调价", "元/吨"),
    },
    "fuel_prices": {
        "gasoline": ("95 号汽油较上旬变动", "%"),
        "diesel": ("0 号柴油较上旬变动", "%"),
    },
    "debt_plan": {
        f"{key}{i}": (f"第 {i + 1} 个月 · {label}计划拍卖额", "十亿美元")
        for i in range(3)
        for key, label in [("two", "两年期"), ("ten", "十年期")]
    },
    "breadth": {
        "share": ("上涨占比", "%"),
        "previous": ("上期上涨占比", "%"),
        "up": ("上涨", "种"),
        "down": ("下跌", "种"),
        "flat": ("持平", "种"),
        "total": ("样本数", "种"),
        "delta": ("上涨占比变化", "个百分点"),
    },
    "wages": {
        "headline_now": ("平摊一次性支付 · 当年", "%"),
        "headline_next": ("平摊一次性支付 · 次年", "%"),
        "raw_now": ("按支付时点 · 当年", "%"),
        "raw_next": ("按支付时点 · 次年", "%"),
        "coverage_now": ("覆盖 · 当年", "%"),
        "coverage_next": ("覆盖 · 次年", "%"),
        "year_now": ("当年", "年"),
        "year_next": ("次年", "年"),
    },
    "sofr": {
        "rate": ("有担保隔夜融资利率", "%"),
        "p99": ("利率第 99 百分位", "%"),
        "tail": ("第 99 百分位与中位利率之差", "基点"),
        "volume": ("成交额", "十亿美元"),
        "threshold": ("历史参照利差", "基点"),
        "change": ("利率变化", "基点"),
        "hits": ("最近三个有效日触发次数", "次"),
    },
    "jobs": {
        "temp3": ("临时用工三个月变化", "%"),
        "total3": ("非农就业三个月变化", "%"),
        "months": ("两者方向相反的连续月份", "个月"),
        "temp": ("当月临时用工", "千人"),
        "total": ("当月非农就业", "千人"),
        "temp_base": ("三个月前临时用工", "千人"),
        "total_base": ("三个月前非农就业", "千人"),
    },
    "ppi": {
        "mom": ("工业生产者出厂价格环比", "%"),
        "yoy": ("工业生产者出厂价格同比", "%"),
        "buying": ("工业生产者购进价格环比", "%"),
        "gap": ("购进与出厂环比差", "个百分点"),
    },
    "policy": {
        "lower": ("联邦基金利率目标下限", "%"),
        "upper": ("联邦基金利率目标上限", "%"),
        "rate": ("政策利率", "%"),
        "refinancing": ("主要再融资利率", "%"),
        "lending": ("边际贷款利率", "%"),
        "change": ("利率调整幅度", "基点"),
    },
    "fx": {
        "up": ("美元升值的样本货币数", "种"),
        "down": ("美元贬值的样本货币数", "种"),
        "total": ("样本货币数", "种"),
        "median": ("美元兑样本货币变动中位数", "%"),
        "EUR": ("美元兑欧元变动", "%"),
        "JPY": ("美元兑日元变动", "%"),
        "GBP": ("美元兑英镑变动", "%"),
        "AUD": ("美元兑澳元变动", "%"),
        "NZD": ("美元兑新西兰元变动", "%"),
        "CHF": ("美元兑瑞士法郎变动", "%"),
        "CAD": ("美元兑加元变动", "%"),
        "SEK": ("美元兑瑞典克朗变动", "%"),
        "NOK": ("美元兑挪威克朗变动", "%"),
    },
    "ust": {
        "two": ("两年期美国国债收益率", "%"),
        "ten": ("十年期美国国债收益率", "%"),
        "spread": ("十年期减两年期收益率", "基点"),
        "two5": ("两年期收益率较五个观测日前变动", "基点"),
        "ten5": ("十年期收益率较五个观测日前变动", "基点"),
    },
}


def _e(value: object) -> str:
    return escape(str(value), quote=True)


def _https(value: str) -> str:
    return _e(value) if valid_source_url(value) else ""


def _id(value: str) -> str:
    return value.encode("utf-8").hex()


def _num(value: object) -> bool:
    return (type(value) is int) or (type(value) is float and math.isfinite(value))


def _number(value: float) -> str:
    return (
        str(value) if isinstance(value, int) else f"{value:.6f}".rstrip("0").rstrip(".")
    )


def _quantity(value: float, unit: str) -> str:
    space = "" if unit == "%" else " "
    return f"{_number(value)}{space}{unit}".rstrip()


def _stamp(stamp: str) -> tuple[str, str]:
    try:
        day = date.fromisoformat(stamp[:10])
        return (
            f"{day.month:02d}.{day.day:02d}",
            f"{day.year} 年 / 星期{_WEEKDAYS[day.weekday()]}",
        )
    except ValueError:
        return "", ""


def _section(ident: str, title: str, note: str = "") -> str:
    return (
        f'<div class="section-heading"><h2 id="{ident}-title">{title}</h2>'
        f"<span>{_e(note)}</span></div>"
    )


def _pin(kind: str, ident: str, title: str, anchor: str) -> str:
    return (
        f'<button hidden type="button" class="pin" data-pin="{kind}-{_id(ident)}" '
        f'data-title="{_e(title)}" data-jump="{anchor}" aria-pressed="false">'
        '<span aria-hidden="true">＋</span> 跟踪</button>'
    )


def _chronology(entry: dict) -> str:
    parts = []
    if entry.get("published"):
        parts.append(("发布时间", entry["published"]))
    if entry.get("effective"):
        parts.append(("生效日", entry["effective"]))
    if entry.get("period") and entry["period"] != entry.get("day"):
        parts.append(("观察期", entry["period"]))
    if entry.get("start"):
        parts.append(("比较起点", entry["start"]))
    date_label = {
        "sofr": "生效日",
        "jobs": "观察期月末",
        "fx": "观察日",
        "ust": "观察日",
    }.get(entry["metric"], "记录日期")
    if entry.get("day"):
        parts.append((date_label, entry["day"]))
    if entry.get("first"):
        parts.append(("首次收录（上海时间）", entry["first"]))
    if entry.get("provisional"):
        parts.append(("数据版本", "含初值"))
    return _definition_list(parts, "dates")


def _definition_list(parts: list[tuple[str, str]], css: str) -> str:
    rows = "".join(
        f"<div><dt>{_e(label)}</dt><dd>{_e(value)}</dd></div>"
        for label, value in parts
        if value
    )
    return f'<dl class="{css}">{rows}</dl>' if rows else ""


def _source_links(entry: dict) -> str:
    links = []
    for url in dict.fromkeys(entry["urls"]):
        safe_url = _https(url)
        if safe_url:
            label = "官方原文" if not links else f"对照出处 {len(links)}"
            links.append(
                f'<a href="{safe_url}" target="_blank" rel="noopener noreferrer">{label}'
                '<span aria-hidden="true"> ↗</span></a>'
            )
    return f'<div class="source-links">{"".join(links)}</div>'


def _metrics(entry: dict) -> str:
    labels = _METRICS.get(entry["metric"], {})
    rows = []
    for key, value in entry["values"].items():
        if key not in labels or not _num(value):
            continue
        label, unit = labels[key]
        if entry["source"] == "ecb" and entry["metric"] == "policy" and key == "rate":
            label = "存款便利利率"
        rows.append(
            f'<tr><th scope="row">{_e(label)}</th><td>{_quantity(value, unit)}</td></tr>'
        )
    if not rows:
        return ""
    return (
        '<table class="metrics"><caption>数据与口径</caption>'
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def _bars(
    title: str, rows: list[tuple[str, int | float]], bound: float, unit: str
) -> str:
    bars = []
    for label, value in rows:
        percent = min(100, max(0, value / bound * 100))
        bars.append(
            f'<div class="bar-label"><span>{_e(label)}</span>'
            f"<b>{_quantity(value, unit)}</b></div>"
            '<div class="bar-track" aria-hidden="true">'
            f'<div class="bar-fill" style="--width:{percent:.3f}%"></div></div>'
        )
    return f'<figure class="figure"><figcaption>{title}</figcaption>{"".join(bars)}</figure>'


def _chart(entry: dict) -> str:
    values = entry["values"]
    if entry["metric"] == "breadth" and all(
        _num(values.get(key)) and 0 <= values[key] <= 100
        for key in ("previous", "share")
    ):
        return _bars(
            "上涨品种占比",
            [("上期", values["previous"]), ("本期", values["share"])],
            100,
            "%",
        )
    keys = ("headline_now", "headline_next", "raw_now", "raw_next")
    if entry["metric"] == "wages" and all(
        _num(values.get(key)) and 0 <= values[key] <= 100 for key in keys
    ):
        now = values.get("year_now")
        next_year = values.get("year_next")
        now_label = f"{_number(now)} 年" if _num(now) else "当年"
        next_label = f"{_number(next_year)} 年" if _num(next_year) else "次年"
        labels = [
            f"平摊 · {now_label}",
            f"平摊 · {next_label}",
            f"按时点 · {now_label}",
            f"按时点 · {next_label}",
        ]
        bound = max(1, math.ceil(max(values[key] for key in keys)))
        return _bars(
            "约定工资 · 一次性支付两种口径",
            [(label, values[key]) for label, key in zip(labels, keys, strict=True)],
            bound,
            "%",
        )
    if entry["metric"] == "sofr":
        trend = entry["trend"][-16:]
        if len(trend) >= 2 and all(
            _num(value) and 0 <= value <= 5000 for value in trend
        ):
            return _rate_chart(trend)
    return ""


def _rate_chart(trend: list[float]) -> str:
    bound = max(1, math.ceil(max(trend)))
    points = " ".join(
        f"{index / (len(trend) - 1) * 340:.2f},{63 - value / bound * 50:.2f}"
        for index, value in enumerate(trend)
    )
    return f"""
    <figure class="figure">
      <figcaption>隔夜融资高价端利差</figcaption>
      <svg viewBox="0 0 340 68" width="340" height="68" aria-hidden="true">
        <path d="M0 63 H340" stroke="var(--rule)" vector-effect="non-scaling-stroke"/>
        <polyline points="{points}" fill="none" stroke="var(--rust)" stroke-width="2"
          vector-effect="non-scaling-stroke"/>
      </svg>
      <div class="chart-note">
        <span>近 {len(trend)} 个有效日 · 纵轴 0–{bound} 基点</span>
        <b>最新 {_quantity(trend[-1], "基点")}</b>
      </div>
    </figure>"""


def _evidence_details(entry: dict, *, show_fact: bool, chart: bool = False) -> str:
    fact = f'<p class="fact">{_e(entry["fact"])}</p>' if show_fact else ""
    warning = (
        f'<p class="record-warning">{_e(entry["warning"])}</p>'
        if entry.get("warning")
        else ""
    )
    labels = [
        ("为什么看", entry["why"]),
        ("另一种解释", entry["caveat"]),
        ("下一次看", entry["next"]),
    ]
    return (
        f"{fact}{warning}{_chart(entry) if chart else ''}{_definition_list(labels, 'observations')}"
        f"{_chronology(entry)}{_metrics(entry)}{_source_links(entry)}"
    )


def _entry_meta(entry: dict) -> str:
    texts = [entry["region"], entry["org"], entry["day"], entry.get("badge", "")]
    if entry.get("stale"):
        texts.append("沿用上次结果")
    return ' <span aria-hidden="true">·</span> '.join(
        _e(item) for item in texts if item
    )


def _feature(entry: dict, signal: bool) -> str:
    anchor = f"e-{_id(entry['id'])}"
    if signal:
        body = (
            f"{_chart(entry)}"
            f"{_definition_list([('为什么看', entry['why']), ('另一种解释', entry['caveat']), ('下一次看', entry['next'])], 'observations')}"
        )
    else:
        body = _definition_list([("下一次看", entry["next"])], "observations")
    return f"""
    <article class="feature">
      <p class="meta">{_entry_meta(entry)}</p>
      <h3>{_e(entry["title"])}</h3>
      <p class="fact">{_e(entry["fact"])}</p>
      {body}
      <div class="actions">
        <a class="entry-jump" href="#{anchor}">查原文与数据 <span aria-hidden="true">↓</span></a>
        {_pin("entry", entry["id"], entry["title"], anchor)}
      </div>
    </article>"""


def _archive_entry(entry: dict) -> str:
    anchor = f"e-{_id(entry['id'])}"
    return f"""
    <details class="record" id="{anchor}" data-entry
      data-region="{_e(entry["region"])}" data-topic="{_e(entry["topic"])}"
      data-source="{_e(entry["org"])}" data-day="{_e(entry["day"])}">
      <summary>
        <span class="meta">{_entry_meta(entry)}</span>
        <span class="record-title">{_e(entry["title"])}</span>
      </summary>
      <div class="record-body">
        {_evidence_details(entry, show_fact=True, chart=True)}
        {_pin("entry", entry["id"], entry["title"], anchor)}
      </div>
    </details>"""


def _evidence_ref(entry: dict) -> str:
    anchor = f"e-{_id(entry['id'])}"
    return f"""
    <li>
      <p class="meta">{_entry_meta(entry)}</p>
      <a href="#{anchor}" class="entry-jump">{_e(entry["title"])}</a>
      <p>{_e(entry["fact"])}</p>
      {_source_links(entry)}
    </li>"""


def _hypothesis(link: dict, entries: dict) -> str:
    anchor = f"h-{_id(link['id'])}"
    evidence = "".join(
        _evidence_ref(entries[ident])
        for ident in dict.fromkeys(link["evidence"])
        if ident in entries
    )
    relation = (
        f'<p class="relation">{_e(link["relation"])}</p>' if link["relation"] else ""
    )
    status = (
        f'<span class="condition">{_e(link["state"])}</span>' if link["state"] else ""
    )
    footer = _definition_list(
        [("下一次看", link["next"]), ("本期进展", link["update"])], "update"
    )
    return f"""
    <article class="hypothesis" id="{anchor}" tabindex="-1">
      <header class="hypothesis-head">
        <div>{status}<h3>{_e(link["title"])}</h3>{relation}</div>
        {_pin("hypothesis", link["id"], link["title"], anchor)}
      </header>
      <div class="hypothesis-grid">
        <div class="evidence">
          <h4>已经观察到</h4>
          <ul>{evidence}</ul>
        </div>
        <div class="interpretation">
          <div class="interpretation-row">
            <h4>待验证的猜想</h4>
            <p>{_e(link["hypothesis"])}</p>
          </div>
          <div class="interpretation-row alternative">
            <h4>另一种解释</h4>
            <p>{_e(link["alternative"])}</p>
          </div>
          <div class="tests">
            <div><h4>什么会支持</h4><p>{_e(link["support"])}</p></div>
            <div><h4>什么会削弱</h4><p>{_e(link["weaken"])}</p></div>
          </div>
        </div>
      </div>
      {footer}
    </article>"""


def _archive(history: list[dict], current_stamp: str) -> str:
    links = []
    for record in history:
        filename = record["file"]
        if _ARCHIVE_FILE.fullmatch(filename):
            active = ' aria-current="page"' if record["label"] == current_stamp else ""
            links.append(
                f'<li><a href="{_e(filename)}"{active}>{_e(record["label"])}</a></li>'
            )
    if not links:
        return ""
    return f"""
    <details class="editions">
      <summary>往期 <span aria-hidden="true">⌄</span></summary>
      <div class="edition-menu">
        <a href="index.html">最新一期</a>
        <ul>{"".join(links)}</ul>
      </div>
    </details>"""


def _filters(entries: list[dict]) -> str:
    choices = []
    for field, label, key in (
        ("region", "地区", "region"),
        ("topic", "主题", "topic"),
        ("source", "来源", "org"),
        ("day", "日期", "day"),
    ):
        values = sorted(
            {entry[key] for entry in entries if entry[key]}, reverse=field == "day"
        )
        options = "".join(
            f'<option value="{_e(value)}">{_e(value)}</option>' for value in values
        )
        choices.append(
            f'<label>{label}<select data-filter="{field}"><option value="">全部</option>'
            f"{options}</select></label>"
        )
    return f"""
    <div class="filters" hidden>
      <label class="search">搜索资料<input type="search" id="search" placeholder="输入标题、事实或主题"></label>
      {"".join(choices)}
    </div>
    <div class="filter-status">
      <span id="result-count" role="status">{len(entries)} 条资料</span>
      <button type="button" id="clear-filters" hidden>清空筛选</button>
    </div>"""


def _source_list(sources: list[dict]) -> str:
    rows = []
    for source in sources:
        state = source["status"] or "未核实"
        css = " source-issue" if state != "正常" else ""
        rows.append(
            f'<li class="source-row{css}"><span>{_e(source["name"])}</span>'
            f"<span>{_e(state)}</span><span>{_e(source['count'])} 条</span>"
            f"<small>{_e(source['detail'])}</small></li>"
        )
    return (
        f'<ul class="sources">{"".join(rows)}</ul>'
        if rows
        else '<p class="empty">本期无来源记录。</p>'
    )


def _tracking(items: list[dict]) -> str:
    return "".join(
        f'<li><span class="condition">{_e(item["state"])}</span>'
        f"<h3>{_e(item['title'])}</h3><p>{_e(item['detail'])}</p></li>"
        for item in items
    )


def _policy_section(view, entries, links):
    if not view:
        return ""
    titles = {c["id"]: c.get("relation") or "原刊分析" for c in links}

    def original(key):
        return f'<a href="#e-{_id(key)}">{_e(entries[key]["title"])}</a>'

    def related_ideas(item):
        return "".join(
            f' · <a href="#h-{_id(k)}">{_e(titles[k])}</a>' for k in item["ideas"]
        )

    parts = [
        '<section id="policy-watch" aria-labelledby="policy-watch-title">',
        _section("policy-watch", "政策观察", "基于本期数据的初步判断"),
    ]
    for key, label in (("gaps", "本期未能核实"), ("uncovered", "尚未覆盖")):
        if view[key]:
            parts.append(f"<p>{label} · {'、'.join(SOURCES[k] for k in view[key])}</p>")
    for topic in view["topics"]:
        if topic["id"] == "usd-yields":
            continue
        sources = " · ".join(
            original(key) for key in topic["policies"] + topic["observations"]
        )
        if topic.get("idea"):
            sources += f' · <a href="#h-{_id(topic["idea"])}">原刊分析</a>'
        figures = "　".join(
            f"{_e(label)} {_e(value)}" for label, value in topic["figures"]
        )
        parts.append(
            f'<details class="more"><summary>{_e(topic["label"])} · {_e(topic["title"])}</summary>'
            f"<p>{figures}</p><p>{_e(topic['summary'])}</p><p>{sources}</p></details>"
        )
    if view["upcoming"]:
        parts.append(
            "<p>未来 30 天生效 · "
            + "、".join(
                f"{_e(entries[k]['effective'])} {original(k)}" for k in view["upcoming"]
            )
            + "</p>"
        )
    for decision in view["decisions"]:
        key = decision["id"]
        parts.append(
            f"<p>{_e(entries[key]['day'])} · {_e(decision['status'])} · "
            f"{original(key)}{related_ideas(decision)}</p>"
        )
    if not view["windows"]:
        parts.append("<p>本期缺少可与政策对照的同期汇率及美债记录。</p>")
    for i, w in enumerate(view["windows"]):
        fx = entries[w["fx"]]["values"]
        roles = "　".join(f"{original(k)} · {v}" for k, v in w["roles"].items())
        extra = ""
        if w["eur_per_gbp"] is not None:
            extra = f"<p>英欧对照 · 每英镑可兑欧元变动 {w['eur_per_gbp']:+.3f}%。</p>"
        if w["supplement"]:
            quotes = "、".join(
                f"{k} {v:+.3f}%" if v is not None else f"{k} 缺数"
                for k, v in w["supplement"].items()
            )
            extra += f"<p>美元对补充币种变动（不计入九币中位数） · {quotes}</p>"
        parts.append(
            f'<details class="more"{" open" if not i else ""}><summary>'
            f"{w['start']} 至 {w['end']} · {_e(w['title'])}</summary>"
            f"<p>美元对九币变动中位数 {w['median']:+.3f}%，对欧元 {fx['EUR']:+.3f}%，"
            f"对日元 {fx['JPY']:+.3f}%。两年期收益率变动 {w['bp']:+g} 个基点。</p>"
            f"<p>其余八币的中位数 · 剔除欧元 {w['peers']['EUR']:+.3f}% · "
            f"剔除日元 {w['peers']['JPY']:+.3f}%</p>{extra}"
            f"<p>{roles}</p><p>{original(w['fx'])} · {original(w['ust'])}"
            f"{related_ideas(w)}</p></details>"
        )
    parts.append("</section>")
    return "".join(parts)


def render(issue: dict, history: list[dict], *, include_policy=True) -> str:
    """Render one immutable edition with optional links to earlier sibling files."""
    entries = {entry["id"]: entry for entry in issue["entries"]}
    policy = (
        _policy_section(policy_watch(issue), entries, issue["links"])
        if include_policy
        else ""
    )
    major = "".join(
        _feature(entries[ident], False) for ident in issue["major"] if ident in entries
    )
    signals = "".join(
        _feature(entries[ident], True) for ident in issue["signals"] if ident in entries
    )
    cards = [_hypothesis(link, entries) for link in issue["links"]]
    links = "".join(cards[:3])
    for card, link in zip(cards[3:], issue["links"][3:], strict=True):
        links += f'<details class="more"><summary>再看一条　{_e(link["title"])}</summary>{card}</details>'
    archive = "".join(_archive_entry(entry) for entry in entries.values())
    tracking = _tracking(issue["tracking"])
    stamp, made = _e(issue["stamp"]), _e(issue["made"])
    date_number, date_text = _stamp(issue["stamp"])
    sources = issue["sources"]
    available = sum(source["status"] == "正常" for source in sources)
    incomplete = [source["name"] for source in sources if source["status"] != "正常"]
    coverage = (
        f'<p class="coverage-alert">{_e("、".join(incomplete))}有缺口</p>'
        if incomplete
        else ""
    )
    status = _e(issue["status"])
    if issue["baseline"]:
        status = f"首期基线 · {status}" if "首期" not in status else status
    edition = f"{issue.get('edition', '')}.html"
    snapshot = next(
        (
            record["file"]
            for record in history
            if _ARCHIVE_FILE.fullmatch(record["file"])
            and (record["label"] == issue["stamp"] or record["file"] == edition)
        ),
        "",
    )
    data = json.dumps(issue, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>每日宏观观察 · {stamp}</title>
<style>{_STYLE}</style>
</head>
<body>
<a href="#content" class="skip">跳到正文</a>
<div class="paper" id="top" data-snapshot="{_e(snapshot)}">
  <header>
    <div class="topline">
      <span class="brand"><i aria-hidden="true"></i>MacroPulse</span>
      <div class="edition-tools">
        {_archive(history, issue["stamp"])}
        <button type="button" id="download" hidden>下载本期 <span aria-hidden="true">↓</span></button>
      </div>
    </div>
    <div class="masthead">
      <h1>每日宏观观察</h1>
      <div class="edition-date"><strong>{_e(date_number)}</strong><span>{_e(date_text)}</span></div>
    </div>
    <nav aria-label="本期导航" class="issue-nav">
      <div><a href="#hypotheses">关联与猜想</a>{'<a href="#policy-watch">政策观察</a>' if policy else ""}<a href="#major">重大变化</a>
      <a href="#signals">小信号</a><a href="#tracking">跟踪</a><a href="#library">全部资料</a></div>
      <span>上海时间截止 <time>{stamp}</time></span>
    </nav>
  </header>
  <main id="content">
    <section class="lead" aria-labelledby="lead-title">
      <div><h2 id="lead-title">本期要点</h2><p class="standfirst">{_e(issue["lead"])}</p></div>
      <aside class="edition-status" aria-label="本期采集状态">
        <p class="status">{status}</p>
        <dl class="counts">
          <div><dt>新增</dt><dd>{_e(issue["new_count"])}</dd></div>
          <div><dt>修订</dt><dd>{_e(issue["revised_count"])}</dd></div>
          <div><dt>来源正常</dt><dd>{available}<small>/{len(sources)}</small></dd></div>
        </dl>
        {coverage}
        <a href="#coverage">来源明细 <span aria-hidden="true">↓</span></a>
      </aside>
    </section>

    <section id="hypotheses" aria-labelledby="hypotheses-title">
      {_section("hypotheses", "关联与猜想", f"{len(issue['links'])} 个可核对的问题" if links else "")}
      {links or '<p class="empty">本期没有足够证据提出新的关联猜想。</p>'}
    </section>

    {policy}
    <div class="news-grid">
      <section id="major" aria-labelledby="major-title">
        {_section("major", "重大变化")}
        {major or '<p class="empty">本期没有入选的重大变化。</p>'}
      </section>
      <section id="signals" aria-labelledby="signals-title">
        {_section("signals", "值得早看一眼")}
        {signals or '<p class="empty">本期没有达到观察条件的小信号。</p>'}
      </section>
    </div>

    <section id="tracking" aria-labelledby="tracking-title">
      {_section("tracking", "跟踪")}
      <div class="tracking-grid">
        <div><h3>后续要核对的事</h3>
          {'<ul class="tracking-items">' + tracking + "</ul>" if tracking else '<p class="empty">本期没有到期的复查事项。</p>'}
        </div>
        <div class="pins-panel" hidden><h3>我的跟踪</h3>
          <p class="empty" id="pin-empty">从猜想或资料加入跟踪。</p>
          <ul id="pins"></ul>
          <p id="pin-storage" class="fine" hidden>此浏览器限制本地保存，跟踪仅在当前页面有效。</p>
          <p id="pin-status" class="visually-hidden" role="status"></p>
        </div>
      </div>
    </section>

    <section id="library" aria-labelledby="library-title">
      {_section("library", "全部资料")}
      {_filters(list(entries.values()))}
      <div id="records">{archive}</div>
    </section>

    <section id="coverage" aria-labelledby="coverage-title">
      {_section("coverage", "来源与覆盖")}
      {_source_list(sources)}
    </section>
  </main>
  <footer class="paper-footer"><span>上海时间 · {made} 完成</span><a href="#top">回到刊头 ↑</a></footer>
</div>
<script type="application/json" id="issue-data">{data}</script>
<script>{_SCRIPT}</script>
</body>
</html>
"""


_STYLE = """
:root {
  color-scheme: light;
  --paper: #f8f5eb;
  --ink: #212820;
  --muted: #5c6255;
  --rust: #9b3626;
  --olive: #506547;
  --rule: #cec9b8;
  --wash: #f0ecdf;
  --serif: "Songti SC", "Noto Serif CJK SC", "Source Han Serif SC", STSong, SimSun, Georgia, serif;
  --sans: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif;
}
*, *::before, *::after { box-sizing: border-box }
html { scroll-padding-top: 20px }
body {
  margin: 0; color: var(--ink); background: var(--paper);
  font: 16px/1.7 var(--sans); overflow-wrap: anywhere;
  border-top: 5px solid var(--ink);
}
a { color: var(--rust); text-underline-offset: .2em; text-decoration-thickness: 1px }
a:hover { text-decoration-thickness: 2px }
:focus-visible { outline: 2px solid var(--rust); outline-offset: 4px }
button, input, select { font: inherit; color: inherit }
button { cursor: pointer }
button[hidden], [hidden] { display: none !important }
h1, h2, h3, h4, p, ul, dl, dd, figure { margin: 0 }
h1, h2, h3 { font-family: var(--serif); line-height: 1.3 }
ul { padding: 0; list-style: none }
.paper { width: min(100% - 96px, 1176px); margin-inline: auto }
.skip {
  position: absolute; z-index: 5; left: 12px; top: 12px;
  transform: translateY(-160%); padding: 8px 12px; background: var(--paper)
}
.skip:focus { transform: none }
.visually-hidden { position: absolute; clip-path: inset(50%); width: 1px; height: 1px; overflow: hidden }
.topline, .edition-tools, .masthead, .issue-nav, .issue-nav div, .paper-footer {
  display: flex; align-items: center
}
.topline { justify-content: space-between; border-bottom: 1px solid var(--rule); min-height: 51px }
.brand { display: inline-flex; align-items: center; gap: 9px; font: 700 20px Georgia, serif; letter-spacing: -.035em }
.brand i { display: inline-block; width: 10px; height: 10px; background: var(--rust); transform: rotate(45deg) }
.edition-tools { gap: 20px; font-size: 13px; color: var(--muted) }
.edition-tools button, .filter-status button, .pin-remove {
  border: 0; background: none; padding: 6px 0; color: var(--rust)
}
.editions { position: relative }
.editions summary { list-style: none; cursor: pointer; padding: 6px 0 }
.editions summary::-webkit-details-marker, .record summary::-webkit-details-marker { display: none }
.edition-menu {
  position: absolute; z-index: 3; right: -8px; top: calc(100% + 5px);
  min-width: 210px; max-width: calc(100vw - 40px); padding: 12px 16px;
  border: 1px solid var(--rule); background: var(--paper); box-shadow: 0 8px 22px #21282018;
  max-height: 300px; overflow: auto; white-space: normal;
}
.edition-menu a { display: block; padding: 6px 0 }
.edition-menu ul { border-top: 1px solid var(--rule) }
.edition-menu a[aria-current="page"] { color: var(--ink); font-weight: 700 }
.masthead { min-height: 156px; justify-content: space-between; gap: 20px; padding: 22px 0 24px }
.masthead h1 { font-size: clamp(40px, 7vw, 94px); letter-spacing: -.065em; line-height: 1.08; font-weight: 900 }
.edition-date { text-align: right; flex-shrink: 0; color: var(--rust); font-variant-numeric: tabular-nums }
.edition-date strong { display: block; font: 500 clamp(42px, 5vw, 68px)/.98 Georgia, serif; letter-spacing: -.055em }
.edition-date span { display: block; margin-top: 8px; color: var(--muted); font-size: 13px; letter-spacing: .03em }
.issue-nav { border-top: 3px double var(--ink); border-bottom: 1px solid var(--ink); justify-content: space-between; gap: 4px 14px; padding: 9px 0 }
.issue-nav div { flex-wrap: wrap; gap: 0 24px }
.issue-nav a { color: var(--ink); padding-block: 4px; font-size: 14px; font-weight: 650; text-decoration: none }
.issue-nav a:hover { color: var(--rust); text-decoration: underline }
.issue-nav > span { font-size: 12px; color: var(--muted); white-space: nowrap; font-variant-numeric: tabular-nums }
.lead { display: grid; grid-template-columns: minmax(0, 2.6fr) minmax(250px, 1fr); gap: clamp(20px, 4vw, 62px); padding: 35px 0 43px; align-items: start }
.lead h2 { font: 750 13px/1.4 var(--sans); color: var(--rust); margin-bottom: 12px; letter-spacing: .12em }
.standfirst { font: 650 clamp(20px, 2.4vw, 30px)/1.58 var(--serif); text-wrap: pretty }
.edition-status { border-left: 1px solid var(--rule); padding: 1px 0 1px 23px }
.status { color: var(--muted); font-size: 13px; font-weight: 700 }
.counts { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); margin: 11px 0 8px; gap: 12px }
.counts dt { color: var(--muted); font-size: 12px }
.counts dd { font: 500 29px/1.2 Georgia, serif; font-variant-numeric: tabular-nums }
.counts dd small { font: 400 13px var(--sans); color: var(--muted); padding-left: 3px }
.coverage-alert { color: var(--rust); font-size: 12px; line-height: 1.55; margin: 6px 0 }
.edition-status a { font-size: 12px }
section:not(.lead) { margin-block-end: 48px }
.section-heading {
  display: flex; justify-content: space-between; align-items: baseline; gap: 8px 16px;
  border-top: 2px solid var(--ink); padding-top: 12px; margin-bottom: 17px;
}
.section-heading h2 { font-size: clamp(25px, 3vw, 34px); letter-spacing: -.045em }
.section-heading > span { color: var(--muted); font-size: 13px; text-align: right }
.more summary { cursor: pointer; padding: 14px; background: var(--wash); color: var(--rust); font-weight: 650 }
.hypothesis { border: 1px solid var(--rule); border-top: 4px solid var(--rust); background: #f4f0e4; margin-bottom: 19px }
.hypothesis-head {
  display: flex; justify-content: space-between; align-items: start; gap: 12px 28px;
  padding: 21px clamp(16px, 3vw, 34px) 17px; border-bottom: 1px solid var(--rule)
}
.hypothesis-head h3 { font-size: clamp(25px, 3.65vw, 44px); letter-spacing: -.038em; text-wrap: pretty }
.condition {
  display: inline-block; color: var(--rust); font-size: 12px; font-weight: 750;
  border-left: 2px solid currentColor; padding-left: 7px; line-height: 1.35;
}
.hypothesis-head .condition { margin-bottom: 8px }
.relation { margin-top: 10px; font-size: 13px; color: var(--muted) }
.hypothesis-grid { display: grid; grid-template-columns: minmax(0, .9fr) minmax(0, 1.2fr) }
.evidence, .interpretation { padding: 21px clamp(16px, 3vw, 34px) 24px }
.evidence { border-right: 1px solid var(--rule) }
.evidence h4, .interpretation h4 { margin-bottom: 7px; font-size: 14px; color: var(--rust); font-weight: 750 }
.evidence li + li { margin-top: 13px; padding-top: 12px; border-top: 1px dashed var(--rule) }
.evidence .entry-jump { color: var(--ink); font-weight: 700; text-decoration-color: var(--rule) }
.evidence li > p:not(.meta) { margin-top: 4px; color: var(--muted); font-size: 14px }
.source-links { display: flex; flex-wrap: wrap; gap: 1px 15px; margin-top: 10px; font-size: 13px; font-weight: 580 }
.interpretation { background: #fdfaf2; display: grid; gap: 17px; align-content: start }
.interpretation p { line-height: 1.7 }
.alternative { border-top: 1px solid var(--rule); padding-top: 13px }
.tests { display: grid; grid-template-columns: 1fr 1fr; gap: 8px }
.tests > div { padding: 12px; background: #e9eee3; font-size: 14px }
.tests > div + div { background: #f3e7db }
.tests h4 { color: var(--olive) }
.tests > div + div h4 { color: var(--rust) }
.update { display: grid; grid-template-columns: 1fr 1fr; gap: 10px 24px; padding: 12px clamp(16px, 3vw, 34px); border-top: 1px solid var(--rule); font-size: 13px }
.update dt { font-weight: 750; color: var(--rust); margin-bottom: 2px }
.update dd { color: var(--muted) }
.pin {
  border: 1px solid #bcae98; border-radius: 2px; background: transparent;
  color: var(--rust); font-size: 13px; font-weight: 720; white-space: nowrap; padding: 5px 10px
}
.pin:hover, .pin[aria-pressed="true"] { background: var(--wash); border-color: var(--rust) }
.news-grid, .tracking-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 22px clamp(22px, 5vw, 58px) }
.feature + .feature { border-top: 1px solid var(--rule); margin-top: 22px; padding-top: 19px }
.meta { font-size: 12px; color: var(--muted); font-variant-numeric: tabular-nums }
.meta span { margin-inline: 2px }
.feature h3 { margin: 5px 0 9px; font-size: clamp(22px, 2.3vw, 28px); letter-spacing: -.025em }
.actions { display: flex; justify-content: space-between; align-items: center; gap: 8px 14px; margin-top: 14px; font-size: 13px }
.fact { margin-bottom: 13px }
.observations { display: grid; gap: 8px; border-left: 2px solid var(--rule); padding-left: 12px; margin-top: 12px; font-size: 14px }
.observations dt { font-weight: 750; color: var(--rust) }
.observations dd { color: var(--muted) }
.figure { background: var(--wash); padding: 13px 16px; margin: 13px 0; }
.figure figcaption { font-weight: 750; font-size: 13px; margin-bottom: 6px }
.bar-label { display: flex; justify-content: space-between; gap: 8px; color: var(--muted); font-size: 13px }
.bar-label b { color: var(--ink); font-variant-numeric: tabular-nums }
.bar-track { background: #e3dece; height: 5px; margin-block: 3px 8px; }
.bar-fill { width: var(--width); height: 100%; background: var(--olive) }
.bar-track:nth-of-type(4n) .bar-fill { background: var(--rust) }
.figure svg { display: block; width: 100%; height: auto }
.chart-note { display: flex; justify-content: space-between; gap: 8px; color: var(--muted); font-size: 12px }
.tracking-grid h3 { font-size: 22px; margin-bottom: 10px }
.tracking-items li { padding: 11px 0 12px; border-top: 1px solid var(--rule); font-size: 14px }
.tracking-items h3 { font-size: 18px; margin: 3px 0 4px }
.pins-panel { background: var(--wash); padding: 15px 19px; align-self: start; border-top: 2px solid var(--rust) }
#pins li { display: flex; justify-content: space-between; gap: 12px; border-top: 1px solid var(--rule); align-items: baseline; padding: 6px 0; font-size: 14px }
#pins .pin-remove { flex: 0 0 auto; font-size: 12px }
#pins li small { display: block; color: var(--muted) }
.empty, .fine { color: var(--muted); font-size: 14px }
.fine { font-size: 12px; margin-top: 8px }
.filters { display: grid; grid-template-columns: minmax(150px, 2fr) repeat(4, minmax(92px, 1fr)); gap: 10px; }
.filters label { display: block; color: var(--muted); font-size: 12px; font-weight: 700 }
.filters input, .filters select { display: block; width: 100%; min-height: 40px; margin-top: 4px; padding: 6px 8px; border: 1px solid #aaa594; background: #fdfaf2; border-radius: 2px; color: var(--ink); font-size: 14px }
.filter-status { display: flex; justify-content: space-between; align-items: center; color: var(--muted); padding: 8px 0; min-height: 42px; font-size: 13px }
.record { border-top: 1px solid var(--rule) }
.record:last-child { border-bottom: 1px solid var(--rule) }
.record summary { display: grid; position: relative; gap: 1px; padding: 12px 36px 12px 0; list-style: none; cursor: pointer }
.record summary::after { content: "＋"; position: absolute; right: 8px; top: 22px; color: var(--rust) }
.record[open] summary::after { content: "−" }
.record-title { font-size: 16px; font-weight: 700 }
.record[open] summary, .record:target summary { color: var(--rust) }
.record-body { border-left: 2px solid var(--rule); margin: 0 0 13px 0; padding: 4px clamp(12px, 2.3vw, 22px) 14px; max-width: 820px; }
.record-body .pin { margin-top: 11px }
.record-warning { color: var(--rust); font-size: 13px; margin-bottom: 6px }
.dates { margin-top: 13px; font-size: 12px; color: var(--muted) }
.dates div { display: flex; flex-wrap: wrap; gap: 0 10px }
.dates dt { font-weight: 650 }
.metrics { border-collapse: collapse; width: 100%; margin-top: 10px; font-size: 13px; font-variant-numeric: tabular-nums }
.metrics caption { text-align: left; font-weight: 750; padding: 5px 0 }
.metrics tr { border-top: 1px solid var(--rule) }
.metrics th, .metrics td { padding: 4px 0; }
.metrics th { text-align: left; font-weight: 500 }
.metrics td { text-align: right }
.source-row { display: grid; grid-template-columns: 1.2fr auto auto 2fr; gap: 4px 19px; padding: 9px 0; border-bottom: 1px solid var(--rule); align-items: baseline; font-size: 14px }
.source-row small { color: var(--muted) }
.source-issue > span:nth-child(2) { color: var(--rust); font-weight: 750 }
.paper-footer { border-top: 3px double var(--ink); justify-content: space-between; gap: 12px; padding: 14px 0 32px; color: var(--muted); font-size: 12px }
@media (max-width: 850px) {
  .paper { width: calc(100% - 48px) }
  .issue-nav { align-items: start; flex-direction: column }
  .issue-nav > span { padding-block: 2px }
  .lead { grid-template-columns: minmax(0, 1.5fr) minmax(190px, 1fr) }
  .hypothesis-grid { grid-template-columns: minmax(0, .9fr) minmax(0, 1.1fr) }
}
@media (max-width: 620px) {
  .paper { width: calc(100% - 32px) }
  .masthead { min-height: 95px; gap: 9px; padding: 18px 0 }
  .masthead h1 { font-size: clamp(26px, 8vw, 48px) }
  .edition-date strong { font-size: clamp(30px, 7.5vw, 42px) }
  .edition-date span { font-size: 10px; margin-top: 3px }
  .issue-nav div { gap: 0 12px }
  .issue-nav a { font-size: 12px; padding-block: 5px }
  .lead, .hypothesis-grid, .news-grid, .tracking-grid { grid-template-columns: 1fr }
  .lead { padding: 24px 0 32px; gap: 17px }
  .edition-status { padding-left: 12px }
  .counts { max-width: 285px; margin: 8px 0 4px }
  .counts dd { font-size: 25px }
  section:not(.lead) { margin-bottom: 33px }
  .news-grid { gap: 0 }
  .evidence { border-right: 0; border-bottom: 1px solid var(--rule) }
  .hypothesis-head { padding-block: 15px 13px }
  .hypothesis-head h3 { font-size: 27px }
  .update { grid-template-columns: 1fr }
  .filters { grid-template-columns: 1fr 1fr }
  .search { grid-column: span 2 }
  .source-row { grid-template-columns: 1fr auto auto; gap: 2px 13px }
  .source-row small { grid-column: span 3 }
}
@media (max-width: 365px) {
  .hypothesis-head { flex-wrap: wrap }
  .tests { grid-template-columns: 1fr }
}
@media print {
  body { border-top: 0 }
  .paper { width: 100% }
  .masthead { min-height: initial }
  .masthead h1 { font-size: 52px }
  .edition-tools, .issue-nav, .filters, .pin, .pins-panel, .actions, .skip { display: none !important }
  .paper-footer a { display: none }
  .feature, .interpretation-row, .tests, .source-row { break-inside: avoid }
  .hypothesis { background: none }
  a { color: var(--ink) }
}
"""

_SCRIPT = r"""
(() => {
  const issueData = document.getElementById('issue-data').textContent;
  const download = document.getElementById('download');
  download.hidden = false;
  download.addEventListener('click', () => {
    const stamp = JSON.parse(issueData).stamp;
    const date = /^\d{4}-\d{2}-\d{2}/.exec(stamp)?.[0] || 'issue';
    const url = URL.createObjectURL(new Blob([issueData], {type: 'application/json'}));
    const link = document.createElement('a');
    link.href = url;
    link.download = 'macropulse-daily-' + date + '.json';
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  const search = document.getElementById('search');
  const selects = [...document.querySelectorAll('[data-filter]')];
  const records = [...document.querySelectorAll('[data-entry]')];
  const indexed = records.map(record => [record, record.textContent.toLocaleLowerCase()]);
  const count = document.getElementById('result-count');
  const clear = document.getElementById('clear-filters');
  document.querySelector('.filters').hidden = false;
  function filter() {
    const query = search.value.trim().toLocaleLowerCase();
    let shown = 0;
    for (const [record, text] of indexed) {
      const matches = selects.every(select => {
        return !select.value || record.dataset[select.dataset.filter] === select.value;
      });
      record.hidden = !matches || !text.includes(query);
      if (!record.hidden) shown++;
    }
    count.textContent = shown ? shown + ' 条资料' : '没有符合条件的资料';
    clear.hidden = !query && selects.every(select => !select.value);
  }
  function resetFilters() {
    search.value = '';
    for (const select of selects) select.value = '';
    filter();
  }
  search.addEventListener('input', filter);
  for (const select of selects) select.addEventListener('change', filter);
  clear.addEventListener('click', () => {
    resetFilters();
    search.focus();
  });

  function revealAnchor(moveFocus) {
    const anchor = document.getElementById(location.hash.slice(1));
    if (!anchor) return;
    const more = anchor.closest("details.more");
    if (more) more.open = true;
    if (anchor.matches('[data-entry]')) {
      if (anchor.hidden) resetFilters();
      anchor.open = true;
      if (moveFocus) anchor.querySelector('summary').focus({preventScroll: true});
    } else if (moveFocus && anchor.classList.contains('hypothesis')) {
      anchor.focus({preventScroll: true});
    }
    if (moveFocus) anchor.scrollIntoView({block: 'start'});
  }
  window.addEventListener('hashchange', () => revealAnchor(true));
  document.addEventListener('click', event => {
    const link = event.target.closest('a[href^="#"]');
    if (link?.hash && link.hash === location.hash) revealAnchor(true);
  });
  if (location.hash) requestAnimationFrame(() => revealAnchor(true));

  const storageKey = 'macropulse.daily.pins.v1';
  const snapshot = document.getElementById('top').dataset.snapshot;
  const archiveFile = /^\d{4}-\d{2}-\d{2}(?:-[A-Za-z0-9_-]+)?\.html$/;
  const jumpId = /^(e|h)-[0-9a-f]+$/;
  const buttons = [...document.querySelectorAll('[data-pin]')];
  const pinned = new Map();
  const pinList = document.getElementById('pins');
  const pinEmpty = document.getElementById('pin-empty');
  const pinStorage = document.getElementById('pin-storage');
  const announce = document.getElementById('pin-status');
  function readPins(value) {
    const items = JSON.parse(value || '[]');
    if (!Array.isArray(items)) return;
    pinned.clear();
    for (const item of items) {
      if (item && typeof item.key === 'string' && typeof item.title === 'string') {
        pinned.set(item.key, item);
      }
    }
  }
  try {
    readPins(localStorage.getItem(storageKey));
  } catch {
    pinStorage.hidden = false;
  }
  function savePins() {
    try {
      localStorage.setItem(storageKey, JSON.stringify(Array.from(pinned.values())));
    } catch {
      pinStorage.hidden = false;
    }
  }
  function togglePin(key, title, jump) {
    if (pinned.has(key)) {
      pinned.delete(key);
      announce.textContent = '已移除跟踪 · ' + title;
    } else {
      pinned.set(key, {key, title, snapshot, jump});
      announce.textContent = '已加入跟踪 · ' + title;
    }
    savePins();
    showPins();
  }
  function showPins() {
    pinList.replaceChildren();
    pinEmpty.hidden = pinned.size > 0;
    for (const button of buttons) {
      const active = pinned.has(button.dataset.pin);
      button.setAttribute('aria-pressed', String(active));
      button.textContent = active ? '✓ 已跟踪' : '＋ 跟踪';
      button.setAttribute('aria-label', (active ? '取消跟踪 · ' : '跟踪 · ') + button.dataset.title);
    }
    for (const [key, saved] of pinned) {
      const matching = buttons.find(button => button.dataset.pin === key);
      const title = matching?.dataset.title || saved.title;
      const archived = snapshot && archiveFile.test(saved.snapshot) && jumpId.test(saved.jump);
      const row = document.createElement('li');
      const label = document.createElement('div');
      const link = document.createElement(matching || archived ? 'a' : 'span');
      link.textContent = title;
      label.append(link);
      if (matching) {
        link.href = '#' + matching.dataset.jump;
      } else {
        if (archived) link.href = saved.snapshot + '#' + saved.jump;
        const hint = document.createElement('small');
        hint.textContent = archived ? '本期未收录 · 可回看原期' : '本期未收录';
        label.append(hint);
      }
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'pin-remove';
      remove.textContent = '移除';
      remove.setAttribute('aria-label', '移除跟踪 · ' + title);
      remove.addEventListener('click', () => {
        const index = Array.from(pinList.children).indexOf(row);
        togglePin(key, title);
        const nextButton = pinList.children[index]?.querySelector('button');
        const previousButton = pinList.lastElementChild?.querySelector('button');
        (nextButton || previousButton || matching)?.focus();
      });
      row.append(label, remove);
      pinList.append(row);
    }
  }
  for (const button of buttons) {
    button.hidden = false;
    button.addEventListener('click', () => {
      togglePin(button.dataset.pin, button.dataset.title, button.dataset.jump);
    });
  }
  document.querySelector('.pins-panel').hidden = false;
  window.addEventListener('storage', event => {
    if (event.key === storageKey || event.key === null) {
      try {
        readPins(event.newValue);
        showPins();
      } catch {
        pinStorage.hidden = false;
      }
    }
  });
  showPins();
})();
"""
