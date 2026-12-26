"""China NBS. Use the publication metadata and the reported counts, never filename dates."""

from __future__ import annotations

import calendar
import html
import re
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

SH = ZoneInfo("Asia/Shanghai")
ROOT = "https://www.stats.gov.cn/sj/zxfb/"
FUEL_INDEX = "https://www.ndrc.gov.cn/xwdt/xwfb/"
PRICES = "流通领域重要生产资料市场价格"
PPI = "工业生产者出厂价格"


def plain(raw: str) -> str:
    return "".join(html.unescape(re.sub(r"<[^>]+>", "", raw)).split())


def fuel_decisions(get, cutoff):
    """Read the two most recent notices, retaining a no-change announcement."""
    candidates = {}
    for block in re.findall(
        r"<li\b[^>]*>(.*?)</li>", get(FUEL_INDEX).decode(), re.DOTALL
    ):
        link = re.search(r'href="\./(\d{6}/t\d+_\d+\.html)"', block)
        stamp = re.search(r"<span>(\d{4}/\d{2}/\d{2})</span>", block)
        if link and stamp and "成品油价格" in block and "调整" in block:
            day = date.fromisoformat(stamp[1].replace("/", "-"))
            if (
                day <= cutoff.astimezone(SH).date()
                and candidates.setdefault(day, link[1]) != link[1]
            ):
                raise ValueError("ambiguous fuel index")
    results = []
    for day in sorted(candidates, reverse=True)[:2]:
        url = FUEL_INDEX + candidates[day]
        page = get(url).decode()
        stamp = re.search(r'<meta name="PubDate" content="([^"]+)"', page)
        title = re.search(r'<meta name="ArticleTitle" content="([^"]+)"', page)
        if not stamp or not title or "成品油价格" not in title[1]:
            raise ValueError("unverified fuel notice")
        published = datetime.strptime(stamp[1], "%Y-%m-%d %H:%M:%S").replace(tzinfo=SH)
        if published.date() != day:
            raise ValueError("fuel publication dates disagree")
        if published > cutoff:
            continue
        text = plain(page)
        fields = {}
        if "本次汽、柴油价格不作调整" in text and "不作调整" in title[1]:
            gas = diesel = 0
            fact = "本次国内汽油和柴油价格均不调整。"
        else:
            # A notice can give both a formula and a smaller implemented move.
            move = re.search(
                r"(?:每吨分别|调控后实际)(上调|下调)(\d+)元、(\d+)元", text
            )
            if (
                not move
                or f"自{day.month}月{day.day}日24时起" not in text
                or "国内汽、柴油（标准品）" not in text
            ):
                raise ValueError("unverified fuel adjustment")
            sign = 1 if move[1] == "上调" else -1
            gas, diesel = sign * int(move[2]), sign * int(move[3])
            fields["effective"] = (day + timedelta(days=1)).isoformat()
            fact = f"自{fields['effective']}零时起，标准品汽油每吨调整 {gas:+} 元，柴油每吨调整 {diesel:+} 元。"
        results.append(
            dict(
                id=f"ndrc:fuel:{day}",
                source="ndrc",
                org="国家发展改革委",
                region="中国",
                day=day.isoformat(),
                published=published.isoformat(),
                title=title[1],
                fact=fact,
                topic="能源价格",
                kind="major",
                metric="fuel_policy",
                urls=[url],
                why="调价会影响成品油定价和流通环节的报价。",
                caveat="标准品调价与具体品级的市场均价口径不同，库存和原油成本也会影响报价。",
                next="比较调价后第一个完整旬的汽柴油市场价格。",
                trend=[],
                values={"gasoline": gas, "diesel": diesel},
                **fields,
            )
        )
    return results


def _fuel_reading(raw, cutoff, item):
    # Separate the two product series from the original breadth record.
    head, rows, _ = article(raw, cutoff)
    if not rows or rows[0][1:5] != [
        "单位",
        "本期价格（元）",
        "比上期价格涨跌（元）",
        "涨跌幅（%）",
    ]:
        return None
    values = {}
    for key, name in [("gasoline", "汽油（95#国VI）"), ("diesel", "柴油（0#国VI）")]:
        found = [r for r in rows if len(r) == 5 and r[:2] == [name, "吨"]]
        if len(found) != 1 or not re.fullmatch(r"[+-]?\d+(?:\.\d+)?", found[0][4]):
            return None
        values[key] = float(found[0][4])
    period = item["period"]
    end = date.fromisoformat(period)
    start = end.replace(day=1 if end.day == 10 else 11 if end.day == 20 else 21)
    return dict(
        **(head | {"topic": "能源价格"}),
        id=f"nbs:fuel:{period}",
        period=period,
        start=start.isoformat(),
        metric="fuel_prices",
        kind="library",
        urls=item["urls"][:1],
        title=f"截至 {period} 这一旬的汽柴油市场价格",
        fact=f"与上一旬相比，流通市场 95 号汽油价格变动 {values['gasoline']:+g}%，0 号柴油变动 {values['diesel']:+g}%。",
        why="观察流通环节成品油报价是否跟随调价方向。",
        caveat="品级和销售环节不同，无法由此推算加油站零售价。",
        next="比较下一完整旬的同品级报价。",
        values=values,
        trend=[],
    )


