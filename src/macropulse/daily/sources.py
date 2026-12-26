"""Official international releases and calculated daily indicators."""

import hashlib
import json
import math
import re
from calendar import monthrange
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

import httpx

from . import china

SOURCES = {
    "ndrc": "国家发展改革委",
    "usdebt": "美国财政部 · 国债发行",
    "fed": "美联储",
    "ecb": "欧洲央行",
    "boj": "日本银行",
    "boe": "英格兰银行",
    "bis": "国际清算银行",
    "nyfed": "纽约联储",
    "bls": "美国劳工统计局",
}

RSS = {
    "fed": "https://www.federalreserve.gov/feeds/press_all.xml",
    "ecb": "https://www.ecb.europa.eu/rss/press.html",
    "boj": "https://www.boj.or.jp/en/rss/whatsnew.xml",
    "bis": "https://www.bis.org/doclist/cbspeeches.rss",
}
REGIONS = {
    "ndrc": "中国",
    "usdebt": "美国",
    "fed": "美国",
    "ecb": "欧元区",
    "boj": "日本",
    "boe": "英国",
    "bis": "全球",
    "nyfed": "美国",
    "bls": "美国",
}
NEW_YORK = ZoneInfo("America/New_York")
LOCAL_ZONE = {
    "fed": NEW_YORK,
    "ecb": ZoneInfo("Europe/Berlin"),
    "boj": ZoneInfo("Asia/Tokyo"),
    "boe": ZoneInfo("Europe/London"),
}
BOE_INDEX = "https://www.bankofengland.co.uk/monetary-policy"
DEBT_INDEX = "https://home.treasury.gov/policy-issues/financing-the-government/quarterly-refunding/most-recent-quarterly-refunding-documents"
LOOKBACK = timedelta(days=40)
SOFR_API = "https://markets.newyorkfed.org/api/rates/secured/sofr/last/90.json"
SOFR_REF = "https://www.newyorkfed.org/markets/reference-rates/sofr"
BLS_API = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
TEMP_SERIES = "CES6056132001"
TOTAL_SERIES = "CES0000000001"
Fetcher = Callable[[str], bytes]


def _entry(
    key,
    identity,
    day,
    topic,
    title,
    fact,
    why,
    caveat,
    next_step,
    urls,
    *,
    published="",
    kind="library",
    metric="",
    values=None,
    trend=None,
    **extra,
):
    return {
        "id": f"{key}:{identity}",
        "source": key,
        "org": SOURCES[key],
        "region": REGIONS[key],
        "topic": topic,
        "day": day.isoformat(),
        "published": published,
        "title": title,
        "fact": fact,
        "why": why,
        "caveat": caveat,
        "next": next_step,
        "urls": urls,
        "kind": kind,
        "metric": metric,
        "values": values or {},
        "trend": trend or [],
        **extra,
    }


def _clean(value):
    return " ".join(value.split())


def _number(value):
    if isinstance(value, bool):
        raise TypeError("expected a number")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("expected a finite number")
    return number


def _official_url(key, href):
    parsed = urlsplit(urljoin(RSS[key], href))
    if parsed.netloc != urlsplit(RSS[key]).netloc or parsed.scheme not in {
        "https",
        "http",
    }:
        return ""
    return urlunsplit(
        ("https", parsed.netloc, re.sub(r"/+", "/", parsed.path), parsed.query, "")
    )


@dataclass(frozen=True)
class Release:
    title: str
    url: str
    day: date
    published: str
    known_by: datetime


