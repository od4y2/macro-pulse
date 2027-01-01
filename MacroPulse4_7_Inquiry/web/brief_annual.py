"""Annual briefing notes backed by the research room's local extracts.

The year labels on MOF settlements refer to fiscal years. Extract versions
are not observation release dates and these notes are not vintage replays.
"""

import json
import math
from functools import cache
from pathlib import Path

_TABLES = {
    "taxShare": ("GC.TAX.TOTL.GD.ZS", "税收收入占 GDP 比重", "Tax revenue / GDP", "%"),
    "debt": ("GC.DOD.TOTL.GD.ZS", "中央政府债务占 GDP 比重", "Central government debt / GDP", "%"),
    "revenue": ("GC.TAX.TOTL.CN", "名义税收收入", "Nominal tax revenue", ("本币", "LCU")),
    "exports": ("NE.EXP.GNFS.KD.ZG", "商品与服务实际出口增速", "Real export growth, goods and services", "%"),
    "imports": ("NE.IMP.GNFS.KD.ZG", "商品与服务实际进口增速", "Real import growth, goods and services", "%"),
    "population": ("SP.POP.TOTL", "总人口", "Population", ("人", "people")),
    "perCapita": ("NY.GDP.PCAP.KD", "人均实际 GDP", "Real GDP per person", ("不变价美元", "constant USD")),
    "births": ("SP.DYN.CBRT.IN", "粗出生率", "Crude birth rate", "‰"),
    "fertility": (
        "SP.DYN.TFRT.IN",
        "总和生育率",
        "Total fertility rate",
        ("每名女性生育数", "births per woman"),
    ),
}
_MOF = {
    "revenue": ("一般会计税收与印花收入", "General account tax and stamp receipts"),
    "incomeTax": ("个人所得税", "Personal income tax"),
    "corporateTax": ("企业所得税", "Corporate income tax"),
    "consumptionTax": ("消费税", "Consumption tax"),
}


@cache
def _extract(filename):
    return json.loads((Path(__file__).parent / "src" / filename).read_bytes())


def _series(country, subject, zh):
    if country == "JPN" and subject in _MOF:
        table = _extract("researchJapan.json")
        values = table["receipts"][subject]["annual"]
        version, source = table["settled"], "MOF"
        label = _MOF[subject][0 if zh else 1]
        unit = "百万日元" if zh else "million yen"
    elif country == "CHN" and subject in ("exports", "imports"):
        code = "TX_RPCH" if subject == "exports" else "TM_RPCH"
        table = _extract("researchTrade.json")
        values = table["years"][code]
        version, source = table["updated"], "IMF · WEO · " + code
        label = _TABLES[subject][1 if zh else 2]
        unit = "%"
    else:
        code, cn, en, unit = _TABLES[subject]
        table = _extract("researchWdi.json")[code]
        values = table["years"].get(country, {})
        version, source = table["updated"], "WDI · " + code
        label = cn if zh else en
        if isinstance(unit, tuple):
            unit = unit[0 if zh else 1]
    points = []
    for year in sorted(values, reverse=True):
        if points and int(year) != int(points[-1][0]) - 1:
            break
        value = values[year]
        if type(value) not in (float, int) or not math.isfinite(value):
            break
        points.append([year, value])
        if len(points) == 6:
            break
    return {
        "subject": subject,
        "source": source,
        "label": label,
        "unit": unit,
        "version": version,
        "points": points[::-1],
    }


def _data(series, subject):
    return dict(series[subject]["points"])


def _topic(series, keys, title, finding, context, limit, watch, method):
    return {
        "title": title,
        "finding": finding,
        "context": context,
        "limit": limit,
        "watch": watch,
        "method": method,
        "series": [series[k] for k in keys if series[k]["points"]],
    }


def _num(value, sign=False):
    # Show extra digits when two-decimal rounding would erase a change.
    if 0 < abs(value) < 0.01:
        return format(value, "+.3g" if sign else ".3g")
    return format(value, "+.2f" if sign else ".2f")


