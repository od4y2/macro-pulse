"""Compare different observations. Only a later, comparable result can score a test."""

from calendar import monthrange
from datetime import date, datetime, timedelta
from math import isfinite
from zoneinfo import ZoneInfo

from .hypothesis import jobs_verdict

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_PENDING = "待验证"


def _days(a: str, b: str) -> int:
    return (date.fromisoformat(a) - date.fromisoformat(b)).days


def _visible(row: dict, day: str) -> bool:
    # The collector enforces the intraday cutoff. Here we also guard local dates
    # when a cached edition is passed to connect for replay.
    try:
        if row.get("stale") or not 0 <= _days(day, row["day"]) <= 40:
            return False
        published = row.get("published")
        if published:
            stamp = datetime.fromisoformat(published)
            if stamp.tzinfo:
                stamp = stamp.astimezone(_SHANGHAI)
            if stamp.date().isoformat() > day:
                return False
        return bool(row["id"] and row["fact"] and row["urls"][0].startswith("https://"))
    except (KeyError, IndexError, TypeError, ValueError):
        return False


def _numbers(row: dict, *names: str) -> bool:
    return all(
        type(row["values"].get(name)) in (float, int) and isfinite(row["values"][name])
        for name in names
    )


def _new(key, day, rows, test, **words):
    ids = [r["id"] for r in rows]
    return dict(
        id=key,
        as_of=day,
        evidence=ids,
        state=_PENDING,
        update="首次提出，等待后续数据。",
        origin=ids,
        test=test,
        **words,
    )


def _review(card, rows, state, message):
    # Keep the original question, alternative and both thresholds. The issue
    # archive holds the frozen inputs, only currently available IDs are linked.
    return dict(card, evidence=[r["id"] for r in rows], state=state, update=message)


def _review_prices(old, b, p, next_b, next_p):
    t = old["test"]
    rows = [next_b or b, next_p or p]
    interim = old.get("interim") if not next_b else None
    if (
        next_b
        and _numbers(next_b, "total", "share")
        and 0 <= next_b["values"]["share"] <= 100
        and next_b["values"]["total"] == t["total"]
    ):
        interim = {"id": next_b["id"], "share": next_b["values"]["share"]}
    if interim:
        share = interim["share"]
        old = dict(old, interim=interim)
        rising = t["share"] > t["previous"]
        held = share >= t["share"] if rising else share <= t["share"]
        reversed_ = share <= t["previous"] if rising else share >= t["previous"]
        note = f"截至 {t['next']} 的一旬，涨价占比为 {share:g}%。"
        if not next_b:
            note = "据留档，" + note
        if next_p and _numbers(next_p, "mom"):
            mom = next_p["values"]["mom"]
            confirmed = mom > t["mom"] if rising else mom < t["mom"]
            state = (
                "支持"
                if held and confirmed
                else ("削弱" if reversed_ and not confirmed else "证据混合")
            )
            note += f"{t['month']} 出厂价格环比 {mom:+g}%。"
            return dict(_review(old, rows, state, note), reviewed=next_p["id"])
        return _review(
            old,
            rows,
            "削弱" if reversed_ else _PENDING,
            note + "月度结果待核。",
        )
    if next_p or b.get("period", "") > t["next"]:
        return _review(
            old, rows, "资料不足", "缺少下一旬的可比品种数，不能用后一期代替。"
        )
    return _review(old, rows, _PENDING, "尚无新一期可比数据。")


