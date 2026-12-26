"""Local macro lenses. Each question owns its observation window and evidence."""

from decimal import Decimal
from math import prod

from web.personal import _eligible

GDP = "gdp_real_growth"
CPI = "cpi_inflation"
RATE = "policy_rate_international"
JOB = "unemployment_rate"
YOUTH = "youth_unemployment_rate"
ACCOUNT = "account_ownership_pct"
PAY = "digital_payments_made_pct"
LABEL = {
    GDP: ("实际 GDP 增速", "Real GDP growth"),
    CPI: ("CPI 年涨幅", "Annual CPI inflation"),
    RATE: ("政策利率（年率）", "Policy rate, annualised"),
    JOB: ("总体失业率", "Overall unemployment"),
    YOUTH: ("青年失业率", "Youth unemployment"),
    ACCOUNT: ("成年人账户持有率", "Adults with an account"),
    PAY: ("成年人数字支付使用率", "Adults making or receiving digital payments"),
}


def _series(group, key, cutoff, zh):
    # Resolve revisions before filtering missing cells, as on the coverage page.
    cells = sorted(
        (
            r
            for r in group.get(key, {}).values()
            if r["period"] <= cutoff
            and r["has_value"]
            and r["evidence_label"] == "real"
            and r["source"]["role"] == "primary"
        ),
        key=lambda r: r["period"],
    )
    if not cells:
        return None
    month = key == RATE
    sample = []
    for r in reversed(cells):
        if len(sample) >= (13 if month else 6):
            break
        if (
            sample
            and key not in (ACCOUNT, PAY)
            and _month(sample[-1]["period"]) - _month(r["period"])
            != (1 if month else 12)
        ):
            break
        sample.append(r)
    sample.reverse()
    src = sample[-1]["source"]
    provider = "BIS" if month else ("世界银行" if zh else "World Bank")
    period = 7 if month else 4
    versions = {r["period"][:period]: r["version"] for r in sample}
    # A revised series can contain more than one vintage, even within a batch.
    version = (
        sample[-1]["version"]
        if len(set(versions.values())) == 1
        else " · ".join(f"{p} ({v})" for p, v in versions.items())
    )
    return {
        "metric": key,
        "label": LABEL[key][0 if zh else 1],
        "source": f"{provider} · {src['code']}",
        "version": version,
        "unit": "%",
        "points": [[r["period"][:period], r["value"]] for r in sample],
    }


def _month(period):
    return int(period[:4]) * 12 + int(period[5:7])


def _n(x):
    """Keep small moves visible, including changes hidden by two decimal places."""
    if not x:
        return "0"
    if abs(x) < Decimal("0.01"):
        return f"{x:.3g}"
    return f"{x:.3f}".rstrip("0").rstrip(".")


def _delta(x, zh, bp=False):
    if x == 0:
        return "持平" if zh else "unchanged"
    amount = _n(abs(x) * (100 if bp else 1))
    if zh:
        return (
            ("上升 " if x > 0 else "下降 ")
            + amount
            + (" 个基点" if bp else " 个百分点")
        )
    return ("up " if x > 0 else "down ") + amount + (" bp" if bp else " pp")


def _topic(series, title, finding, context, limit, watch, method):
    return {
        "series": series,
        "title": title,
        "finding": finding,
        "context": context,
        "limit": limit,
        "watch": watch,
        "method": method,
    }


def _short(zh, series):
    return _topic(
        series,
        "现有读数能否支持比较？" if zh else "Are these observations comparable?",
        "缺少同口径的完整比较期，暂不判断变化方向。"
        if zh
        else "Comparable periods are missing. The direction is unresolved.",
        "只列通过核验的原值，不用近似指标补空缺。"
        if zh
        else "Only verified values are shown. No proxy fills a gap.",
        "缺失不能解释为零。" if zh else "An absent observation cannot be read as zero.",
        "待原序列补齐后复核。"
        if zh
        else "Check again when the missing periods are available.",
        "仅使用同源的真实观测。"
        if zh
        else "Use real observations from a consistent source.",
    )