def _releases(key, raw, cutoff):
    root = ElementTree.fromstring(raw)
    if root.tag.rsplit("}", 1)[-1] not in {"rss", "RDF"}:
        raise ValueError("发布源格式无效")
    releases = {}
    for item in root.findall(".//{*}item"):
        title = _clean(item.findtext("{*}title", ""))
        href = item.findtext("{*}link", "").strip()
        stamp = item.findtext("{*}pubDate", "") or item.findtext("{*}date", "")
        if not title or not href or not stamp:
            continue
        try:
            url = _official_url(key, href)
            if key == "bis":
                # RDF uses midnight timestamps for dates of republication.
                day = date.fromisoformat(stamp[:10])
                published = day.isoformat()
                known_by = datetime.combine(day + timedelta(days=1), time(), UTC)
            else:
                known_by = parsedate_to_datetime(stamp)
                if known_by is None or known_by.utcoffset() is None:
                    continue
                known_by = known_by.astimezone(LOCAL_ZONE[key])
                day = known_by.date()
                published = known_by.isoformat()
        except (ValueError, TypeError, OverflowError):
            continue
        if url and cutoff - LOOKBACK <= known_by <= cutoff:
            identity = url, day
            release = Release(title, url, day, published, known_by)
            if identity not in releases or known_by < releases[identity].known_by:
                releases[identity] = release
    return sorted(
        releases.values(), key=lambda item: (item.known_by, item.url), reverse=True
    )


class _Detail(HTMLParser):
    """Read HTML paragraphs and tables without retaining tags or attributes."""

    def __init__(self, raw):
        super().__init__()
        self.paragraphs = []
        self.tables = []
        self._paragraph = None
        self._table = None
        self._row = None
        self._cell = None
        self.feed(raw.decode("utf-8-sig", errors="replace"))
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "p":
            self._paragraph = []
        elif tag == "table":
            self._table = []
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in {"th", "td"} and self._row is not None:
            self._cell = []

    def handle_data(self, data):
        if self._paragraph is not None:
            self._paragraph.append(data)
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag):
        if tag == "p" and self._paragraph is not None:
            self.paragraphs.append(_clean("".join(self._paragraph)))
            self._paragraph = None
        elif tag in {"th", "td"} and self._cell is not None:
            self._row.append(_clean("".join(self._cell)))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self._table.append(self._row)
            self._row = None
        elif tag == "table" and self._table is not None:
            self.tables.append(self._table)
            self._table = None


def _wage_values(raw, year):
    for table in _Detail(raw).tables:
        header = next(
            (
                [text.lower() for text in row]
                for row in table
                if "headline indicator" in [text.lower() for text in row]
            ),
            None,
        )
        if header is None:
            continue
        columns = {
            "headline": "headline indicator",
            "raw": "with unsmoothed one-off payments",
            "coverage": "share of employees",
        }
        try:
            indices = {label: header.index(text) for label, text in columns.items()}
            values = {}
            for offset, suffix in enumerate(("now", "next")):
                annual = next(
                    row for row in table if row and row[0] == str(year + offset)
                )
                values[f"year_{suffix}"] = year + offset
                for label, index in indices.items():
                    values[f"{label}_{suffix}"] = _number(
                        annual[index].removesuffix("%")
                    )
        except (StopIteration, IndexError, TypeError, ValueError):
            continue
        if all(0 <= values[f"coverage_{suffix}"] <= 100 for suffix in ("now", "next")):
            return values
    raise ValueError("欧洲央行工资表未核实本年和次年可比数值")


def _identity(release, topic):
    handle = hashlib.sha256(release.url.encode()).hexdigest()[:12]
    return f"{topic}:{release.day}:{handle}"