def _prices(day, breadth, ppis, old):
    if not breadth or not ppis:
        return
    b, p = breadth[-1], ppis[-1]
    if _days(day, b["day"]) > 18:
        return
    if old and _days(day, old["as_of"]) <= 40:
        t = old["test"]
        next_b = next((r for r in breadth if r.get("period") == t["next"]), None)
        next_p = next((r for r in ppis if r.get("period") == t["month"]), None)
        # Check exactly the next ten-day period, never substitute a later one.
        if p.get("period", "") <= t["month"] and (
            not next_p
            or old.get("reviewed") != next_p["id"]
            or b.get("period", "")[:7] <= t["month"]
        ):
            return _review_prices(old, b, p, next_b, next_p)
    if not _numbers(b, "total", "up", "down", "share", "previous") or not _numbers(
        p, "mom"
    ):
        return
    period = b.get("period", "")
    if not period.endswith(("-10", "-20")):
        return
    try:
        when = date.fromisoformat(period)
    except ValueError:
        return
    prior = (when.replace(day=1) - timedelta(days=1)).isoformat()[:7]
    if p.get("period") != prior or period > b["day"]:
        return
    v, mom = b["values"], p["values"]["mom"]
    share, previous = v["share"], v["previous"]
    # Only the change in direction versus last month's print raises this question.
    if not (v["total"] > 0 and 0 <= share <= 100 and 0 <= previous <= 100):
        return
    if abs(share - previous) < 10 or (share - previous) * mom >= 0:
        return
    end = 20 if when.day == 10 else monthrange(when.year, when.month)[1]
    test = {
        "share": share,
        "previous": previous,
        "total": v["total"],
        "mom": mom,
        "month": period[:7],
        "next": when.replace(day=end).isoformat(),
    }
    if share < previous:
        balance = "，涨价品种仍更多" if v["up"] > v["down"] else ""
        return _new(
            "cn-prices",
            day,
            [b, p],
            test,
            title="涨价品种减少，出厂价涨势也会放缓吗？",
            relation="流通与出厂",
            hypothesis=f"{prior} 出厂价格环比上涨 {mom:g}%。随后流通市场涨价品种占比从 {previous:g}% 降至 {share:g}%{balance}。若下游暂缓补货，工厂提价可能更难。",
            alternative="个别大宗商品继续涨价也可能拉高指数。统计局的流通市场数据按品种计数，不能反映交易权重。",
            support=f"下一旬涨价占比不超过 {share:g}%，且 {period[:7]} 出厂价格环比低于 {mom:g}%。",
            weaken=f"占比回到 {previous:g}% 或以上。若月度涨幅也未收窄，两项都不支持放缓。",
            next=f"先看截至 {test['next']} 的一旬，再核对 {period[:7]} 工业生产者出厂价格。",
        )
    balance = "，降价品种仍更多" if v["down"] > v["up"] else ""
    costs = f"{prior} 出厂价格环比 {mom:g}%。"
    idea = "若经销商继续补货，工厂可能更容易提价。"
    if _numbers(p, "buying") and p["values"]["buying"] > 0:
        costs = f"{prior} 工业购进价格环比 +{p['values']['buying']:g}%，出厂价格却为 {mom:g}%。"
        idea = "若更多原料涨价，工厂可能尝试把部分成本转给下游。"
    return _new(
        "cn-prices",
        day,
        [b, p],
        test,
        title="涨价品种增多，出厂价格的跌幅会收窄吗？",
        relation="流通与出厂",
        hypothesis=f"{costs}随后流通市场涨价品种占比从 {previous:g}% 增至 {share:g}%{balance}。{idea}",
        alternative="需求弱时工厂可能自行消化成本。统计局两份数据的交易环节和权重也不同，按品种计数时每种只算一票。",
        support=f"下一旬涨价占比至少 {share:g}%，且 {period[:7]} 出厂价格环比高于 {mom:g}%。",
        weaken=f"占比回到 {previous:g}% 或以下。若月度环比也未改善，两项都不支持企稳。",
        next=f"先看截至 {test['next']} 的一旬，再核对 {period[:7]} 工业生产者出厂价格。",
    )


