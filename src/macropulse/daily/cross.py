"""Dollar breadth and the US yield curve. Compare intervals, not intraday quotes."""

from datetime import date, datetime
from math import isfinite
from statistics import median
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

SOURCES = {"fx": "欧洲央行汇率", "ust": "美国财政部"}
FX_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml"
UST_URL = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value={year}"
CURRENCIES = ("EUR", "JPY", "GBP", "AUD", "NZD", "CHF", "CAD", "SEK", "NOK")
SUPPLEMENT = ("CNY", "KRW", "INR", "BRL", "MXN", "ZAR")
_RULE = {"breadth": 7, "median": 0.5, "bp": 5}
_THEME = "usd-yields"


def _days(end, start):
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


def _unique(table, key, value):
    if table.setdefault(key, value) != value:
        raise ValueError("conflicting observations")


def _rates(get, cutoff):
    # No intraday timestamps in this file. Wait for the local date to end.
    today = cutoff.astimezone(ZoneInfo("Europe/Berlin")).date()
    data, supplement = {}, {}
    for node in ElementTree.fromstring(get(FX_URL)).iterfind(".//{*}Cube[@time]"):
        day = node.attrib["time"]
        if date.fromisoformat(day) >= today:
            continue
        rates = {"EUR": 1.0}
        extra = supplement.setdefault(day, {})
        for quote in node:
            key = quote.attrib["currency"]
            if key == "USD" or key in CURRENCIES:
                _unique(rates, key, float(quote.attrib["rate"]))
            elif key in SUPPLEMENT:
                # A missing or conflicting additional quote affects only this pair.
                try:
                    rate = float(quote.attrib["rate"])
                    if not isfinite(rate) or rate <= 0:
                        raise ValueError
                    _unique(extra, key, rate)
                except (ValueError, KeyError):
                    extra[key] = None
        if len(rates) != 10 or not all(isfinite(q) and q > 0 for q in rates.values()):
            raise ValueError("incomplete currency set")
        _unique(data, day, rates)
    return data, supplement


def _yields(get, cutoff):
    today = cutoff.astimezone(ZoneInfo("America/New_York")).date()
    data = {}
    for year in (today.year, today.year - 1):
        root = ElementTree.fromstring(get(UST_URL.format(year=year)))
        for node in root.findall("{*}entry"):
            fields = node.find(".//{*}properties")
            if fields is None:
                raise ValueError("missing Treasury data")
            day = fields.findtext("{*}NEW_DATE", "")[:10]
            observed = date.fromisoformat(day)
            if observed > today or observed.year != year:
                continue
            # Feed update time is an availability bound, never a release time.
            updated = node.findtext("{*}updated")
            if updated:
                stamp = datetime.fromisoformat(updated)
                if (
                    stamp > cutoff
                    or stamp.astimezone(ZoneInfo("America/New_York")).date() < observed
                ):
                    continue
            elif observed == today:
                continue
            pair = tuple(
                float(fields.findtext("{*}BC_" + term, ""))
                for term in ("2YEAR", "10YEAR")
            )
            if not all(isfinite(x) for x in pair):
                raise ValueError("nonfinite yield")
            _unique(data, day, pair)
        if len(data) >= 15 or today.month != 1:
            break
    return data


def _move(start, end, usd_start, usd_end):
    # ECB quotes units of currency per euro. Divide each by USD per euro.
    return round(100 * (end * usd_start / (start * usd_end) - 1), 8)


def _moves(start, end):
    moves = {
        key: _move(start[key], end[key], start["USD"], end["USD"]) for key in CURRENCIES
    }
    return {
        "up": sum(v > 0 for v in moves.values()),
        "down": sum(v < 0 for v in moves.values()),
        "total": len(moves),
        "median": median(moves.values()),
        **moves,
    }


def _direction(v, rule):
    if v["up"] >= rule["breadth"] and v["median"] >= rule["median"]:
        return 1
    if v["down"] >= rule["breadth"] and v["median"] <= -rule["median"]:
        return -1
    return 0