def listings(raw: bytes) -> dict[str, tuple[str, str]]:
    result = {}
    for block in re.findall(
        r"<li\b[^>]*>(.*?)</li>", raw.decode(), re.DOTALL | re.IGNORECASE
    ):
        match = re.search(
            r"""href=["']\./(\d{6}/t\d+_\d+\.html)["'][^>]*title=["']([^"'<>]+)["']""",
            block,
        )
        day = re.search(r"<span>\s*(\d{4}-\d{2}-\d{2})\s*</span>", block)
        if match and day:
            result[ROOT + match[1]] = (day[1], html.unescape(match[2]).strip())
    if not result:
        raise ValueError("NBS index not recognized")
    return result


def article(raw: bytes, cutoff: datetime) -> tuple[dict, list[list[str]], str]:
    page = raw.decode()

    def meta(name):
        m = re.search(f'<meta name="{name}" content="([^"]+)"', page)
        if not m:
            raise ValueError("NBS publication metadata missing")
        return html.unescape(m[1])

    published = datetime.strptime(meta("PubDate"), "%Y/%m/%d %H:%M").replace(tzinfo=SH)
    if published > cutoff:
        raise ValueError("outside cutoff")
    head = {
        "day": published.date().isoformat(),
        "published": published.isoformat(),
        "source": "nbs",
        "org": "国家统计局",
        "region": "中国",
        "topic": "产业价格",
    }
    table = page.partition("</table>")[0]
    rows = [
        [
            plain(cell)
            for cell in re.findall(
                r"<td\b[^>]*>(.*?)</td>", row, re.DOTALL | re.IGNORECASE
            )
        ]
        for row in re.findall(
            r"<tr\b[^>]*>(.*?)</tr>", table, re.DOTALL | re.IGNORECASE
        )
    ]
    return head, rows, meta("ArticleTitle")


def prices(raw: bytes, cutoff: datetime):
    head, rows, title = article(raw, cutoff)
    m = re.match(r"(\d{4})年(\d+)月([上中下])旬" + PRICES, title)
    counts = re.search(
        r"(\d+)种重要生产资料市场价格的监测显示，.{2,50}?相比，(\d+)种产品价格上涨，(\d+)种下降，(\d+)种持平",
        plain(raw.decode()),
    )
    if not m or not counts:
        raise ValueError("unverified counts")
    total, up, down, flat = map(int, counts.groups())
    names = {r[0] for r in rows if len(r) == 5 and r[1] and r[1] != "单位"}
    if not total or total != up + down + flat or len(names) != total:
        raise ValueError("basket or count mismatch")
    year, month = int(m[1]), int(m[2])
    end = date(
        year,
        month,
        {"上": 10, "中": 20, "下": calendar.monthrange(year, month)[1]}[m[3]],
    )
    if end.isoformat() > head["day"]:
        raise ValueError("future period")
    return (
        head,
        end,
        names,
        {
            "total": total,
            "up": up,
            "down": down,
            "flat": flat,
            "share": 100 * up / total,
        },
    )


def breadth(pair: list[tuple[str, bytes]], cutoff: datetime) -> dict:
    (url, now), (ref, old) = pair
    head, period, names, v = prices(now, cutoff)
    prior, prev, old_names, b = prices(old, cutoff)
    expected = (
        period - timedelta(days=10)
        if period.day in (10, 20)
        else period.replace(day=20)
    )
    if (
        prev != expected
        or names != old_names
        or prior["published"] >= head["published"]
    ):
        raise ValueError("incomparable windows")
    delta = round(v["share"] - b["share"], 4)
    total = v["total"]
    movement = "增至" if delta > 0 else "降至" if delta < 0 else "维持在"
    return dict(
        **head,
        id=f"nbs:breadth:{period}",
        period=period.isoformat(),
        metric="breadth",
        title=f"{total} 种生产资料中，涨价的从 {b['up']} 种{movement} {v['up']} 种"
        if delta
        else f"生产资料中涨价品种仍为 {v['up']} 种",
        fact=f"截至 {period.month} 月 {period.day} 日这一旬，涨价占比从前一旬的 {b['share']:g}% 变为 {v['share']:g}%（{delta:+g} 个百分点）。当期 {v['down']} 种降价，{v['flat']} 种持平。",
        why="先看涨价的范围有没有扩大，再看出厂端是否跟上。品种数能揭示少数商品大涨之外的变化。",
        caveat="按品种计数，每种只算一票。部分行业的集中变化也会改变比例，不能直接推断总体通胀。",
        next=f"下一旬检查涨价占比能否维持在 {v['share']:g}% 附近，还是回到 {b['share']:g}% 左右。",
        kind="signal" if abs(delta) >= 10 else "library",
        urls=[url, ref],
        values=dict(**v, previous=b["share"], delta=delta),
        trend=[b["share"], v["share"]],
    )