def _wages(day, wages, policies, old):
    if not wages or not policies:
        return
    w, policy = wages[-1], policies[-1]
    if not _numbers(
        w,
        "year_now",
        "year_next",
        "headline_now",
        "headline_next",
        "raw_now",
        "raw_next",
        "coverage_now",
        "coverage_next",
    ):
        return
    v = w["values"]
    y, z = v["year_now"], v["year_next"]
    cover = v["coverage_next"]
    if z != y + 1 or not 0 < cover <= 100 or not 0 < v["coverage_now"] <= 100:
        return
    headline = round(v["headline_next"] - v["headline_now"], 6)
    raw = round(v["raw_next"] - v["raw_now"], 6)
    rows = [policy, w]
    if old and _days(day, old["as_of"]) <= 120:
        t = old["test"]
        if w["day"] < t["day"]:
            return
        if w["day"] == t["day"]:
            return _review(old, rows, _PENDING, "同一期工资资料不能重复验证。")
        if w["day"] > t["day"] and y == t["year"]:
            note = f"{z} 年覆盖率 {cover:g}%，未平摊增速相差 {raw:+g} 个百分点。"
            if cover <= t["coverage"]:
                return _review(old, rows, _PENDING, note + "覆盖尚未提高。")
            state = (
                "支持"
                if raw > 0 and headline > 0
                else ("削弱" if raw <= 0 else "证据混合")
            )
            return _review(
                old, rows, state, note + f"平摊后相差 {headline:+g} 个百分点。"
            )
        if w["day"] > t["day"]:
            return _review(
                old, rows, "已过期", "对比年份已变化，无法核对原来两年的差距。"
            )
    if abs(_days(w["day"], policy["day"])) > 14 or headline <= 0 or raw > 0:
        return
    order = (
        "工资数据在决议后发布，不能倒推决策理由。"
        if w["day"] > policy["day"]
        else "仅凭两份公告无法判断决策理由。"
    )
    focus = "若工资普遍加速，服务业成本也可能上升。"
    if _numbers(policy, "change") and policy["values"]["change"] > 0:
        focus = "欧央行决定加息。若工资普遍加速，服务业成本也可能上升。"
    if policy["values"].get("energy") == 1:
        focus = "欧央行担心能源涨价扩散。若传到工资端，服务业成本也可能上升。"
    return _new(
        "eu-wages",
        day,
        rows,
        {"day": w["day"], "year": y, "coverage": cover},
        title="欧央行关注的价格压力，会从工资端加大吗？",
        relation="口径分歧",
        hypothesis=f"{focus}但 {y} 至 {z} 年协议工资增速，平摊一次性支付后提高 {headline:g} 个百分点，未平摊时并未加快。{order}",
        alternative=f"两份材料都来自欧央行。支付时间和样本构成可能影响结果，雇员覆盖率分别为 {v['coverage_now']:g}% 和 {cover:g}%。",
        support=f"{z} 年覆盖率超过 {cover:g}% 后，两个口径都显示 {z} 年增速更高。",
        weaken=f"覆盖率提高后，未平摊增速仍不高于 {y} 年。",
        next=f"下次工资跟踪更新时，再比较 {y} 与 {z} 年的已知协议。",
    )