def _currency(start, a, b):
    v = _moves(a, b)
    title = f"美元对 {v['up']} 种货币升值、对 {v['down']} 种贬值"
    if max(v["up"], v["down"]) == 9:
        title = "美元对所跟踪的 9 种货币全部" + ("升值" if v["up"] else "贬值")
    return {
        "org": "欧洲央行",
        "region": "全球",
        "topic": "美元汇率",
        "urls": [FX_URL],
        "values": v,
        "quotes": b,
        "title": title,
        "fact": f"与 {start} 相比，美元对 9 种货币的涨跌幅中位数为 {v['median']:+.2f}%。",
        "why": "把欧央行参考价换算为每美元可兑的外币数量。五个观察日内至少 7 种同向，且涨跌幅中位数绝对值达到 0.5%，列入观察。",
        "caveat": "固定比较欧元、日元、英镑、澳元、新西兰元、瑞郎、加元、瑞典和挪威克朗。每种一票，未按贸易额加权。",
        "next": "再过五个观察日，比较同一组货币，检查方向是否仍然一致。",
        "kind": "signal" if _direction(v, _RULE) else "library",
    }


def _bp(current, before):
    return round(100 * (current - before), 6)


def _curve(start, day, a, b):
    two, ten = b
    two5, ten5 = _bp(two, a[0]), _bp(ten, a[1])
    spread = _bp(ten, two)
    shift = round(ten5 - two5, 6)
    years = sorted({start[:4], day[:4]}, reverse=True)
    return {
        "org": "美国财政部",
        "region": "美国",
        "topic": "美债收益率",
        "urls": [UST_URL.format(year=y) for y in years],
        "values": {
            "two": two,
            "ten": ten,
            "spread": spread,
            "two5": two5,
            "ten5": ten5,
        },
        "title": f"美国 10 年期与 2 年期国债收益率相差 {spread:+g} 个基点",
        "fact": f"与 {start} 相比，2 年期收益率变动 {two5:+g} 个基点至 {two:g}%，10 年期变动 {ten5:+g} 个基点至 {ten:g}%。",
        "why": f"五个观察日内，10 年期减 2 年期的利差变动 {shift:+g} 个基点。绝对变化达到 10 个基点时关注长短端分化。",
        "caveat": "期限不同，通胀预期、债券供给和期限溢价也会影响收益率。",
        "next": "五个观察日后再比较长短端的变动幅度。",
        "kind": "signal" if abs(shift) >= 10 else "library",
    }


def collect(key: str, get, cutoff: datetime) -> list[dict]:
    if cutoff.utcoffset() is None:
        raise ValueError("timezone required")
    if key == "fx":
        data, supplement = _rates(get, cutoff)
    elif key == "ust":
        data = _yields(get, cutoff)
    else:
        raise KeyError(key)
    days = sorted(data)[-15:]
    rows = []
    for start, day in zip(days, days[5:]):
        if _days(day, start) > 12:
            continue
        a, b = data[start], data[day]
        fields = _currency(start, a, b) if key == "fx" else _curve(start, day, a, b)
        if key == "fx":
            # Never extend values or quotes. They determine the published
            # record version and the frozen nine-currency follow-up test.
            left, right = supplement[start], supplement[day]
            moves = dict.fromkeys(SUPPLEMENT)
            for code in SUPPLEMENT:
                if left.get(code) and right.get(code):
                    move = _move(left[code], right[code], a["USD"], b["USD"])
                    if isfinite(move) and move > -100:
                        moves[code] = move
            fields["fx_supplement"] = moves
        rows.append(
            dict(
                id=f"{key}:{day}",
                source=key,
                metric=key,
                day=day,
                period=day,
                start=start,
                published="",
                trend=[],
                **fields,
            )
        )
    return rows


def _follow(old, days, fx, ust, as_of):
    t = old["test"]
    anchor = t["day"]
    later = [d for d in days if d > anchor]
    if anchor not in days or (old.get("reviewed") and len(later) != 5):
        return
    result = dict(old, through=as_of, evidence=old["origin"])
    if (
        fx[anchor]["quotes"] != t["quotes"]
        or ust[anchor]["values"]["two"] != t["two"]
        or fx[anchor]["values"] != t["moves"]
        or ust[anchor]["values"]["two5"] != t["two5"]
    ):
        return dict(
            result, state="待复核", update="起点数值有修订，保留原判断，暂停验证。"
        )
    if len(later) < 5:
        if _days(as_of, anchor) > 14:
            return dict(result, state="已过期", update="两周内未取得五个共同观察日。")
        if not later:
            return result
        return dict(
            result, update=f"两边都有数据的新日期共 {len(later)} 个，满五个再判断。"
        )
    end = later[4]
    if _days(end, anchor) > 14:
        return dict(result, state="已过期", update="两周内未取得五个共同观察日。")
    # Rebase both legs on the *same* saved endpoint. Local holidays can cause
    # the two independently computed rolling windows to differ.
    v = _moves(t["quotes"], fx[end]["quotes"])
    bp = _bp(ust[end]["values"]["two"], t["two"])
    rule = t["rule"]
    usd = _direction(v, rule) * t["dollar"]
    rates = bp * t["yield"]
    if usd > 0 and rates >= rule["bp"]:
        state = "支持"
    elif usd < 0 or rates <= -rule["bp"]:
        state = "削弱"
    else:
        state = "证据混合"
    note = f"{anchor} 至 {end}，2 年期收益率变动 {bp:+g} 个基点。美元对 {v['up']} 种升值，对 {v['down']} 种贬值，中位数 {v['median']:+.2f}%。"
    evidence = old["origin"] + [fx[end]["id"], ust[end]["id"]]
    return dict(result, reviewed=end, state=state, update=note, evidence=evidence)