def ppi(url: str, raw: bytes, cutoff: datetime) -> dict:
    head, rows, title = article(raw, cutoff)
    m = re.match(r"(\d{4})年(\d+)月(?:份)?" + PPI, title)
    if not m or not rows or rows[0][1:3] != ["环比涨跌幅（%）", "同比涨跌幅（%）"]:
        raise ValueError("PPI header mismatch")
    month = date(int(m[1]), int(m[2]), 1)
    if month.isoformat()[:7] >= head["day"][:7]:
        raise ValueError("PPI period incomplete")

    def value(label):
        r = next((r for r in rows if len(r) >= 3 and r[0].endswith("、" + label)), None)
        if not r or not all(re.fullmatch(r"[+-]?\d+(?:\.\d+)?", s) for s in r[1:3]):
            raise ValueError("PPI row unavailable")
        return Decimal(r[1]), Decimal(r[2])

    mom, yoy = value(PPI)
    buying, _ = value("工业生产者购进价格")
    gap = buying - mom
    return dict(
        **head,
        id=f"nbs:ppi:{month:%Y-%m}",
        period=f"{month:%Y-%m}",
        metric="ppi",
        title=f"{month.month} 月工业购进价格环比 {buying:+}%，出厂价格环比 {mom:+}%",
        fact=f"出厂价同比 {yoy:+}%。购进价与出厂价的环比变动相差 {abs(gap)} 个百分点。",
        why="购进端与出厂端的变化可以对照，帮助判断价格调整是否同步。",
        caveat="两个指数权重和结构不同，差值不能衡量企业实际利润率。",
        next="下一份月报核对购进和出厂两个环比，以及差距是否收窄。",
        kind="major",
        urls=[url],
        values={
            "mom": float(mom),
            "yoy": float(yoy),
            "buying": float(buying),
            "gap": float(gap),
        },
        trend=[],
    )


def collect(get, cutoff: datetime) -> tuple[list[dict], list[str]]:
    """A broken series cannot silently turn a partial check into an all-clear."""
    index = {}
    today = cutoff.astimezone(SH).date()
    warnings = []

    def find(label):
        return sorted(
            (
                url
                for url, (day, title) in index.items()
                if day <= today.isoformat() and label in title
            ),
            key=lambda u: index[u][0],
            reverse=True,
        )

    for page in ("", "index_1.html", "index_2.html", "index_3.html"):
        try:
            index.update(listings(get(ROOT + page)))
        except (ValueError, OSError):
            if not index:
                raise
            warnings.append("列表翻页未完成")
            break
        if len(find(PRICES)) >= 2 and find(PPI):
            break
    entries = []
    for label, limit in [(PRICES, 2), (PPI, 1)]:
        try:
            urls = find(label)[:limit]
            if len(urls) != limit:
                raise ValueError("incomplete list")
            if label == PRICES:
                pair = [(u, get(u)) for u in urls]
                item = breadth(pair, cutoff)
                if fuel := _fuel_reading(pair[0][1], cutoff, item):
                    entries.append(fuel)
            else:
                item = ppi(urls[0], get(urls[0]), cutoff)
            entries.append(item)
        except (ValueError, OSError):
            warnings.append(("旬度涨跌" if limit == 2 else "月度出厂价") + "未核实")
    for u, (day, title) in index.items():
        if (
            PRICES in title
            or PPI in title
            or not (0 < (today - date.fromisoformat(day)).days <= 35)
        ):
            continue
        entries.append(
            {
                "id": "nbs:" + u.split("/")[-1],
                "source": "nbs",
                "org": "国家统计局",
                "region": "中国",
                "topic": "经济发布",
                "published": day,
                "day": day,
                "title": title,
                "fact": "公告索引，仅核对题名与发布日期。",
                "why": "",
                "caveat": "未据此推断公告内容。",
                "next": "核对公告原文与统计口径。",
                "urls": [u],
                "kind": "library",
                "metric": "",
                "values": {},
                "trend": [],
            }
        )
    return entries, warnings