def _funding(day, rates, policies, old):
    if not policies or not rates:
        return
    policy, latest = policies[-1], rates[-1]
    if (
        _days(day, latest["day"]) > 6
        or not 0 < _days(latest["day"], policy["day"]) <= 21
    ):
        return
    if old and old["origin"][0] == policy["id"]:
        t = old["test"]
        anchor = next((r for r in rates if r["day"] == t["day"]), None)
        after = [r for r in rates if r["day"] > t["day"]][:3]
        rows = [policy] + ([anchor] if anchor else []) + after
        if len(rows) < 2:
            return
        if _days(after[-1]["day"] if after else day, t["day"]) > 8:
            return _review(
                old, rows, "已过期", "缺少紧接观察日的三个有效日，停止判断。"
            )
        if len(after) < 3:
            return _review(
                old,
                rows,
                _PENDING,
                f"已取得 {len(after)} 个后续有效日，等满三个再判断。",
            )
        if not all(_numbers(row, "tail", "change") for row in after):
            return
        wide = sum(
            r["values"]["tail"] > t["limit"] and abs(r["values"]["change"]) <= 2
            for r in after
        )
        quiet = sum(r["values"]["tail"] <= t["limit"] for r in after)
        state = "支持" if quiet == 3 else ("削弱" if wide >= 2 else "证据混合")
        note = "、".join(f"{r['values']['tail']:g}" for r in after)
        return _review(
            old,
            rows,
            state,
            f"随后三个有效日的利差为 {note} 个基点。利差超线且 SOFR 变动小的有 {wide} 天。",
        )
    if not _numbers(latest, "tail", "threshold", "rate"):
        return
    v = latest["values"]
    limit = v["threshold"]
    if v["tail"] > limit:
        return
    before = next(
        (r for r in reversed(rates) if 0 <= _days(policy["day"], r["day"]) <= 3), None
    )
    if not before or not _numbers(before, "rate"):
        return
    move = round(100 * (v["rate"] - before["values"]["rate"]))
    if abs(move) <= 2:
        return
    decision = "美联储公布决议"
    if _numbers(policy, "change"):
        change = policy["values"]["change"]
        if change:
            decision = f"美联储决定{'上调' if change > 0 else '下调'}目标区间 {abs(change):g} 个基点"
    tail = f"第 99 百分位最新高出 SOFR {v['tail']:g} 个基点"
    if _numbers(before, "tail"):
        tail = f"第 99 百分位与 SOFR 的利差从 {before['values']['tail']:g} 变为 {v['tail']:g} 个基点"
    return _new(
        "us-funding",
        day,
        [policy, before, latest],
        {"day": latest["day"], "limit": limit},
        title="美联储决议后，高价回购与一般交易的利差会扩大吗？",
        relation="利率传导",
        hypothesis=f"{decision}。从 {before['day'][5:]} 到 {latest['day'][5:]}，SOFR 变动 {move:+d} 个基点，{tail}。若只是利率整体调整，利差就不应持续扩大。",
        alternative="抵押品供求和月末资金安排也会影响回购。SOFR 与联邦基金利率属于不同市场。",
        support=f"随后三个有效日，高价端利差均不超过 {limit:g} 个基点（本次观察前 60 个有效日的第 90 百分位）。",
        weaken=f"三天中至少两天利差高于 {limit:g} 个基点，且当天 SOFR 变动不超过 2 个基点。",
        next=f"核对纽约联储 {latest['day']} 之后三个有效日的回购数据。",
    )


def _jobs(day, jobs, policies, old):
    if not jobs or not policies:
        return
    j, policy = jobs[-1], policies[-1]
    if not _numbers(j, "total3", "temp3", "months"):
        return
    v = j["values"]
    rows = [policy, j]
    if old and j["day"] == old["test"]["day"]:
        return _review(old, rows, _PENDING, "仍是同一统计月，修订不当作新月份。")
    if old and 28 <= _days(j["day"], old["test"]["day"]) <= 31:
        if old.get("method") != "ex-temp-v1":
            return _review(
                old,
                rows,
                "待复核",
                "原判据未区分临时用工与其他岗位，保留原版，另行建题。",
            )
        verdict, explanation = jobs_verdict(v)
        state = {
            "support": "支持",
            "weaken": "削弱",
            "mixed": "证据混合",
            "missing": "资料不足",
        }[verdict]
        return _review(
            old,
            rows,
            state,
            f"{explanation}。新一期三个月变动率为非农 {v['total3']:+.2f}%、临时就业 {v['temp3']:+.2f}%，仍可能修订。",
        )
    if not (
        _numbers(policy, "change")
        and policy["values"]["change"] > 0
        and 0 <= _days(policy["day"], j["day"]) <= 31
    ):
        return
    if not j.get("comparison") or v["months"] < 2 or not v["temp3"] < 0 < v["total3"]:
        return
    return _new(
        "us-jobs",
        day,
        rows,
        {"day": j["day"]},
        method="ex-temp-v1",
        title="加息前已有用工分化，疲软会扩散到非农总量吗？",
        relation="用工与利率",
        hypothesis=f"加息决议前的统计期内，临时就业三个月变动 {v['temp3']:+.2f}%，非农合计 {v['total3']:+.2f}%。若融资成本压制招聘，企业可能先少用临时工。这次决定无法解释此前的变化。",
        alternative="临时就业是非农的分项，行业调整也能造成分化。同一版数据回看，后续可能修订。",
        support="下月临时工、非农总量及剔除临时工后的就业三个月变动率均为负。",
        weaken="下月临时就业与总量均未降，或仅临时就业降而其余未降。",
        next="下一期美国就业报告，沿用三个月窗口。",
    )