def _annual(s, zh, price):
    if not s or len(s["points"]) < 2:
        return _short(zh, [s] if s else [])
    rows = s["points"][-3:]
    end = int(rows[-1][0])
    base = end - len(rows)
    values = [Decimal(str(v)) for _, v in rows]
    now, prior = values[-1], values[-2]
    move = _delta(now - prior, zh)
    level = 100 * prod(1 + v / 100 for v in values)
    one = 100 + now
    method = (
        f"以 {base} 年为 100，逐年乘以（1 + 年变化率 / 100）。短窗口仅用最后一期。增速变化用本年减上年，按原值计算。"
        if zh
        else f"Start at 100 in {base} and multiply by (1 + annual rate / 100) each year. The shorter window uses only the final rate. Rate changes subtract the prior year before rounding."
    )
    if price:
        if now > 0 and now < prior:
            title = (
                "通胀降温，一篮子商品便宜了吗？"
                if zh
                else "Has slower inflation made the basket cheaper?"
            )
        elif now < 0:
            title = (
                "物价下跌，往年的涨价抵消了吗？"
                if zh
                else "Have lower prices erased earlier increases?"
            )
        else:
            title = (
                "收入要涨多少才能维持购买力？"
                if zh
                else "How much income would preserve purchasing power?"
            )
        return _topic(
            [s],
            title,
            f"本批 CPI 数据截至 {end} 年，年涨幅 {_n(now)}%，较 {end - 1} 年的 {_n(prior)}% {move}。按平均物价折算，上年花 100 的一篮子商品和服务，这一年要花 {_n(one)}。"
            if zh
            else f"The CPI series ends in {end}. Inflation was {_n(now)}%, {move} from {_n(prior)}% in {end - 1}. At average prices, a basket costing 100 a year earlier cost {_n(one)}.",
            f"把起点移到 {base} 年。若当年收入为 100，到 {end} 年需达到 {_n(level)} 才能维持同样的平均购买力。只看最后一年会漏掉此前的价格变化。"
            if zh
            else f"Move the baseline to {base}. Income of 100 then would need to reach {_n(level)} in {end} to preserve the same purchasing power. A single year misses earlier price changes.",
            "这是全国平均消费篮子的门槛。家庭的租金和食品权重不同，实际收入也没有进入计算。"
            if zh
            else "The threshold uses a national basket. Rent and food weights vary by household. Actual household income is unobserved here.",
            f"按 {base} 年收入为 100 重算家庭可支配收入。若低于 {_n(level)}，即使最近一年加薪跑赢物价，整个区间仍有缺口。"
            if zh
            else f"Index disposable income to 100 in {base}. Below {_n(level)}, a shortfall remains even if the latest pay rise beat inflation.",
            method,
        )
    two_year_index = 100 * (1 + prior / 100) * (1 + now / 100)
    rebound = now > 0 and prior < 0
    title = (
        (
            "恢复增长，产出回到原点了吗？"
            if zh
            else "Has the rebound restored lost output?"
        )
        if rebound
        else ("增长放慢，产出缩水了吗？" if zh else "Did slowing growth shrink output?")
        if 0 < now < prior
        else (
            "换一个起点，增长图景有何不同？"
            if zh
            else "How much does the starting year matter?"
        )
    )
    return _topic(
        [s],
        title,
        f"{end} 年实际 GDP 增速为 {_n(now)}%，较 {end - 1} 年的 {_n(prior)}% {move}。若上年产出为 100，本年为 {_n(one)}。"
        if zh
        else f"Real GDP growth reached {_n(now)}% in {end}, {move} from {_n(prior)}% in {end - 1}. With last year's output at 100, this year's level was {_n(one)}.",
        f"改以 {base} 年为 100，到 {end} 年产出指数为 {_n(level)}。"
        + (
            "即使最后一年恢复增长，产出仍低于较早的基准。"
            if rebound and level < 100
            else "即使最近一年增速回落，产出仍超过较早的基准。"
            if now < prior and level > 100
            else f"只取最近两年，以 {end - 2} 年为 100，期末指数为 {_n(two_year_index)}。"
            if len(rows) == 3
            else "两年的累计变化同时受到第一年基数的影响。"
        )
        if zh
        else f"With {base} set to 100, output reached {_n(level)} in {end}. "
        + (
            "The rebound left output below its earlier level."
            if rebound and level < 100
            else "Output still exceeded its earlier level despite the latest slowdown."
            if now < prior and level > 100
            else f"Using just two years and setting {end - 2} to 100 gives an ending index of {_n(two_year_index)}."
            if len(rows) == 3
            else "The first year also shapes the cumulative change."
        ),
        "总产出未扣除人口变化。单凭增速无法识别消费、投资或出口各自贡献。"
        if zh
        else "Total output does not adjust for population. Growth alone cannot identify the contributions of consumption, investment and exports.",
        f"核对 {base}–{end} 年人均实际 GDP。若人均产出与总量方向相反，就要重新判断居民分享到的增长。"
        if zh
        else f"Compare real GDP per person over {base}–{end}. Opposite directions would challenge an inference about gains per resident.",
        method,
    )