def _wages(release, get):
    identity = f"wages:{release.day}"
    title = "欧元区已签工资协议跟踪"
    why = "比较平摊与未平摊的一次性支付，区分工资协议变化与统计处理。"
    caveat = "只覆盖部分参与国雇员及已签协议，次年覆盖仍会变动。"
    next_step = "对照下一批工资协议、覆盖率和欧洲央行实际协商工资数据。"
    try:
        values = _wage_values(get(release.url), release.day.year)
    except (OSError, ValueError, httpx.HTTPError):
        return _entry(
            "ecb",
            identity,
            release.day,
            "工资",
            title,
            "欧洲央行发布工资跟踪更新，本期年度数值待核实。",
            why,
            caveat,
            next_step,
            [release.url],
            published=release.published,
            warning="工资跟踪明细无可比年度数据或访问失败",
        )

    def describe(suffix):
        return (
            f"{values[f'year_{suffix}']}年平摊口径为{values[f'headline_{suffix}']:g}%，"
            f"未平摊为{values[f'raw_{suffix}']:g}%，覆盖率为{values[f'coverage_{suffix}']:g}%"
        )

    headline = values["headline_next"] - values["headline_now"]
    raw = values["raw_next"] - values["raw_now"]
    differs = (headline > 0) - (headline < 0) != (raw > 0) - (raw < 0)
    return _entry(
        "ecb",
        identity,
        release.day,
        "工资",
        title,
        f"{describe('now')}。{describe('next')}。",
        why,
        caveat,
        next_step,
        [release.url],
        published=release.published,
        kind="signal" if differs else "library",
        metric="wages",
        values=values,
        trend=[values["headline_now"], values["headline_next"]],
    )


def _mixed_number(value):
    if "/" not in value:
        return _number(value)
    whole, separator, fraction = value.rpartition("-")
    numerator, denominator = (fraction if separator else value).split("/")
    return (int(whole) if separator else 0) + int(numerator) / int(denominator)


def _rate_change(paragraph):
    move = re.search(
        r"(raise|increase|lower|reduce|cut)\b[^.]*?\bby (\d+(?:\.\d+|(?:-\d+)?/\d+)?)\s*(basis points?|percentage points?)",
        paragraph,
        re.IGNORECASE,
    )
    if move:
        amount = _mixed_number(move[2]) * (
            100 if move[3].lower().startswith("percentage") else 1
        )
        return amount if move[1].lower() in {"raise", "increase"} else -amount
    if re.search(
        r"maintain the target range|keep\b[^.]*\bunchanged|remain unchanged",
        paragraph,
        re.IGNORECASE,
    ):
        return 0
    return None


def _policy_detail(key, raw):
    values = {}
    effective = ""
    rate_text = ""
    rationale = ""
    fractions = {"¼": "1/4", "½": "1/2", "¾": "3/4"}
    for paragraph in _Detail(raw).paragraphs:
        if key == "fed":
            paragraph = re.sub(
                r"(\d)?([¼½¾])",
                lambda match: (
                    (f"{match[1]}-" if match[1] else "") + fractions[match[2]]
                ),
                paragraph,
            )
            paragraph = paragraph.translate(str.maketrans({"–": "-", "⁄": "/"}))
            bounds = re.search(
                r"target range for the federal funds rate[^.]*?\b(?:of|to|at) (\d[\d./-]*)\s+to\s+(\d[\d./-]*)\s*(?:percent|%)",
                paragraph,
                re.IGNORECASE,
            )
            if bounds:
                lower, upper = map(_mixed_number, bounds.groups())
                if lower <= upper:
                    values.update(lower=lower, upper=upper)
                    rate_text = f"联邦基金目标区间为{lower:g}%至{upper:g}%"
        else:
            text = paragraph.lower()
            if (
                "contain the pass-through from higher energy prices to broader inflation"
                in text
                and "impact on underlying inflation and wages has been limited so far"
                in text
            ):
                values["energy"] = 1
                rationale = "欧洲央行称加息旨在抑制能源涨价向更广泛物价传导，并称目前对基础通胀和工资的影响有限"
            label = r"(deposit facility|main refinancing operations|marginal lending facility)"
            number = r"([-+]?\d+(?:\.\d+)?)"
            rates = re.search(
                rf"{label}, (?:the )?{label},? and (?:the )?{label}\b[^.]*?\b(?:to|at) {number}\s*%,\s*{number}\s*%,? and {number}\s*%",
                paragraph,
                re.IGNORECASE,
            )
            if rates:
                by_name = {
                    name.lower(): _number(number)
                    for name, number in zip(
                        rates.groups()[:3], rates.groups()[3:], strict=True
                    )
                }
                if len(by_name) == 3:
                    rate = by_name["deposit facility"]
                    refi = by_name["main refinancing operations"]
                    lending = by_name["marginal lending facility"]
                    values.update(rate=rate, refinancing=refi, lending=lending)
                    rate_text = f"存款便利利率为{rate:g}%，主要再融资利率为{refi:g}%，边际贷款利率为{lending:g}%"
            date_text = re.search(
                r"with effect from (\d{1,2} [A-Za-z]+ \d{4})", paragraph, re.IGNORECASE
            )
            if date_text and rates:
                effective = (
                    datetime.strptime(date_text[1], "%d %B %Y").date().isoformat()
                )
        if (
            "target range for the federal funds rate" in paragraph.lower()
            or "key ecb interest rates" in paragraph.lower()
        ):
            change = _rate_change(paragraph)
            if change is not None:
                values["change"] = change
    action = ""
    if "change" in values:
        change = values["change"]
        action = (
            f"{'上调' if change > 0 else '下调'}{abs(change):g}个基点"
            if change
            else "维持政策利率"
        )
    parts = [
        part
        for part in (action, rate_text, f"自{effective}起生效" if effective else "")
        if part
    ]
    return (
        "。".join(part for part in ("，".join(parts), rationale) if part),
        values,
        effective,
    )