def _pct(now, before):
    return _num((now - before) * 100 / before, True) + "%"


def _gap(series, keys, title, zh):
    return _topic(
        series,
        keys,
        title,
        "本地年表缺少本题需要的可比观测。" if zh else "The annual tables lack compatible observations.",
        "只显示有记录的序列，不把缺项视为零。"
        if zh
        else "Only available series are shown. Missing values are never zeros.",
        "无法据此判断变化方向。" if zh else "The direction remains unknown.",
        "同口径数据补齐后再比较。" if zh else "Revisit when comparable data are available.",
        "各序列保留最近的连续年度。" if zh else "Keep the latest consecutive years of each series.",
    )


def _japan(series, zh):
    keys = list(_MOF)
    total = _data(series, "revenue")
    title = "哪项税收增量最大？" if zh else "Which tax added most to revenue?"
    if len(total) < 2:
        return _gap(series, keys, title, zh)
    year = max(total)
    prior = str(int(year) - 1)
    if total[prior] <= 0 or any(not {year, prior}.issubset(_data(series, k)) for k in keys[1:]):
        return _gap(series, keys, title, zh)
    growth = _pct(total[year], total[prior])
    changes = {k: _data(series, k)[year] - _data(series, k)[prior] for k in keys}
    leader = max(keys[1:], key=changes.get)
    label = series[leader]["label"]
    residual = changes["revenue"] - sum(changes[k] for k in keys[1:])
    return _topic(
        series,
        keys,
        title,
        f"{year} 财年，一般会计税收与印花收入同比 {growth}。三个主要税种中，{label}增量最大，增加 {changes[leader]:,} 百万日元。"
        if zh
        else f"In FY {year}, tax and stamp receipts changed by {growth}. Of the three major taxes, {label.lower()} added the most at {changes[leader]:,} million yen.",
        f"总收入增加 {changes['revenue']:,} 百万日元，其中三项之外的收入合计变化 {residual:+,} 百万日元。税基扩大、税制变化或入账时间都可能影响结果。"
        if zh
        else f"Total receipts rose by {changes['revenue']:,} million yen. Receipts outside these three taxes changed by {residual:+,} million yen. Tax bases, rules and collection timing all matter.",
        "日本财务省一般会计决算，按财年计算。未混入月报、预算或 WDI 数据。仅凭税收无法推断财政结余。"
        if zh
        else "Japanese Ministry of Finance settlements by fiscal year. Monthly receipts, budgets and WDI are excluded. Receipts alone cannot establish the fiscal balance.",
        "若下一财年该税种增量消失，需核对一次性缴款与退税时间，再判断收入能否持续。"
        if zh
        else "If the leading gain fades next fiscal year, check one-off payments and refund dates before assuming a lasting increase.",
        f"各项增量为 {year} 财年减 {prior} 财年。同比为增量除以上财年收入。其余增量为总增量减去三项增量之和。"
        if zh
        else f"Subtract FY {prior} from FY {year}. Divide the gain by prior receipts for growth. Subtract the sum of the three gains from the total gain for the remainder.",
    )