def _rates(s, cutoff, zh):
    if not s:
        return _short(zh, [])
    rows = s["points"]
    date = rows[-1][0]
    now = Decimal(str(rows[-1][1]))
    old = _month(cutoff) - _month(date) > 3
    caution = (
        (
            "历史序列，不能代表当前政策。"
            if zh
            else "Historical series only. It cannot describe current policy. "
        )
        if old
        else ""
    )
    move = _delta(now - Decimal(str(rows[-2][1])), zh, True) if len(rows) > 1 else None
    finding = caution + (
        f"本批利率数据截至 {date}，政策利率为 {_n(now)}%。"
        + (f"较 {rows[-2][0]} {move}。" if move else "缺上月同口径读数。")
        if zh
        else f"The final month is {date}. The policy rate was {_n(now)}%, {move} from {rows[-2][0]}."
        if move
        else f"The final month is {date}. The policy rate was {_n(now)}%. The prior month is missing."
    )
    if len(rows) == 13:
        past = Decimal(str(rows[0][1]))
        annual = _delta(now - past, zh, True)
        low = min(v for _, v in rows)
        high = max(v for _, v in rows)
        context = (
            f"与 {rows[0][0]} 的 {_n(past)}% 相比，利率{annual}。这 13 个月的最低值为 {_n(low)}%，最高为 {_n(high)}%。"
            + (
                "首尾相同，中间却发生过调整。"
                if past == now and low != high
                else "月度持平掩盖了同比变化。"
                if now == Decimal(str(rows[-2][1])) and now != past
                else "要判断融资成本是否跟随，还要看贷款重定价时间。"
            )
            if zh
            else f"Against {_n(past)}% in {rows[0][0]}, the rate was {annual}. The 13 monthly readings ranged from {_n(low)}% to {_n(high)}%. "
            + (
                "Equal endpoints mask moves in between."
                if past == now and low != high
                else "A flat month masks a year-on-year move."
                if now == Decimal(str(rows[-2][1])) and now != past
                else "Loan reset dates matter for transmission to borrowers."
            )
        )
    else:
        context = (
            "连续月度资料不足 13 期，不计算同比或区间极值。"
            if zh
            else (
                "Fewer than 13 consecutive monthly readings. The annual comparison and full range are unavailable."
            )
        )
    return _topic(
        [s],
        ("历史利率如何变化？" if zh else "How did historical rates move?")
        if old
        else (
            "只看上月，会漏掉哪些利率变化？"
            if zh
            else "Which rate moves does one month miss?"
        ),
        finding,
        context,
        "这是 BIS 记录的货币辖区政策利率，不能据此推算个人月供。不同币种、期限和固定利率合约的传导有别。"
        if zh
        else "BIS reports the policy rate of a monetary jurisdiction. Mortgage costs also depend on currency, maturity and fixed-rate terms.",
        "先核对同一辖区后续记录，再看新增贷款利率。若两者背离，应检查银行利差和风险溢价。"
        if zh
        else "Check later readings for the same jurisdiction and rates on new loans. Divergence would call for checking bank spreads and risk premiums.",
        "本月年率减去上月或上年同月的年率，百分点差乘 100 得到基点。区间含首尾月份。"
        if zh
        else "Subtract the previous month or the same month a year earlier. Multiply the percentage-point change by 100 for basis points. Both endpoints count.",
    )


