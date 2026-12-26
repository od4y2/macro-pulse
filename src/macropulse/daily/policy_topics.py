"""Summarize the comparisons supported by this edition's verified policy records."""

from datetime import date
from math import isfinite


def _has(row, *keys):
    values = row.get("values", {})
    return all(
        type(values.get(k)) in (int, float) and isfinite(values[k]) for k in keys
    )


def _period(row):
    try:
        start = date.fromisoformat(row["start"])
        end = date.fromisoformat(row.get("period") or row["day"])
        if start < end <= date.fromisoformat(row["day"]):
            return start, end
    except (KeyError, TypeError, ValueError):
        return None


def _trend(delta, up="上行", down="下行"):
    return up if delta > 0 else down if delta < 0 else "持平"


def market_title(up, down, bp):
    if up == down:
        fx = "美元对各币种涨跌互现" if up else "美元对九种货币均持平"
    else:
        count = max(up, down)
        fx = "美元对九种货币均" if count == 9 else f"美元对 {count} 种货币"
        fx += "升值" if up > down else "贬值"
    return f"{fx}，两年期美债收益率{_trend(bp)}"


def _fuel(notices, readings):
    latest = notices[0]
    result = {
        "id": "cn-fuel",
        "label": "中国 · 能源价格",
        "title": "调价后的市场走势尚不明确",
        "policies": [latest["id"]],
        "observations": [],
        "figures": [],
        "summary": "本期缺少公告后完整一旬的同品级报价。",
    }
    for obs in readings:
        period = _period(obs)
        if not period or not _has(obs, "gasoline", "diesel"):
            continue
        start, end = period
        # Do not interpret a whole ten-day average as evidence of a decision
        # made partway through it. The latest notice can still appear as news.
        prior = next((r for r in notices if r["day"] < start.isoformat()), None)
        if not prior or (start - date.fromisoformat(prior["day"])).days > 21:
            continue
        if prior.get("effective", prior["day"]) > start.isoformat() or not _has(
            prior, "gasoline", "diesel"
        ):
            continue
        if any(start.isoformat() <= r["day"] < end.isoformat() for r in notices):
            continue
        if prior != latest:
            result["policies"].append(prior["id"])
        a, b = prior["values"], obs["values"]
        gas, diesel = b["gasoline"], b["diesel"]
        gas_trend, diesel_trend = (
            _trend(gas, "上涨", "下跌"),
            _trend(diesel, "上涨", "下跌"),
        )
        title = f"汽油均价{gas_trend}，柴油均价{diesel_trend}"
        if gas_trend == diesel_trend:
            title = f"汽油和柴油价格均{gas_trend}"
            if gas != diesel:
                larger = "汽油" if abs(gas) > abs(diesel) else "柴油"
                title += f"，{larger}{'涨' if gas > 0 else '跌'}幅更大"
        result.update(
            title=title,
            summary=f"定价公告 · {prior['day']}　市场均价 · {start} 至 {end}",
            observations=[obs["id"]],
            figures=[
                ["汽油调价", f"{a['gasoline']:+g} 元/吨"],
                ["95 号汽油较上旬", f"{b['gasoline']:+g}%"],
                ["柴油调价", f"{a['diesel']:+g} 元/吨"],
                ["0 号柴油较上旬", f"{b['diesel']:+g}%"],
            ],
        )
        break
    return result


def _debt(plan, yields):
    result = {
        "id": "us-debt",
        "label": "美国 · 财政融资",
        "title": "美债长短端收益率走势尚不明确",
        "policies": [plan["id"]],
        "observations": [],
        "figures": [],
        "summary": "本期缺少计划覆盖月份内、公布后的同期限收益率对照。",
    }
    announced = date.fromisoformat(plan["day"])
    for obs in yields:
        period = _period(obs)
        if not period or not _has(obs, "two5", "ten5"):
            continue
        start, end = period
        offset = (end.year - announced.year) * 12 + end.month - announced.month
        two, ten = f"two{offset}", f"ten{offset}"
        if not (
            0 <= offset < 3
            and start > announced
            and start.month == end.month
            and 5 <= (end - start).days <= 12
            and _has(plan, two, ten)
        ):
            continue
        a, b = plan["values"], obs["values"]
        spread = round(b["ten5"] - b["two5"], 6)
        shift = _trend(spread, "扩大", "收窄")
        title = f"美债长短端利差{shift}"
        comparison = ""
        previous = f"ten{offset - 1}"
        if offset and _has(plan, previous):
            change = a[ten] - a[previous]
            volume = _trend(change, "增加", "减少")
            title = f"十年期美债计划发行量环比{volume}，收益率{_trend(b['ten5'])}"
            if change <= 0 and b["ten5"] > 0:
                title = "十年期美债收益率上行，发行计划未显示增发压力"
                amount = f"减少 {abs(change) * 10:g} 亿美元" if change else "持平"
                comparison = f"十年期美债计划拍卖额环比{amount}。"
        if spread:
            shift += f" {abs(spread):g} 个基点"
        result.update(
            title=title,
            observations=[obs["id"]],
            summary=f"{comparison}{start} 至 {end}，十年期与两年期美债收益率之差{shift}。",
            figures=[
                [f"{end.month} 月两年期计划", f"{10 * a[two]:g} 亿美元"],
                ["两年期收益率", f"{b['two5']:+g} 基点"],
                [f"{end.month} 月十年期计划", f"{10 * a[ten]:g} 亿美元"],
                ["十年期收益率", f"{b['ten5']:+g} 基点"],
            ],
        )
        break
    return result