def _fiscal(series, zh):
    keys = ["taxShare", "revenue", "debt"]
    share, revenue, debt = (_data(series, k) for k in keys)
    title = "税收占比和政府债务同步变化吗？" if zh else "Did tax and debt ratios move together?"
    if not share:
        return _gap(series, keys, title, zh)
    year = max(share)
    prior = str(int(year) - 1)
    finding = (
        f"{year} 年税收收入占 GDP 的 {share[year]:.2f}%"
        if zh
        else f"Tax revenue was {share[year]:.2f}% of GDP in {year}"
    )
    if prior in share:
        delta = _num(share[year] - share[prior], True)
        finding += (
            f"，较 {prior} 年变化 {delta} 个百分点。" if zh else f", a change of {delta} pp from {prior}."
        )
    else:
        finding += (
            f"。缺 {prior} 年数据，不能计算同比。"
            if zh
            else f". Missing {prior} data prevent a year-on-year comparison."
        )
    if year in debt and prior in debt and prior in share:
        delta = _num(debt[year] - debt[prior], True)
        context = (
            f"同期中央政府债务占 GDP 比重变化 {delta} 个百分点，达到 {debt[year]:.2f}%。"
            if zh
            else f"Central government debt moved by {delta} pp to {debt[year]:.2f}% of GDP over the same year. "
        )
        if (share[year] - share[prior]) * (debt[year] - debt[prior]) > 0:
            context += (
                "两者同向。即使税收占比上升，支出增长或利息负担仍可能推高债务占比。"
                if zh
                else "Both moved in the same direction. Spending or interest can lift debt even when tax receipts rise relative to GDP."
            )
        else:
            context += (
                "债务是存量，税收是年度流量，不能用两者相减推算赤字。"
                if zh
                else "Debt is a stock and taxes are an annual flow. Subtracting them cannot measure the deficit."
            )
    elif prior in revenue and year in revenue and revenue[prior] > 0:
        title = "税收金额与占比传递同一信号吗？" if zh else "Do receipts and their GDP share agree?"
        growth = _pct(revenue[year], revenue[prior])
        context = (
            f"同期本币名义税收收入同比 {growth}。若经济总量增长得更快，即使税收增加，其占比也会下降。这里缺少同期中央政府债务对照。"
            if zh
            else f"Nominal receipts in local currency changed by {growth}. Even rising revenue loses share if GDP grows faster. A matching central government debt comparison is missing."
        )
    else:
        title = "税收和债务数据能对齐吗？" if zh else "Can tax and debt figures be aligned?"
        end = max(debt, default=None)
        context = (
            ("缺少中央政府债务记录。" if zh else "Debt is unavailable. ")
            if end is None
            else (f"中央政府债务占比的末期为 {end} 年。" if zh else f"The debt series ends in {end}. ")
        )
        context += (
            "缺少同期变化，不能靠这些比率判断偿债压力。"
            if zh
            else "Without aligned changes these ratios cannot establish repayment pressure."
        )
    return _topic(
        series,
        keys,
        title,
        finding,
        context,
        "税收占比受名义 GDP 影响，不能解读成个人税率。年度收入与债务也不包含完整收支表。"
        if zh
        else "Nominal GDP affects both ratios. The tax share cannot measure an individual's tax rate. These figures lack a full fiscal account.",
        "若占比上升伴随名义 GDP 收缩，先核对税收金额。再看利息支出占收入比能否回落。"
        if zh
        else "If the tax share rises as nominal GDP contracts, check cash receipts. Falling interest costs relative to revenue would support a lighter debt burden.",
        "比重变化取本年减上年，单位为百分点。金额增速为本年金额除以上年金额再减一。缺年不跨期。"
        if zh
        else "Subtract last year's ratio in percentage points. For nominal growth divide current by prior receipts and subtract one. Gaps break the comparison.",
    )