def connect(entries: list[dict], previous: list[dict], as_of: str) -> list[dict]:
    """Use only dated, verifiable pairs with a predefined economic question."""
    visible = sorted(
        (r for r in entries if _visible(r, as_of)), key=lambda r: (r["day"], r["id"])
    )
    prior = {
        r["id"]: r
        for r in previous
        if r.get("test") and r["as_of"] <= r.get("through", r["as_of"]) <= as_of
    }

    def series(source, metric, area):
        by_day = {}
        for r in visible:
            if (r.get("source"), r.get("metric"), r.get("region")) != (
                source,
                metric,
                area,
            ):
                continue
            if metric == "policy" and r.get("kind") != "major":
                continue
            key = r["day"]
            if key in by_day and by_day[key]["values"] != r["values"]:
                return []  # conflicting editions cannot be resolved by input order
            by_day[key] = r
        return list(by_day.values())

    # Recheck the wage premise against the *original* policy even after a
    # newer policy replaced it in the short official RSS feed. The archived
    # observation is context, never fresh corroboration.
    wages = series("ecb", "wages", "欧元区")
    policies = series("ecb", "policy", "欧元区")
    wage_prior = prior.get("eu-wages")
    if wage_prior and wages and wages[-1]["day"] > wage_prior["test"]["day"]:
        anchor = next(
            (
                r
                for r in entries
                if r.get("id") == wage_prior["origin"][0]
                and r["day"] <= as_of
                and r["source"] == "ecb"
                and r["metric"] == "policy"
            ),
            None,
        )
        if anchor:
            policies = [anchor]
    fed = series("fed", "policy", "美国")
    cards = [
        _prices(
            as_of,
            series("nbs", "breadth", "中国"),
            series("nbs", "ppi", "中国"),
            prior.get("cn-prices"),
        ),
        _wages(
            as_of,
            wages,
            policies,
            prior.get("eu-wages"),
        ),
        _funding(as_of, series("nyfed", "sofr", "美国"), fed, prior.get("us-funding")),
        _jobs(as_of, series("bls", "jobs", "美国"), fed, prior.get("us-jobs")),
    ]
    links = []
    by_id = {r["id"]: r for r in [*policies, *visible]}
    used = set()
    for card in cards:
        if not card:
            continue
        ids = card["evidence"]
        urls = {by_id[i]["urls"][0].split("#")[0].split("?")[0] for i in ids}
        # Several SOFR dates share one series endpoint. They are observations
        # within a single leg, never treated as independent corroboration.
        if used.intersection(ids) or len(set(ids)) != len(ids) or len(urls) < 2:
            continue
        # A correction can change the premises. Show the original question
        # against the revised rows without awarding another observation.
        if card.get("revised") or (
            card["id"] in prior
            and prior[card["id"]]["origin"] == card["origin"]
            and any(
                by_id[i].get("badge") == "修订" for i in card["origin"] if i in by_id
            )
        ):
            card = dict(
                card,
                revised=True,
                state="待复核",
                update="原始依据有修订，保留原题和门槛，需与首期留档核对。",
            )
        links.append(dict(card, through=as_of))
        used.update(ids)
    return links[:3]