def topics(records, decisions, links, windows, changes):
    """Link only exact series or references in the published hypothesis."""
    items = []

    def series(source, metric):
        return [
            r for r in records if r["source"] == source and r.get("metric") == metric
        ]

    fuel = [r for r in decisions if r["source"] == "ndrc"]
    plans = [r for r in decisions if r["source"] == "usdebt"]
    if fuel:
        items.append(_fuel(fuel, series("nbs", "fuel_prices")))
    if plans:
        items.append(_debt(plans[0], series("ust", "ust")))
    for key, label, bank, source, metric in (
        ("eu-wages", "欧元区 · 工资与通胀", "ecb", "ecb", "wages"),
        ("us-funding", "美国 · 短期融资", "fed", "nyfed", "sofr"),
    ):
        ids = links.get(key, set())
        policies = [
            r["id"] for r in decisions if r["id"] in ids and r["source"] == bank
        ]
        observations = [r for r in series(source, metric) if r["id"] in ids]
        if (
            not policies
            or not observations
            or len(ids) != len(policies) + len(observations)
        ):
            continue
        figures = []
        title = "本期数据不足以判断走势"
        summary = ""
        if key == "us-funding":
            pair = [r for r in observations[:2] if _has(r, "rate", "tail")]
            for obs in reversed(pair):
                v = obs["values"]
                figures.extend(
                    [
                        [obs["day"] + " · SOFR", f"{v['rate']:g}%"],
                        ["高价端利差", f"{v['tail']:g} 基点"],
                    ]
                )
            if len(pair) == 2 and pair[0]["day"] != pair[1]["day"]:
                latest, prior = (r["values"] for r in pair)
                move = round(100 * (latest["rate"] - prior["rate"]), 6)
                tail = latest["tail"] - prior["tail"]
                title = f"美国隔夜融资成本{_trend(move)}，高价回购利差{_trend(tail, '扩大', '收窄')}"
                summary = f"SOFR 变动 {move:+g} 个基点，第 99 百分位与 SOFR 的利差变动 {tail:+g} 个基点。"
        elif _has(
            observations[0],
            "year_now",
            "year_next",
            "headline_now",
            "headline_next",
            "raw_now",
            "raw_next",
        ):
            v = observations[0]["values"]
            headline = _trend(v["headline_next"] - v["headline_now"], "加快", "放缓")
            raw = _trend(v["raw_next"] - v["raw_now"], "加快", "放缓")
            if headline == raw:
                title = f"欧元区协议工资增速在两种口径下均{raw}"
            elif "加快" in (headline, raw):
                title = "欧元区协议工资尚未普遍加速"
            else:
                title = "欧元区协议工资增速未见加快"
            summary = f"{v['year_next']:g} 年与 {v['year_now']:g} 年相比，平摊一次性支付后增速{headline}，按实际支付时间计算则{raw}。"
            for year in ("now", "next"):
                for field, display in (("headline", "平摊"), ("raw", "按支付时点")):
                    figures.append(
                        [
                            f"{v['year_' + year]:g} · {display}",
                            f"{v[field + '_' + year]:g}%",
                        ]
                    )
        items.append(
            {
                "id": key,
                "label": label,
                "title": title,
                "summary": summary,
                "idea": key,
                "policies": policies,
                "observations": [r["id"] for r in observations],
                "figures": figures,
            }
        )
    if windows:
        items.append(
            {
                "id": "usd-yields",
                "label": "跨国 · 汇率与利率",
                "title": windows[0]["title"],
                "policies": list(dict.fromkeys(k for w in windows for k in w["roles"])),
                "observations": [],
                "figures": [],
            }
        )
    fresh = {r["id"] for r in records if r.get("badge") in ("新增", "修订")}
    items.sort(
        key=lambda item: (
            not any(k in changes for k in item["policies"]),
            not item["observations"] and item["id"] != "usd-yields",
            not any(k in fresh for k in item["observations"]),
        )
    )
    return items