def _trade(series, zh):
    keys = ["exports", "imports"]
    exports, imports = (_data(series, k) for k in keys)
    common = sorted(exports.keys() & imports.keys())
    limit = (
        "比较商品与服务的实际增速。出口和进口的基数不同，增速差不能衡量贸易顺差或净出口对 GDP 的贡献。"
        if zh
        else "Real growth covers goods and services. Different starting levels mean the gap cannot measure the trade surplus or the GDP contribution of net exports."
    )
    watch = (
        "若进口增长集中在设备与中间品，先看随后几季的出口订单和产能利用率，不能直接解读为家庭消费转强。"
        if zh
        else "If machinery and intermediate goods drive imports, check export orders and capacity use in subsequent quarters before inferring stronger household demand."
    )
    method = (
        "出口实际增速减进口实际增速，单位为百分点。累计变化按各年（1 + 增速 ÷ 100）连乘后减一，再转成百分比。"
        if zh
        else "Subtract import growth from export growth in percentage points. For cumulative growth multiply annual factors (1 + rate / 100), subtract one and convert to percent."
    )
    if not common:
        return _topic(
            series,
            keys,
            "出口增长快于进口吗？" if zh else "Did exports outpace imports?",
            "这批 WDI 年表没有同年可比的进出口实际增速，暂不能判断。"
            if zh
            else "The WDI extract has no matching year of real export and import growth.",
            "海关公布的现价货物贸易额还会受到价格和汇率影响，也不含服务。需要同口径的国民账户数据才能核对实际变化。"
            if zh
            else "Customs values reflect prices and exchange rates and omit services. Comparable national accounts volumes are needed to assess real growth.",
            limit,
            "补齐同年商品与服务进出口实际增速后再核对。缺项不计为零。"
            if zh
            else "Recheck when both real series cover the same year. Missing values are never treated as zero.",
            method,
        )
    year = common[-1]
    x, m = exports[year], imports[year]
    if series["exports"]["source"].startswith("IMF"):
        method = (
            "采用 IMF《世界经济展望》2026 年 10 月版商品与服务贸易量估算，出口按离岸价、进口按到岸价统计。仅列至 2025 年。"
            if zh else
            "IMF World Economic Outlook, October 2026. Goods and services volume estimates through 2025, exports FOB and imports CIF. "
        ) + method
    gap = _num(x - m, True)
    title = "出口和进口，哪一边增长更快？" if zh else "Which grew faster, exports or imports?"
    finding = (
        f"{year} 年实际出口增速为 {_num(x)}%，进口增速为 {_num(m)}%，出口减进口的增速差为 {gap} 个百分点。"
        if zh
        else f"In {year} real export growth was {_num(x)}% and import growth was {_num(m)}%. Exports minus imports gave a growth gap of {gap} pp."
    )
    if x < 0 < m:
        title = "出口收缩，进口为何仍在增长？" if zh else "Why might imports grow while exports shrink?"
    elif 0 < x < m:
        title = "出口扩张，进口是否增长更快？" if zh else "As exports rose, did imports grow even faster?"
    if len(common) >= 3:
        years = common[-3:]

        def compound(values):
            return 100 * (math.prod(1 + values[y] / 100 for y in years) - 1)

        cx, cm = compound(exports), compound(imports)
        base = int(years[0]) - 1
        context = (
            f"以 {base} 年为基期，截至 {year} 年，出口累计变化 {_num(cx, True)}%，进口累计变化 {_num(cm, True)}%。"
            if zh
            else f"From {base} to {year}, exports changed by {_num(cx, True)}% and imports by {_num(cm, True)}%. "
        )
        if (cx - cm) * (x - m) < 0:
            context += (
                "末年领先的一方，三年累计反而落后。只看一年，容易把低基数反弹当成长趋势。"
                if zh
                else "The faster series in the final year trailed over the full three years. A low base can make a rebound look persistent."
            )
        elif cx < 0 and x < 0:
            context += (
                "出口连续两种窗口都显示收缩。检查主要市场需求，再看出口商的市场份额是否同步下降。"
                if zh
                else "Exports fell over both horizons. Check demand in key markets and whether exporters also lost market share."
            )
        else:
            prev = common[-2]
            prior_gap = _num(exports[prev] - imports[prev], True)
            context += (
                f"{prev} 年的增速差是 {prior_gap} 个百分点。差距变化既可能来自外需，也可能来自国内补库存。"
                if zh
                else f"The {prev} gap was {prior_gap} pp. Shifting foreign demand or domestic restocking could change this spread."
            )
    else:
        context = (
            "连续共同期不足三年，不能判断短期差距能否延续。"
            if zh
            else "Fewer than three consecutive shared years preclude a longer comparison."
        )
    return _topic(series, keys, title, finding, context, limit, watch, method)