def _policy_match(key, release):
    title = release.title.lower()
    path = urlsplit(release.url).path
    if key == "fed":
        return "/pressreleases/monetary" in path and "issues fomc statement" in title
    if key == "ecb":
        return (
            "/press/pr/" in path
            and "ecb.mp" in path
            and title == "monetary policy decisions"
        )
    return (
        key == "boj"
        and "/mopo/mpmdeci/" in path
        and (
            title.startswith("change in the guideline for money market operations")
            or title == "statement on monetary policy"
        )
    )


def _policy(key, release, releases, get):
    related_patterns = {
        "fed": ("release economic projections",),
        "ecb": ("monetary policy statement (with q&a)",),
        "boj": (
            "(reference) change in the guideline",
            'amendment to "principal terms and conditions of complementary deposit facility"',
            "statement on monetary policy",
        ),
    }
    urls = [release.url] + [
        other.url
        for other in releases
        if other.day == release.day
        and other.url != release.url
        and any(pattern in other.title.lower() for pattern in related_patterns[key])
    ]
    titles = {
        "fed": "美联储利率决定",
        "ecb": "欧洲央行利率决定",
        "boj": "日本银行货币政策决定",
    }
    fact = {
        "fed": "美联储发布联邦公开市场委员会声明。",
        "ecb": "欧洲央行公布货币政策决定。",
        "boj": "日本银行发布货币市场操作方针的正式决定。",
    }[key]
    meta = {}
    values = {}
    if key != "boj":
        try:
            detail, values, effective = _policy_detail(key, get(release.url))
            if detail:
                fact = f"{SOURCES[key]}{detail}。"
            if ("lower" if key == "fed" else "rate") not in values:
                meta["warning"] = "利率决定明细未提取"
            if effective:
                meta["effective"] = effective
        except (OSError, ValueError, TypeError, ZeroDivisionError, httpx.HTTPError):
            meta["warning"] = "利率决定明细未核实"
    if not values:
        caveat = "执行利率、幅度和适用日期以原决定为准。"
    else:
        caveat = "实际融资利率也会受市场与流动性影响。"
    return _entry(
        key,
        f"policy:{release.day}",
        release.day,
        "货币政策",
        titles[key],
        fact,
        "政策利率与操作方针改变了观察短端融资和需求的基准。",
        caveat,
        "查看执行公告、随后几个交易日的利率及下一次会议声明。",
        urls,
        published=release.published,
        kind="major",
        metric="policy",
        values=values,
        **meta,
    )