def _paired(first, second, zh, access):
    """Compare survey waves only where both measures exist. Never interpolate."""
    series = [s for s in (first, second) if s]
    if len(series) < 2:
        return _short(zh, series)
    a, b = [{p: Decimal(str(v)) for p, v in s["points"]} for s in series]
    dates = sorted(a.keys() & b.keys())
    if not dates:
        return _short(zh, series)
    year = dates[-1]
    d = b[year] - a[year]
    if len(dates) > 1 and (access or int(dates[-2]) == int(year) - 1):
        prior = dates[-2]
        before = b[prior] - a[prior]
        comparison = (
            f"{prior} 年的差值为 {_n(before)} 个百分点，到 {year} 年{_delta(d - before, zh)}。"
            if zh
            else f"The gap was {_n(before)} pp in {prior}. By {year} it was {_delta(d - before, zh)} relative to that reading. "
        )
    else:
        comparison = (
            "缺少可比的前一期，无法判断差值趋势。"
            if zh
            else "There is no matched prior period to establish a trend. "
        )
    if access:
        follow = ""
        if max(b) > year:
            follow = (
                f"账户数据已到 {max(b)} 年，缺同年支付数据，不能沿用旧差值。"
                if zh
                else f"Account data extend to {max(b)}, with no matching payment observation. The earlier gap cannot be carried forward."
            )
        return _topic(
            series,
            "开了账户，就会用数字支付吗？"
            if zh
            else "Does having an account mean paying digitally?",
            f"最近共同调查年为 {year} 年。15 岁及以上人群中，{_n(b[year])}% 持有账户，{_n(a[year])}% 过去一年有过数字收付款，持有率减去使用率为 {_n(d)} 个百分点。"
            if zh
            else f"In {year}, the latest shared survey year, {_n(b[year])}% of people aged 15+ held an account and {_n(a[year])}% made or received a digital payment in the past year. The signed gap was {_n(d)} pp.",
            comparison + follow,
            "两项都是全体成年人的比例。没有交叉表，无法从差值直接数出有账户却不用数字支付的人。各轮调查的支付定义也可能变化。"
            if zh
            else "Both shares use all adults. Their difference cannot identify account holders who never paid digitally without a cross-tabulation. Survey definitions can also change.",
            "若差距缩小，先看持有率是否下降。只有使用率提高且口径一致，才更支持数字支付普及的解释。"
            if zh
            else "If the gap narrows, check whether ownership fell. Higher usage on a consistent definition would support wider adoption.",
            "同一调查年账户持有率减去数字收付款比例。相邻调查轮次的差值变化没有年化，两轮之间不插值。"
            if zh
            else "Subtract the payment share from ownership in each shared wave. Compare successive matched waves without annualising or filling intervening years.",
        )
    spreads = [(y, b[y] - a[y]) for y in dates]
    contrast = next(
        (
            y
            for y in reversed(dates)
            if str(int(y) - 1) in dates
            and (a[y] - a[str(int(y) - 1)]) * (b[y] - b[str(int(y) - 1)]) < 0
        ),
        None,
    )
    if contrast:
        previous = str(int(contrast) - 1)
        overall = _delta(a[contrast] - a[previous], zh)
        youth = _delta(b[contrast] - b[previous], zh)
        check = (
            f"{contrast} 年的走势分化尤其值得核对。总体失业率同比{overall}，青年失业率却{youth}。"
            if zh
            else f"In {contrast} the two diverged year on year. Overall unemployment was {overall} while youth unemployment was {youth}."
        )
    else:
        peak, value = max(spreads, key=lambda pair: pair[1])
        check = (
            f"所列共同年份中，差值最高为 {peak} 年的 {_n(value)} 个百分点。"
            if zh
            else f"Among matched years shown, the gap peaked at {_n(value)} pp in {peak}."
        )
    return _topic(
        series,
        "总体失业率能反映青年处境吗？"
        if zh
        else "How well does overall unemployment describe young workers?",
        f"{year} 年总体失业率为 {_n(a[year])}%，青年为 {_n(b[year])}%。青年减总体得到 {_n(d)} 个百分点。"
        if zh
        else f"In {year}, unemployment stood at {_n(a[year])}% overall and {_n(b[year])}% for young workers. The youth rate minus the overall rate was {_n(d)} pp.",
        comparison + check,
        "总体已包含青年。两项分母分别是 15 岁及以上劳动力和 15–24 岁劳动力。离开劳动力市场也会影响比率。"
        if zh
        else "The overall workforce aged 15+ includes those aged 15–24. Each rate uses its own labour force, which can also change when people stop looking for work.",
        "若青年失业率回落但劳动参与率同步下降，先核对青年就业人口比，再判断求职机会是否改善。"
        if zh
        else "If youth unemployment falls alongside participation, check employment as a share of the youth population before inferring improved prospects.",
        "采用世界银行收录的 ILO 模型估计。同年青年失业率减总体失业率，差值与上年比较。方向相反要求两组同比变化一正一负。"
        if zh
        else "Use World Bank series of ILO modelled estimates. Subtract the overall rate from the youth rate each year. Opposite moves require annual changes of opposite sign.",
    )


def core(batch, country: str, zh: bool) -> dict[str, dict]:
    grouped, _, _ = _eligible(batch, country, None)
    return _render(grouped, batch.retrieved[:10], zh)


def bilingual_core(batch, country: str) -> list[dict[str, dict]]:
    """Pin both languages to the same validated country and revision set."""
    grouped, _, _ = _eligible(batch, country, None)
    return [_render(grouped, batch.retrieved[:10], zh) for zh in (True, False)]


def _render(grouped, cutoff, zh):
    s = {key: _series(grouped, key, cutoff, zh) for key in LABEL}
    return {
        "growth": _annual(s[GDP], zh, False),
        "prices": _annual(s[CPI], zh, True),
        "rates": _rates(s[RATE], cutoff, zh),
        "jobs": _paired(s[JOB], s[YOUTH], zh, False),
        "structure": _paired(s[PAY], s[ACCOUNT], zh, True),
    }