def _population(series, zh):
    keys = ["population", "perCapita", "births", "fertility"]
    population, per_head, births, fertility = (_data(series, k) for k in keys)
    title = "人口变化如何影响人均产出？" if zh else "How does population affect output per person?"
    if not population:
        return _gap(series, keys, title, zh)
    year = max(population)
    prior = str(int(year) - 1)
    if prior in population and population[prior] > 0:
        growth = _pct(population[year], population[prior])
        headcount = population[year] - population[prior]
        finding = (
            f"{year} 年总人口为 {population[year]:,} 人，较 {prior} 年变化 {headcount:+,} 人（{growth}）。"
            if zh
            else f"Population reached {population[year]:,} in {year}, a change of {headcount:+,} people ({growth}) from {prior}."
        )
    else:
        finding = (
            f"{year} 年总人口为 {population[year]:,} 人，缺少可比上年值。"
            if zh
            else f"Population reached {population[year]:,} in {year}. A comparable prior year is missing."
        )
    if (
        all(y in per_head and y in population for y in (prior, year))
        and per_head[prior] > 0
        and population[prior] > 0
    ):
        per_change = _pct(per_head[year], per_head[prior])
        total = _pct(per_head[year] * population[year], per_head[prior] * population[prior])
        context = (
            f"人均实际 GDP 同比 {per_change}。按人口和人均产出反推，实际总产出约变化 {total}。"
            if zh
            else f"Real GDP per person changed by {per_change}. Combining population and per-person figures implies an aggregate output change of about {total}. "
        )
        if population[year] < population[prior]:
            title = (
                "人口减少，人均产出怎样变化？"
                if zh
                else "How did output per person change as population fell?"
            )
            context += (
                "即使产出总量不变，人口减少也会抬高人均值。"
                if zh
                else "A shrinking population raises output per person even if total output stays flat."
            )
        elif per_head[year] < per_head[prior]:
            title = "人口增长，总产出跟上了吗？" if zh else "Did output keep pace with population growth?"
            context += (
                "产出未跟上人口增长，人均可分摊的产出减少。"
                if zh
                else "Output lagged population growth, leaving less output per person."
            )
        else:
            context += (
                "要判断家庭是否受益，还要核对扣除物价影响的收入中位数。"
                if zh
                else "Check inflation-adjusted median income before inferring a gain for typical households."
            )
    else:
        context = (
            "缺少同年及上年完整的人均产出与人口，无法反推总产出变化。"
            if zh
            else "Matching current and prior years are missing, so aggregate output growth is unavailable."
        )
    demo = max(births.keys() & fertility.keys(), default=None)
    limit = ""
    if demo:
        limit = (
            f"{demo} 年粗出生率为 {births[demo]:g}‰，总和生育率为每名女性 {fertility[demo]:g} 个孩子。"
            if zh
            else f"In {demo} there were {births[demo]:g} births per thousand people and the total fertility rate was {fertility[demo]:g} births per woman. "
        )
    limit += (
        "粗出生率与总和生育率的分母不同，都无法单独解释总人口变化。"
        if zh
        else "Birth and fertility rates have different denominators. Neither measure alone explains population change."
    )
    return _topic(
        series,
        keys,
        title,
        finding,
        context,
        limit,
        "若净迁入足以抵消死亡人数超过出生人数的部分，即使出生率偏低，总人口也可能增长。需核对同期死亡和净迁移数据。"
        if zh
        else "Population can grow despite low birth rates when net arrivals offset deaths in excess of births. Check deaths and net migration for the same period.",
        "各项增速用本年值除以上年值再减一。总产出按人口乘以不变价美元人均 GDP 估算，不替代主库的官方增速。"
        if zh
        else "Divide current by prior values and subtract one. Estimate output as population times real GDP per person in constant dollars. The official growth series remains separate.",
    )


def annual(country: str, zh: bool) -> dict[str, dict]:
    """Read the latest consecutive run for each annual research series."""
    keys = set(_TABLES)
    if country == "JPN":
        keys.update(_MOF)
    series = {s: _series(country, s, zh) for s in keys}
    return {
        "fiscal": _japan(series, zh) if country == "JPN" else _fiscal(series, zh),
        "trade": _trade(series, zh),
        "population": _population(series, zh),
    }