def _boe(get, cutoff):
    """Use the dated MPC summary. A dissenting vote is never the decision."""
    today = cutoff.astimezone(LOCAL_ZONE["boe"]).date()
    index = get(BOE_INDEX).decode("utf-8-sig")
    releases = {}
    for path, body in re.findall(
        r'<a\b[^>]*\bhref="(/monetary-policy-summary-and-minutes/\d{4}/[a-z]+-\d{4})"[^>]*>(.*?)</a>',
        index,
        re.DOTALL,
    ):
        dated = re.search(r'<time\b[^>]*datetime="(\d{4}-\d{2}-\d{2})"', body)
        if not dated:
            raise ValueError("undated MPC decision")
        day = date.fromisoformat(dated[1])
        if day < today and releases.setdefault(day, path) != path:
            raise ValueError("multiple MPC releases")
    if not releases:
        raise ValueError("no completed MPC release date")
    day = max(releases)
    url = urljoin(BOE_INDEX, releases[day])
    raw = get(url)
    published = re.search(
        r"Published on\s+(\d{1,2}) ([A-Za-z]+) (\d{4})", raw.decode("utf-8-sig")
    )
    if (
        not published
        or datetime.strptime(" ".join(published.groups()), "%d %B %Y").date() != day
    ):
        raise ValueError("MPC publication dates disagree")
    # Read only the committee's own action, before discussion of minority votes.
    vote = re.compile(
        r"^At its meeting ending on [\w ]+, the Monetary Policy Committee \(MPC\) voted "
        r"(?:by a majority of \d+[–-]\d+ |unanimously )?to "
        r"(?:(maintain) Bank Rate at |(increase|raise|reduce|cut|lower) Bank Rate by "
        r"(\d+(?:\.\d+)?) percentage points?,? to )(\d+(?:\.\d+)?)%(?:\.|$)",
        re.IGNORECASE,
    )
    decisions = {m.groups() for p in _Detail(raw).paragraphs if (m := vote.match(p))}
    if len(decisions) != 1:
        raise ValueError("ambiguous MPC decision")
    hold, action, amount, level = decisions.pop()
    rate = _number(level)
    change = 0 if hold else round(_number(amount) * 100, 6)
    if not hold and action.lower() in {"reduce", "cut", "lower"}:
        change = -change
    move = (
        "维持不变"
        if hold
        else f"{'上调' if change > 0 else '下调'}{abs(change):g}个基点"
    )
    return [
        _entry(
            "boe",
            f"policy:{day}",
            day,
            "货币政策",
            "英格兰银行利率决定",
            f"英格兰银行公布的银行利率为{rate:g}%，较上次{move}。",
            "比较英国和欧元区短端利差，再核对英镑相对欧元的表现。",
            "决议公布日与会议结束日可能不同。市场还会提前反映预期。",
            "核对公告后完整交易日的英镑兑欧元汇率和英欧同期限收益率。",
            [url],
            published=day.isoformat(),
            publication_precision="date",
            kind="major",
            metric="policy",
            values={"rate": rate, "change": change},
        )
    ]