def connect(entries: list[dict], previous: list[dict], as_of: str) -> list[dict]:
    fx, ust = {}, {}
    for r in entries:
        key = r.get("source")
        if key not in SOURCES or r.get("metric") != key or r.get("stale"):
            continue
        d = r["day"]
        if not (0 <= _days(as_of, d) <= 21 and r["id"] == f"{key}:{d}" and r["urls"]):
            continue
        table = fx if key == "fx" else ust
        if d in table and table[d]["values"] != r["values"]:
            return []
        table[d] = r
    days = sorted(fx.keys() & ust.keys())
    if not days or _days(as_of, days[-1]) > 5:
        return []
    old = next(
        (r for r in previous if r["id"] == _THEME and r["through"] <= as_of), None
    )
    if old and old["state"] != "已过期" and _days(as_of, old["test"]["day"]) <= 21:
        update = _follow(old, days, fx, ust, as_of)
        if update:
            return [update]
        if not old.get("reviewed") and _days(as_of, old["test"]["day"]) <= 14:
            return []
    end = days[-1]
    f, u = fx[end], ust[end]
    start = f["start"]
    if (
        start != u["start"]
        or not 5 <= _days(end, start) <= 12
        or f["urls"][0] == u["urls"][0]
    ):
        return []
    v = f["values"]
    dollar = _direction(v, _RULE)
    bp = u["values"]["two5"]
    if not dollar or abs(bp) < _RULE["bp"]:
        return []
    same = dollar * bp > 0
    verb = "升值" if dollar > 0 else "贬值"
    count = v["up" if dollar > 0 else "down"]
    rate = "上行" if bp > 0 else "下行"
    breadth = (
        f"美元对 9 种货币中的 {count} 种{verb}"
        if count < 9
        else f"美元对跟踪的 9 种货币均{verb}"
    )
    idea = (
        "若更高的美元利息吸引资金，美元可能继续普遍走强。"
        if bp > 0
        else "若美元资产的利息优势减弱，美元可能继续普遍走弱。"
    )
    if not same:
        idea = "若其他经济体的利率变化更大，美元与美国短债收益率可能继续反向。"
    ids = [f["id"], u["id"]]
    return [
        {
            "id": _THEME,
            "as_of": as_of,
            "through": as_of,
            "evidence": ids,
            "origin": ids,
            "title": f"美债短端收益率{rate}，美元还会普遍{verb}吗？",
            "relation": "汇率与利率",
            "hypothesis": f"{start} 至 {end}，美国 2 年期国债收益率变动 {bp:+g} 个基点，{breadth}，涨跌幅中位数为 {v['median']:+.2f}%。{idea}",
            "alternative": "避险需求或其他央行的政策也能改变汇率。两地取价时刻不同，且没有比较各国利差。",
            "support": f"2 年期收益率再{rate}至少 5 个基点，美元对至少 7 种货币{verb}且中位幅度达到 0.5%。",
            "weaken": "任一项达到同样门槛但方向反转。只有小幅波动则保留疑问。",
            "next": f"以 {end} 为起点，两周内取两边都有数据的前五个新日期，再比较两端变化。",
            "test": {
                "day": end,
                "rule": dict(_RULE),
                "two": u["values"]["two"],
                "two5": u["values"]["two5"],
                "moves": dict(v),
                "quotes": dict(f["quotes"]),
                "yield": 1 if bp > 0 else -1,
                "dollar": dollar,
            },
            "state": "待验证",
            "update": "首次提出，等待新的五个共同观察日。",
        }
    ]