def _library(key, item):
    title = item.title.lower()
    note = ""
    if key == "bis":
        if not any(
            term in title
            for term in (
                "monetary policy",
                "financial stability",
                "yield",
                "supply shock",
            )
        ):
            return None
        topic = "央行讲话"
        note = "国际清算银行发布各国央行讲话索引，日期按转载计。"
        caveat = "讲话代表发言人观点，正式决定须查原发布机构。"
    elif key == "boj":
        if "tankan" in title and "summary and outline" in title:
            topic = "企业调查"
            note = "日本银行发布短观调查摘要。"
        elif "flow of funds accounts" in title:
            topic = "资金流量"
            note = "日本银行更新资金流量账户。"
        elif "corporate goods price index" in title:
            topic = "企业物价"
            note = "日本银行发布企业物价指数。"
        else:
            return None
        caveat = "索引确认发布，数据分项和修订以原文为准。"
    elif key == "fed":
        if "minutes of the federal open market committee" in title:
            topic = "政策纪要"
            note = "美联储公布议息会议纪要。"
        elif "final rules" in title and "regulatory capital framework" in title:
            topic = "银行资本"
            note = "美联储与其他机构发布银行资本监管框架修订的最终规则。"
        elif "invites comment" in title and "threshold" in title:
            topic = "监管征询"
            note = "美联储就调整多项银行监管中的固定金额门槛公开征询。"
        else:
            return None
        caveat = "具体适用范围、生效日期及修订幅度需核对原文。"
    else:
        return None
    return _entry(
        key,
        _identity(item, "release"),
        item.day,
        topic,
        item.title,
        note,
        "",
        caveat,
        "核对原文件的适用范围、数字或原始讲话日期。",
        [item.url],
        published=item.published,
    )


def _rss(key, get, cutoff):
    releases = _releases(key, get(RSS[key]), cutoff)
    entries = []
    policy_days = set()
    wage_found = False
    # Prefer the primary BOJ guideline when a statement and guideline coexist.
    order = sorted(
        releases,
        key=lambda item: not item.title.lower().startswith("change in the guideline"),
    )
    for release in order:
        if _policy_match(key, release):
            if release.day in policy_days:
                continue
            policy_days.add(release.day)
            entries.append(_policy(key, release, releases, get))
        elif (
            key == "ecb"
            and not wage_found
            and release.title.lower().startswith("ecb wage tracker")
            and "/press/pr/" in urlsplit(release.url).path
            and urlsplit(release.url).path.endswith(".en.html")
        ):
            wage_found = True
            entries.append(_wages(release, get))
        elif item := _library(key, release):
            entries.append(item)
    return entries


def _sofr(get, cutoff):
    local = cutoff.astimezone(NEW_YORK)
    data = json.loads(get(SOFR_API))
    rows = {}
    for row in data["refRates"]:
        if row.get("type") != "SOFR":
            continue
        day = date.fromisoformat(row["effectiveDate"])
        try:
            rate = _number(row["percentRate"])
            p99 = _number(row["percentPercentile99"])
            volume = _number(row["volumeInBillions"])
        except (KeyError, TypeError, ValueError):
            continue
        if p99 >= rate and volume > 0:
            rows[day] = rate, p99, volume
    if not rows:
        raise ValueError("纽约联储未返回可用的 SOFR 数据")

    days = sorted(rows)
    rates = []
    tails = []
    flags = []
    entries = []
    for index, day in enumerate(days):
        if index + 1 < len(days):
            next_day = days[index + 1]
        else:
            next_day = day + timedelta(days=1)
            while next_day.weekday() >= 5:
                next_day += timedelta(days=1)
        if datetime.combine(next_day, time(8), NEW_YORK) > local:
            break
        rate, p99, volume = rows[day]
        tail = round((p99 - rate) * 100, 6)
        change = round((rate - rates[-1]) * 100, 6) if rates else None
        threshold = sorted(tails[-60:])[53] if len(tails) >= 60 else None
        flagged = threshold is not None and tail > threshold and abs(change) <= 2
        rates.append(rate)
        tails.append(tail)
        flags.append(flagged)
        if local.date() - day > LOOKBACK:
            continue

        hits = sum(flags[-3:])
        values = {
            "rate": rate,
            "p99": p99,
            "tail": tail,
            "volume": volume,
            "hits": hits,
        }
        if change is not None:
            values["change"] = change
        if threshold is not None:
            values["threshold"] = threshold
        trend = tails[-12:]
        desc = f"SOFR 为{rate:g}%，第99百分位为{p99:g}%，相差{tail:g}个基点。成交额约{volume / 1000:g}万亿美元。"
        if threshold is None:
            why = "此前有效日不足60天，暂不计算高价端异常。"
        else:
            why = (
                f"此前60个有效日的第90百分位为{threshold:g}个基点。"
                f"最近3个有效日有{hits}次同时出现利差高于阈值及 SOFR 变动不超过2个基点。"
            )
        entries.append(
            _entry(
                "nyfed",
                day.isoformat(),
                day,
                "隔夜融资",
                "美国隔夜融资利率的高价端",
                desc,
                why,
                "日期为交易有效日。季末、月末、成交量变化也会推高高价端。",
                "观察未来三个有效日的高价端、成交量和 SOFR。",
                [SOFR_API, SOFR_REF],
                kind="signal" if flagged or hits >= 2 else "library",
                metric="sofr",
                values=values,
                trend=trend,
                period=day.isoformat(),
            )
        )
    return entries


def _bls_series(get, series_id, cutoff):
    data = json.loads(get(BLS_API + series_id))
    if data.get("status") != "REQUEST_SUCCEEDED":
        raise ValueError("美国劳工统计局接口没有返回成功状态")
    series = next(
        (item for item in data["Results"]["series"] if item["seriesID"] == series_id),
        None,
    )
    if not series:
        raise ValueError("美国劳工统计局未返回指定就业序列")
    months = {}
    for row in series["data"]:
        if not re.fullmatch(r"M(?:0[1-9]|1[0-2])", row["period"]):
            continue
        year, month = int(row["year"]), int(row["period"][1:])
        day = date(year, month, monthrange(year, month)[1])
        if day >= cutoff:
            continue
        try:
            level = _number(row["value"])
        except (ValueError, TypeError):
            continue
        if level > 0:
            provisional = any(
                note
                and (
                    note.get("code") == "P"
                    or "preliminary" in note.get("text", "").lower()
                )
                for note in row.get("footnotes", [])
            )
            months[year * 12 + month - 1] = day, level, provisional
    return months


def _jobs(get, cutoff):
    local_day = cutoff.astimezone(NEW_YORK).date()
    temp = _bls_series(get, TEMP_SERIES, local_day)
    total = _bls_series(get, TOTAL_SERIES, local_day)
    common = temp.keys() & total.keys()
    if not common:
        raise ValueError("两条就业序列没有可比月份")
    month = max(common)
    if not all(point in common for point in range(month - 3, month + 1)):
        raise ValueError("最新就业数据所需的近四个月不齐全")

    def compare(end):
        return (
            (temp[end][1] / temp[end - 3][1] - 1) * 100,
            (total[end][1] / total[end - 3][1] - 1) * 100,
        )

    temp3, total3 = compare(month)
    months = 0
    end = month
    while end in common and end - 3 in common:
        left, right = compare(end)
        if left * right >= 0:
            break
        months += 1
        end -= 1

    day = temp[month][0]
    period = day.isoformat()[:7]
    prelim = any(
        series[point][2] for series in (temp, total) for point in (month, month - 3)
    )
    freshness = "下列计算含初值。" if prelim else "下列计算含可能后续修订的数据。"
    warning = {}
    if max(temp) != max(total):
        warning["warning"] = "两条序列的最新月份不同，使用最近共同月份"
    return [
        _entry(
            "bls",
            f"jobs:{period}",
            day,
            "就业",
            "美国临时用工与非农就业",
            f"{period}季调临时就业服务较三个月前变动{temp3:+.2f}%，非农就业总量变动{total3:+.2f}%。{freshness}",
            f"按当前版本计算，两者近三个月变动方向已连续{months}个月背离。"
            if months
            else "两者最新三个月变动未出现方向背离。",
            "临时用工是非农总量的一个分项。当前接口只提供最新版本，历史点可能已被修订。",
            "下一期以当期新发布及本站此前留存的两个版本核对方向。",
            [BLS_API + TEMP_SERIES, BLS_API + TOTAL_SERIES, "https://www.bls.gov/ces/"],
            metric="jobs",
            provisional=prelim,
            period=period,
            values={
                "temp3": round(temp3, 6),
                "total3": round(total3, 6),
                "months": months,
                "temp": temp[month][1],
                "total": total[month][1],
                "temp_base": temp[month - 3][1],
                "total_base": total[month - 3][1],
            },
            **warning,
        )
    ]


def _refunding(get, cutoff):
    """The last three rows are plans. The earlier rows are actual auction sizes."""
    index = get(DEBT_INDEX).decode()
    paths = set(
        re.findall(
            r'<a\b[^>]*href=["\x27]?(?:https://home\.treasury\.gov)?(/news/press-releases/[a-z]+\d+)["\x27]?[^>]*>\s*Policy Statement:',
            index,
            re.IGNORECASE,
        )
    )
    if len(paths) != 1:
        raise ValueError("ambiguous quarterly statement")
    url = urljoin(DEBT_INDEX, paths.pop())
    raw = get(url)
    page = raw.decode()
    stamp = re.search(r'<time\b[^>]*datetime=["\x27]?(\d{4}-\d\d-\d\dT[\d:]+Z)', page)
    if not stamp or not re.search(
        r"<title>Quarterly Refunding Statement", page, re.IGNORECASE
    ):
        raise ValueError("missing statement date")
    published = datetime.fromisoformat(stamp[1]).astimezone(NEW_YORK)
    if published > cutoff:
        return []
    day = published.date()
    doc = _Detail(raw)
    tables = [
        t
        for t in doc.tables
        if len(t) == 7
        and t[0][1:6] == ["2-Year", "3-Year", "5-Year", "7-Year", "10-Year"]
    ]
    if len(tables) != 1 or not any(
        "in billions of dollars" in p and "anticipated auction sizes" in p
        for p in doc.paragraphs
    ):
        raise ValueError("unverified auction plan")
    amounts = {}
    months = []
    for i, row in enumerate(tables[0][-3:]):
        m = datetime.strptime(row[0], "%b-%y").date()
        if len(row) < 6 or (m.year - day.year) * 12 + m.month - day.month != i:
            raise ValueError("unexpected auction month")
        two, ten = _number(row[1]), _number(row[5])
        if min(two, ten) <= 0:
            raise ValueError("invalid auction size")
        amounts.update({f"two{i}": two, f"ten{i}": ten})
        months.append(f"{m:%Y-%m} 分别为 {two:g} 和 {ten:g}")
    return [
        _entry(
            "usdebt",
            f"refunding:{day}",
            day,
            "财政融资",
            "美国财政部公布季度国债发行计划",
            "两年期、十年期国债计划拍卖规模（十亿美元）按月列示。"
            + "，".join(months)
            + "。",
            "不同期限国债的供给安排可能影响投资者要求的收益率。",
            "计划金额不等于实际发行额或净融资额。利率预期和投标需求也会影响收益率。",
            "核对同期限实际拍卖结果、投标需求和收益率变化。",
            [url],
            published=published.isoformat(),
            kind="major",
            metric="debt_plan",
            values=amounts,
        )
    ]


def collect(key: str, get: Fetcher, cutoff: datetime) -> list[dict]:
    """Parse a bounded, recent set of verified public-source entries."""
    if cutoff.utcoffset() is None:
        raise ValueError("cutoff must have a timezone")
    if key in RSS:
        entries = _rss(key, get, cutoff)
    elif key == "ndrc":
        entries = china.fuel_decisions(get, cutoff)
    elif key == "usdebt":
        entries = _refunding(get, cutoff)
    elif key == "boe":
        entries = _boe(get, cutoff)
    elif key == "nyfed":
        entries = _sofr(get, cutoff)
    elif key == "bls":
        entries = _jobs(get, cutoff)
    else:
        raise KeyError(key)
    return sorted(
        entries,
        key=lambda item: (item["day"], item["published"], item["id"]),
        reverse=True,
    )
