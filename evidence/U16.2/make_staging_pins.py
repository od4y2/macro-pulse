"""U16.2 independent staging dataset pins (read-only; no secrets printed).

Computes EVERY dataset-specific expected value the browser smoke harness
asserts, INDEPENDENTLY of app rendering: the staging query service (:8001) is
paginated to exhaustion (limit<=500 + X-Total-Count) and cross-checked against
read-only SELECTs on the staging DB. Numeric display formatting (cards,
revision deltas) is re-implemented here in exact Decimal(repr(...)) arithmetic
mirroring the documented conventions; the U07/U08 paired sample + OLS reference
reuse the documented independent data-layer path (views.pairing +
numpy.polyfit(cov=True) + a numerically integrated Student-t quantile), exactly
as evidence/U08/make_regression_pins.py did for the frozen-local pins.

No DB writes anywhere (SELECT only). No secrets printed (the DSN is never
echoed). Run:
    PYTHONPATH=src ~/venvs/mp-dev/bin/python evidence/U16.2/make_staging_pins.py
"""

from __future__ import annotations

import json
import math
import os
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext

import numpy as np
from sqlalchemy import create_engine, text

from macropulse.catalog import CATALOG
from macropulse.views import pairing

API = "http://127.0.0.1:8001"
# Read-only staging DSN. NEVER printed (credentials stay out of every output).
DSN = "postgresql+psycopg://macropulse:macropulse@127.0.0.1:5435/staging"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "staging-pins.json")

# The staging dash process advertises this non-secret alias (verified via its
# environment); the sentinel panel reads MACROPULSE_DB_ALIAS from that process.
STAGING_ALIAS = "staging-local"

HEADLINE = ("gdp_real_growth", "cpi_inflation", "unemployment_rate", "policy_rate")
PERCENT_UNITS = {
    "percent",
    "percent_per_year",
    "percent_per_annum",
    "percent_gross",
    "percent_of_adults",
    "percent_of_gdp",
}
UNIT_DISPLAY = {
    "percent": "%",
    "percent_per_year": "% per year",
    "percent_per_annum": "% per annum",
    "percent_gross": "% gross",
    "percent_of_adults": "% of adults",
    "percent_of_gdp": "% of GDP",
    "per_100_people": "per 100 people",
    "billions_chained_2017_usd_saar": "bn chained 2017 USD, SAAR",
    "constant_local_currency": "constant LCU",
}
SHORT_NAMES = {
    "gdp_real_growth": "Real GDP growth",
    "cpi_inflation": "Consumer price inflation",
    "unemployment_rate": "Unemployment rate",
    "policy_rate": "Short-term policy rate",
}
SOURCE_SYSTEM_NAMES = {"world_bank": "World Bank", "fred": "FRED", "ilostat": "ILOSTAT"}
FREQ_STEP_MONTHS = {"monthly": 1, "quarterly": 3, "annual": 12}
OBSERVED_PERIODS_LIST_MAX = 10
CATALOG_BY_ID = {ind.indicator_id: ind for ind in CATALOG}


# --- API pagination (to exhaustion) ------------------------------------------


def fetch(
    indicator: str, country: str | None = None, latest: bool = True
) -> list[dict]:
    rows: list[dict] = []
    offset = 0
    while True:
        q = {"indicator_id": indicator, "limit": "500", "offset": str(offset)}
        if country:
            q["country_iso3"] = country
        if latest:
            q["latest_vintage"] = "true"
        url = f"{API}/observations?{urllib.parse.urlencode(q)}"
        with urllib.request.urlopen(url, timeout=30) as r:
            total = int(r.headers.get("x-total-count") or 0)
            page = json.load(r)
        rows.extend(page)
        offset += len(page)
        if not page or (total and offset >= total) or (not total and len(page) < 500):
            break
    rows.sort(key=lambda r: r["period"])
    return rows


def fetch_countries() -> list[str]:
    rows: list[dict] = []
    offset = 0
    while True:
        url = f"{API}/countries?{urllib.parse.urlencode({'limit': '500', 'offset': str(offset)})}"
        with urllib.request.urlopen(url, timeout=30) as r:
            total = int(r.headers.get("x-total-count") or 0)
            page = json.load(r)
        rows.extend(page)
        offset += len(page)
        if not page or (total and offset >= total) or (not total and len(page) < 500):
            break
    return [c["iso3"] for c in rows]


# --- independent display formatting (exact Decimal(repr) mirrors) ------------


def unit_display(unit: str) -> str:
    return UNIT_DISPLAY.get(unit, unit.replace("_", " "))


def display_value(value: float) -> str:
    if not math.isfinite(value):
        return repr(value)
    if value == 0:
        return "0"
    with localcontext() as ctx:
        ctx.prec = 60
        quantized = Decimal(repr(value)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    if quantized == 0:
        return "<0.01" if value > 0 else ">-0.01"
    return f"{quantized:f}".rstrip("0").rstrip(".") or "0"


def _diff(latest: float, prior: float) -> Decimal | None:
    if not (math.isfinite(latest) and math.isfinite(prior)):
        return None
    return Decimal(repr(latest)) - Decimal(repr(prior))


def change_display(latest: float, prior: float, unit: str) -> str:
    suffix = "pp" if unit in PERCENT_UNITS else unit_display(unit)
    diff = _diff(latest, prior)
    if diff is None:
        return "not comparable (non-finite value)"
    if diff == 0:
        return f"0 {suffix}"
    sign = "+" if diff > 0 else "-"
    return f"{sign}{display_value(float(abs(diff)))} {suffix}"


def source_label(source: dict) -> str:
    system = source.get("system") or "unknown"
    name = SOURCE_SYSTEM_NAMES.get(system, system)
    code = source.get("code") or "no code"
    return f"{name} {code}"


def _months_between(prior: str, current: str) -> int:
    a, b = date.fromisoformat(prior), date.fromisoformat(current)
    return (b.year - a.year) * 12 + (b.month - a.month)


def consecutive_periods(prior: str, current: str, frequency: str) -> bool:
    a, b = date.fromisoformat(prior), date.fromisoformat(current)
    return (
        _months_between(prior, current) == FREQ_STEP_MONTHS[frequency]
        and a.day == b.day
    )


def latest_observed(rows: list[dict]) -> dict | None:
    valued = [r for r in rows if r.get("value") is not None]
    if not valued:
        return None
    return max(valued, key=lambda r: (r["period"], r.get("vintage") or ""))


def consecutive_prior(latest: dict, rows: list[dict]) -> dict | None:
    priors = [
        r
        for r in rows
        if r.get("value") is not None
        and r["period"] < latest["period"]
        and consecutive_periods(r["period"], latest["period"], latest["frequency"])
    ]
    if not priors:
        return None
    return max(priors, key=lambda r: (r["period"], r.get("vintage") or ""))


def card_for(country: str, indicator: str) -> dict:
    """One headline card {label, value, caption} in the app's exact format."""
    label = SHORT_NAMES[indicator]
    rows = fetch(indicator, country)
    latest = latest_observed(rows)
    if latest is None:
        if rows:
            newest = max(rows, key=lambda r: r["period"])
            reason = newest.get("missing_reason") or "no reason recorded"
            caption = (
                f"No observed value in the latest vintage: {len(rows)} served "
                f"periods, all missing (newest {newest['period']}: {reason})."
            )
        else:
            entry = CATALOG_BY_ID.get(indicator)
            countries = getattr(
                getattr(entry, "primary_source", None), "countries", None
            )
            note = (
                " The catalog covers " + ", ".join(countries) + " only."
                if countries
                else ""
            )
            caption = "No observations served for this economy." + note
        return {"label": label, "value": "Unavailable", "caption": caption}
    value = f"{display_value(latest['value'])} {unit_display(latest['unit'])}"
    prior = consecutive_prior(latest, rows)
    if prior is None:
        caption = (
            f"{latest['period']} · No observed period exactly one frequency "
            "step before the latest - no comparison across gaps."
        )
    else:
        diff = _diff(latest["value"], prior["value"])
        direction = (
            None
            if diff is None
            else "up"
            if diff > 0
            else "down"
            if diff < 0
            else "unchanged"
        )
        cd = change_display(latest["value"], prior["value"], latest["unit"])
        caption = f"{latest['period']} · {cd} vs {prior['period']} ({direction})"
    return {"label": label, "value": value, "caption": caption}


# --- independent expectation helpers (mirror the harness reference) ----------


def valued_periods(rows: list[dict]) -> set[str]:
    return {r["period"] for r in rows if r["value"] is not None}


def common_period(indicator: str, countries: list[str]) -> str | None:
    sets = [valued_periods(fetch(indicator, c)) for c in countries]
    if not sets:
        return None
    common = sorted(p for p in sets[0] if all(p in s for s in sets))
    return common[-1] if common else None


def latest_available(indicator: str, country: str) -> str | None:
    o = [r for r in fetch(indicator, country) if r["value"] is not None]
    if not o:
        return None
    return max(o, key=lambda r: (r["period"], r["vintage"]))["period"]


def expected_bridges(rows: list[dict]) -> list[dict]:
    idx = [i for i, r in enumerate(rows) if r["value"] is not None]
    pairs = []
    for k in range(len(idx) - 1):
        a, b = idx[k], idx[k + 1]
        if b > a + 1:
            pairs.append(
                {
                    "x": [rows[a]["period"], rows[b]["period"]],
                    "y": [rows[a]["value"], rows[b]["value"]],
                }
            )
    return pairs


def indexed_expectation(indicator: str, countries: list[str]) -> dict:
    per = {c: fetch(indicator, c) for c in countries}

    def val_at(c: str, p: str):
        r = next((x for x in per[c] if x["period"] == p), None)
        return r["value"] if r else None

    sets = [valued_periods(per[c]) for c in countries]
    common = sorted(p for p in sets[0] if all(p in s for s in sets))
    bases = [
        p
        for p in common
        if all(val_at(c, p) is not None and val_at(c, p) > 0 for c in countries)
    ]
    base = bases[0] if bases else None
    base_values = {c: val_at(c, base) for c in countries} if base else {}
    traces = []
    for c in countries:
        rows = per[c]
        ys = [
            None
            if r["value"] is None
            else 100.0
            if r["period"] == base
            else (100.0 * r["value"]) / base_values[c]
            for r in rows
        ]
        traces.append(
            {
                "country": c,
                "xs": [r["period"] for r in rows],
                "raw": [r["value"] for r in rows],
                "ys": ys,
            }
        )
    return {"bases": bases, "base": base, "baseValues": base_values, "traces": traces}


# --- independent revision-chain engine (U09) ---------------------------------


def build_chains(rows: list[dict]) -> list[dict]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for o in rows:
        groups[(o["country_iso3"], o["indicator_id"], o["unit"], o["period"])].append(o)
    chains = []
    for (country, indicator, unit, period), members in groups.items():
        points = sorted(
            members,
            key=lambda r: (r["vintage"], r["release_time"], r["retrieval_time"]),
        )
        first, latest = points[0], points[-1]
        n = len(points)
        delta = None
        if n == 1:
            status = "single_vintage"
        elif first["value"] is None or latest["value"] is None:
            status = "no_comparable"
        else:
            diff = _diff(latest["value"], first["value"])
            if diff is None:
                status = "no_comparable"
            else:
                status, delta = "ok", float(diff)
        chains.append(
            {
                "country": country,
                "indicator": indicator,
                "unit": unit,
                "period": period,
                "n": n,
                "status": status,
                "delta": delta,
                "first_value": first["value"],
                "latest_value": latest["value"],
                "source": latest["source"],
            }
        )
    chains.sort(key=lambda c: (c["period"], c["country"], c["indicator"]))
    return chains


def revision_pins(rows: list[dict]) -> dict:
    chains = build_chains(rows)
    n_multi = sum(1 for c in chains if c["n"] > 1)
    vintages = sorted({r["vintage"] for r in rows})
    multi_periods = sorted(c["period"] for c in chains if c["n"] > 1)
    ok = [c for c in chains if c["delta"] is not None]
    unavailable = [c for c in chains if c["delta"] is None]
    multi_vintage = {}
    for c in chains:
        if c["n"] > 1:
            rev = (
                change_display(c["latest_value"], c["first_value"], c["unit"])
                if c["status"] == "ok"
                else {
                    "no_comparable": "not comparable (missing endpoint)",
                    "empty": "unavailable (no stored vintage)",
                }.get(c["status"], "")
            )
            multi_vintage[c["period"]] = {
                "vintages": str(c["n"]),
                "status": c["status"],
                "revision": rev,
                "deltaRepr": repr(c["delta"]) if c["delta"] is not None else "",
            }
    if ok:
        bar = {
            "traces": 1,
            "x": [c["period"] for c in ok],
            "y": [c["delta"] for c in ok],
            "customdata": [
                [c["period"], repr(c["delta"]), c["status"], source_label(c["source"])]
                for c in ok
            ],
        }
    else:
        bar = {"traces": 0}
    n_ok, n_un = len(ok), len(unavailable)
    ok_word = "period" if n_ok == 1 else "periods"
    un_word = "period" if n_un == 1 else "periods"
    bar_needles = [f"Plotted {n_ok} {ok_word} with a comparable revision"]
    if n_un:
        detail = (
            " (" + ", ".join(c["period"] for c in unavailable) + ")"
            if n_un <= OBSERVED_PERIODS_LIST_MAX
            else " (each named in the history table)"
        )
        bar_needles.append(
            f"Unavailable {n_un} {un_word} - named, never plotted as zero{detail}"
        )
    n_groups = len(chains)
    sum_vintages = sum(c["n"] for c in chains)
    period_word = "period" if n_groups == 1 else "periods"
    vintage_word = "vintage" if sum_vintages == 1 else "vintages"
    history_needle = (
        f"Coverage {n_groups} {period_word} · {sum_vintages} stored {vintage_word}"
    )
    # The always-rendered disclosures (REVISION_NOTE + FIRST_STORED_NOTE). The
    # single-vintage / no-multivintage needles render ONLY when n_multi == 0.
    disclosure = [
        "latest stored value minus the earliest comparable stored value",
        "not a causal effect",
        "not a confirmed first release",
        "retrieval proxy",
    ]
    if n_multi == 0:
        disclosure += [
            "a revision is unavailable, not zero",
            "revision needs at least 2 stored vintages",
        ]
    return {
        "nMulti": n_multi,
        "nVintages": len(vintages),
        "disclosureNeedles": disclosure,
        "noMultivintageAlert": "No observation period has more than one stored vintage"
        if n_multi == 0
        else None,
        "coverageVisible": n_multi == 0,
        "singleVintage": {
            "vintages": "1",
            "status": "single_vintage",
            "revision": "unavailable (single vintage)",
            "deltaRepr": "",
        },
        "multiVintage": multi_vintage,
        "multiPeriods": multi_periods,
        "bar": bar,
        "summaryOkNeedle": f"{n_ok} with a comparable revision (status ok)"
        if n_multi
        else None,
        "barCaptionNeedles": bar_needles if n_multi else [],
        "historyCaptionNeedle": history_needle if n_multi else None,
        "step1Name": (
            "cpi-multi-vintage-ok-chains-bar-identity+named-unavailable"
            if n_multi
            else "cpi-single-vintage-unavailable-not-zero-empty-bar+coverage-alternative"
        ),
        "step4Name": (
            "revision-csv-export-per-point-ok-delta-repr"
            if n_multi
            else "revision-csv-export-per-point-unavailable-delta-empty"
        ),
    }


# --- confirmed-release counting (U10/U12/U14) --------------------------------


def _parse_utc(stamp: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def confirmed_count(rows: list[dict]) -> int:
    n = 0
    for r in rows:
        rel, ret = _parse_utc(r["release_time"]), _parse_utc(r["retrieval_time"])
        if rel is not None and ret is not None and rel != ret:
            n += 1
    return n


def three_point(rows: list[dict], period: str) -> dict:
    group = [r for r in rows if r["period"] == period]
    index: dict[str, datetime] = {}
    for o in group:
        rel, ret = _parse_utc(o["release_time"]), _parse_utc(o["retrieval_time"])
        if rel is None or ret is None or rel == ret:
            continue
        v = o["vintage"]
        if v not in index or rel > index[v]:
            index[v] = rel
    release_dates = sorted({dt.date() for dt in index.values()})
    first_release = release_dates[0]

    def verdict(cutoff: date | None):
        avail = [
            (o, index[o["vintage"]])
            for o in group
            if o["vintage"] in index
            and (cutoff is None or index[o["vintage"]].date() <= cutoff)
        ]
        if not avail:
            return None
        sel, _dt = max(
            avail, key=lambda p: (p[1], p[0]["vintage"], p[0]["retrieval_time"])
        )
        return sel

    sel_first = verdict(first_release)
    first_value = sel_first["value"]
    revision_cutoff = release_dates[-1]
    for d in release_dates[1:]:
        cand = verdict(d)
        cv = cand["value"] if cand else None
        if (
            first_value is not None
            and cv is not None
            and Decimal(repr(cv)) != Decimal(repr(first_value))
        ):
            revision_cutoff = d
            break
    sel_rev = verdict(revision_cutoff)
    rev_value = sel_rev["value"]
    delta = float(Decimal(repr(rev_value)) - Decimal(repr(first_value)))
    return {
        "firstValue": repr(first_value),
        "firstDate": first_release.isoformat(),
        "revValue": repr(rev_value),
        "revDate": revision_cutoff.isoformat(),
        "delta": f"{delta:+.3f}",
    }


# --- U08 independent OLS reference (numpy + numeric Student-t) ---------------

_T_CACHE: dict[int, float] = {}


def t_ppf_975_numeric(df: int) -> float:
    if df in _T_CACHE:
        return _T_CACHE[df]
    logc = (
        math.lgamma((df + 1) / 2) - math.lgamma(df / 2) - 0.5 * math.log(df * math.pi)
    )
    c = math.exp(logc)
    grid = np.linspace(0.0, 60.0, 600001)
    pdf = c * (1.0 + grid * grid / df) ** (-(df + 1) / 2)
    cum = np.concatenate(([0.0], np.cumsum((pdf[1:] + pdf[:-1]) / 2 * np.diff(grid))))
    val = float(np.interp(0.475, cum, grid))
    _T_CACHE[df] = val
    return val


def ols_reference(xs: list[float], ys: list[float]) -> dict:
    x = np.asarray(xs, dtype=float)
    y = np.asarray(ys, dtype=float)
    n = len(x)
    if n < 2:
        return {"n": n, "status": "insufficient_n"}
    coef, cov = np.polyfit(x, y, 1, cov=True)
    slope, intercept = float(coef[0]), float(coef[1])
    se = float(math.sqrt(cov[0, 0]))
    r = float(np.corrcoef(x, y)[0, 1])
    yhat = intercept + slope * x
    sse = float(np.sum((y - yhat) ** 2))
    sst = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - sse / sst if sst > 0 else None
    df = n - 2
    out = {
        "n": n,
        "df": df,
        "slope": slope,
        "intercept": intercept,
        "r": r,
        "r2": r2,
        "se": se,
    }
    sxx = float(np.sum((x - x.mean()) ** 2))
    if sxx == 0:
        out["status"] = "constant_x"
        return out
    if sst == 0:
        out["status"] = "constant_y"
        return out
    if df < 1:
        out["status"] = "insufficient_df"
        return out
    t = t_ppf_975_numeric(df)
    out["ciLow"] = slope - t * se
    out["ciHigh"] = slope + t * se
    out["status"] = "ok"
    return out


def pair_sample(
    x_ind: str,
    y_ind: str,
    mode: str,
    lag: int,
    xt: str,
    yt: str,
    agg: str | None,
    countries: list[str],
):
    x_obs = fetch(x_ind, None)
    y_obs = fetch(y_ind, None)
    return pairing.build_pair_sample(
        x_obs,
        y_obs,
        x_indicator=x_ind,
        y_indicator=y_ind,
        mode=mode,
        lag_steps=lag,
        x_transform=xt,
        y_transform=yt,
        aggregation=agg,
        country_order=countries,
    )


def window_subset(points, start: int, end: int):
    return [p for p in points if start <= int(p.y_period[:4]) <= end]


# --- main --------------------------------------------------------------------


def main() -> None:
    registered = fetch_countries()
    print(f"registered ({len(registered)}): {registered}")

    # U04 cards.
    usa_cards = [card_for("USA", i) for i in HEADLINE]
    bra_cards = [card_for("BRA", i) for i in HEADLINE]
    for c in usa_cards:
        print(f"USA card {c['label']}: {c['value']} | {c['caption']}")
    for c in bra_cards:
        print(f"BRA card {c['label']}: {c['value']} | {c['caption']}")

    # Survey (BRA account sparse Findex).
    bra_acc = fetch("account_ownership_pct", "BRA")
    waves = [r["period"] for r in bra_acc if r["value"] is not None]
    grid_periods = len(bra_acc)
    observed_values = len(waves)
    bridges_per_country = len(expected_bridges(bra_acc))
    total_bridges = sum(
        len(expected_bridges(fetch("account_ownership_pct", c))) for c in registered
    )
    mex_bridges = expected_bridges(fetch("account_ownership_pct", "MEX"))
    mex_endpoints = [b["x"] for b in mex_bridges]
    survey = {
        "observedValues": observed_values,
        "gridPeriods": grid_periods,
        "sourceGaps": grid_periods - observed_values,
        "waves": waves,
        "bridgesPerCountry": bridges_per_country,
        "totalBridges": total_bridges,
        "mexEndpoints": mex_endpoints,
        "fullHistoryStart": bra_acc[0]["period"],
        "fullHistoryEnd": bra_acc[-1]["period"],
    }
    print(f"survey: {survey}")

    # U05 comparison pins.
    covered = [
        c for c in registered if valued_periods(fetch("account_ownership_pct", c))
    ]
    default_selection = covered[:3]
    cpi_latest_entries = {c: latest_available("cpi_inflation", c) for c in registered}
    other_cpi = {
        p for c, p in cpi_latest_entries.items() if c != "USA" and p is not None
    }
    assert len(other_cpi) == 1, f"non-USA cpi latest periods differ: {other_cpi}"
    gdp_usa = fetch("gdp_real_growth", "USA")
    gdp_first = gdp_usa[0]["period"]
    assert gdp_usa[0]["value"] is None, (
        "USA gdp first period must be the pinned missing cell"
    )
    u05 = {
        "defaultSelection": default_selection,
        "accountCommonPeriod": common_period("account_ownership_pct", registered),
        "cpiCommonPeriod": common_period("cpi_inflation", registered),
        "usaCpiLatest": cpi_latest_entries["USA"],
        "otherCpiLatest": next(iter(other_cpi)),
        "policyLatest": common_period("policy_rate", ["USA"]),
        "gdpFirstPeriod": gdp_first,
    }
    print(f"u05: {u05}")

    # U06 indexed pins.
    acc_exp = indexed_expectation("account_ownership_pct", default_selection)
    trio = default_selection
    # gapPeriod: a BRA null grid period that is null-or-absent for every trio member.
    per_trio = {
        c: {r["period"]: r["value"] for r in fetch("account_ownership_pct", c)}
        for c in trio
    }
    gap_period = next(
        r["period"]
        for r in bra_acc
        if r["value"] is None
        and r["period"] > waves[0]
        and all(per_trio[c].get(r["period"]) is None for c in trio)
    )
    bra_hand_period = waves[-1]
    bra_base_val = acc_exp["baseValues"]["BRA"]
    bra_hand_val = next(r["value"] for r in bra_acc if r["period"] == bra_hand_period)
    bra_indexed = (100.0 * bra_hand_val) / bra_base_val
    net_exp = indexed_expectation("internet_users_pct", ["BRA", "CHN"])
    net_per = {
        c: {r["period"]: r["value"] for r in fetch("internet_users_pct", c)}
        for c in ("BRA", "CHN")
    }
    net_common = sorted(
        valued_periods(fetch("internet_users_pct", "BRA"))
        & valued_periods(fetch("internet_users_pct", "CHN"))
    )
    zero_bases = [
        p for p in net_common if min(net_per["BRA"][p], net_per["CHN"][p]) <= 0
    ]
    u06 = {
        "accountBase": acc_exp["base"],
        "accountBases": acc_exp["bases"],
        "gapPeriod": gap_period,
        "braHandPeriod": bra_hand_period,
        "bra2024Indexed": bra_indexed,
        "altBase": acc_exp["bases"][1],
        "internetBase": net_exp["base"],
        "internetExcludedZeroBase": zero_bases[0],
    }
    print(f"u06: {u06}")

    # U07 paired-sample pins (documented independent data-layer path).
    phillips = pair_sample(
        "unemployment_rate",
        "cpi_inflation",
        "time_series",
        0,
        "level",
        "level",
        None,
        ["USA"],
    )
    ph_pts = sorted(phillips.points, key=lambda p: p.y_period)
    ph_hand = next(p for p in ph_pts if p.y_period == "2024-01-01")
    lag1 = pair_sample(
        "unemployment_rate",
        "cpi_inflation",
        "time_series",
        1,
        "level",
        "level",
        None,
        ["USA"],
    )
    lag1_pts = sorted(lag1.points, key=lambda p: p.y_period)
    okun = pair_sample(
        "gdp_real_growth",
        "unemployment_rate",
        "time_series",
        0,
        "level",
        "pp_change",
        None,
        ["USA"],
    )
    okun_hand = next(p for p in okun.points if p.y_period == "2025-01-01")
    policy = pair_sample(
        "policy_rate",
        "cpi_inflation",
        "time_series",
        0,
        "level",
        "level",
        "annual_mean",
        ["USA"],
    )
    pol2024 = next(p for p in policy.points if p.y_period == "2024-01-01")
    pol1960 = next(p for p in policy.points if p.y_period == "1960-01-01")
    fi = pair_sample(
        "internet_users_pct",
        "account_ownership_pct",
        "cross_section",
        0,
        "level",
        "level",
        None,
        registered,
    )
    fi_common = fi.points[0].y_period
    fi_usa = next(p for p in fi.points if p.country_iso3 == "USA")
    u07 = {
        "phillipsCount": len(ph_pts),
        "phillipsHand": {
            "period": ph_hand.y_period,
            "x": ph_hand.x_value,
            "y": ph_hand.y_value,
            "xVintage": ph_hand.x_vintage,
            "yVintage": ph_hand.y_vintage,
        },
        "lag1Count": len(lag1_pts),
        "lag1First": {"y": lag1_pts[0].y_period, "x": lag1_pts[0].x_period},
        "okunCount": len(okun.points),
        "okunHand": {
            "period": okun_hand.y_period,
            "y": okun_hand.y_value,
            "x": okun_hand.x_value,
        },
        "policyCount": len(policy.points),
        "policyHand2024": {
            "period": pol2024.y_period,
            "x": pol2024.x_value,
            "n": pol2024.x_aggregation_n,
            "quality": pol2024.x_quality_grade,
            "evidence": pol2024.x_evidence_label,
        },
        "policyHand1960": {
            "period": pol1960.y_period,
            "x": pol1960.x_value,
            "n": pol1960.x_aggregation_n,
        },
        "fiCount": len(fi.points),
        "fiCommon": fi_common,
        "fiUsa": {"x": fi_usa.x_value, "y": fi_usa.y_value},
        "reversedWindow": {"start": "2024-01-01", "end": "1991-01-01"},
    }
    print(
        f"u07: phillips={u07['phillipsCount']} lag1={u07['lag1Count']} okun={u07['okunCount']} "
        f"policy={u07['policyCount']} fi={u07['fiCount']}@{fi_common}"
    )

    # U08 regression pins (numpy + numeric-t on the Phillips sample).
    xs = [p.x_value for p in ph_pts]
    ys = [p.y_value for p in ph_pts]
    years = [int(p.y_period[:4]) for p in ph_pts]
    full = ols_reference(xs, ys)
    real_full = {
        "n": full["n"],
        "df": full["df"],
        "status": full["status"],
        "slope": full["slope"],
        "intercept": full["intercept"],
        "r": full["r"],
        "r2": full["r2"],
        "se": full["se"],
        "ciLow": full["ciLow"],
        "ciHigh": full["ciHigh"],
    }
    latest_year = max(years)
    real_windows = []
    for a, b in [(1990, 2007), (2008, 2019), (2020, latest_year)]:
        sub = window_subset(ph_pts, a, b)
        ref = ols_reference([p.x_value for p in sub], [p.y_value for p in sub])
        wy = [int(p.y_period[:4]) for p in sub]
        cov = f"{min(wy)}-{max(wy)}" if wy else "none"
        real_windows.append(
            {
                "label": f"{a}-{b}",
                "coverage": cov,
                "n": ref["n"],
                "df": ref["df"],
                "status": ref["status"],
                "slope": ref["slope"],
                "ciLow": ref["ciLow"],
                "ciHigh": ref["ciHigh"],
                "r2": ref["r2"],
            }
        )
    edit_sub = window_subset(ph_pts, 2021, latest_year)
    u08 = {
        "realFull": real_full,
        "realWindows": real_windows,
        "windowEdit": {
            "startYear": 2021,
            "label": f"2021-{latest_year}",
            "n": len(edit_sub),
        },
        "window3Start": 2020,
    }
    print(
        f"u08 full: n={real_full['n']} slope={real_full['slope']!r} status={real_full['status']}"
    )
    for w in real_windows:
        print(
            f"u08 window {w['label']}: cov={w['coverage']} n={w['n']} slope={w['slope']!r}"
        )

    # U09 revision pins (independent chain engine).
    cpi_all = fetch("cpi_inflation", "USA", latest=False)
    gdp_all = fetch("gdp_real_growth", "USA", latest=False)
    cpi_pins = revision_pins(cpi_all)
    gdp_chains = build_chains(gdp_all)
    gdp_n_multi = sum(1 for c in gdp_chains if c["n"] > 1)
    gdp_ok = [c for c in gdp_chains if c["delta"] is not None]
    gdp_pins = {
        "nMulti": gdp_n_multi,
        "nVintages": len({r["vintage"] for r in gdp_all}),
        "singleVintage": {
            "status": "single_vintage",
            "revision": "unavailable (single vintage)",
        },
        "multiVintage": {},
        "bar": {
            "traces": 1,
            "x": [c["period"] for c in gdp_ok],
            "y": [c["delta"] for c in gdp_ok],
            "customdata": [
                [c["period"], repr(c["delta"]), c["status"], source_label(c["source"])]
                for c in gdp_ok
            ],
        }
        if gdp_ok
        else {"traces": 0},
        "coverageVisible": gdp_n_multi == 0,
    }
    print(
        f"u09 cpi: nMulti={cpi_pins['nMulti']} nVintages={cpi_pins['nVintages']} "
        f"barTraces={cpi_pins['bar']['traces']} coverageVisible={cpi_pins['coverageVisible']}"
    )
    print(f"u09 gdp: nMulti={gdp_pins['nMulti']} nVintages={gdp_pins['nVintages']}")

    # U10 / U12 confirmed-release pins.
    cpi_confirmed = confirmed_count(cpi_all)
    gdp_confirmed = confirmed_count(gdp_all)
    u10 = {
        "cpiConfirmedCount": cpi_confirmed,
        "archiveState": "unavailable"
        if cpi_confirmed == 0
        else "available-or-incomplete",
        "chartTraces": 0,
        "historyStatus": "no_confirmed_release",
        "confirmedDisplay": "unavailable",
        "nConfirmed": str(cpi_confirmed),
        "nAvailable": "0",
        "headlineAvailability": "unavailable",
        "headlineConfirmedDisplay": "unavailable (no confirmed release date)",
        "unavailableAlert": "History is UNAVAILABLE",
        "archiveUnavailableNeedle": "Archive unavailable",
        "unavailableSeriesNeedle": "Unavailable series",
    }
    u12 = {
        "gdpConfirmedCount": gdp_confirmed,
        "gdpArchiveState": "unavailable"
        if gdp_confirmed == 0
        else "available-or-incomplete",
        "unavailableAlert": "History is UNAVAILABLE",
    }
    assert cpi_confirmed == 0 and gdp_confirmed == 0, (
        "staging cpi/gdp must stay unconfirmed"
    )
    print(f"u10 cpiConfirmed={cpi_confirmed} u12 gdpConfirmed={gdp_confirmed}")

    # U14 GDPC1 three-point + archive cutoffs.
    gdpc1 = fetch("gdp_real_level_usa", "USA", latest=False)
    tp = three_point(gdpc1, "2024-01-01")
    vintages = sorted({r["vintage"] for r in gdpc1})
    archive_before = (date.fromisoformat(vintages[0]) - timedelta(days=1)).isoformat()
    u14 = {
        "threePointPeriod": "2024-01-01",
        **tp,
        "archiveBefore": archive_before,
        "archiveToday": date.today().isoformat(),
    }
    print(f"u14: {u14}")

    # U15 GDP levels common base.
    gdp_exp = indexed_expectation("gdp_real_level", ["USA", "CHN"])
    assert len(gdp_exp["bases"]) >= 10, "USA+CHN must share >=10 common bases"
    u15 = {"gdpBase": gdp_exp["base"], "minCommonBases": 10}
    print(f"u15: {u15} (actual common bases {len(gdp_exp['bases'])})")

    # Sentinel + read-only SQL cross-checks.
    eng = create_engine(DSN)
    with eng.connect() as conn:
        sql_count = conn.execute(
            text("SELECT count(*) FROM normalized_observations")
        ).scalar()
        sql_head = conn.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar()
        # Cross-check API pagination exhaustion against the DB for USA cpi.
        sql_cpi = conn.execute(
            text(
                "SELECT count(*) FROM normalized_observations "
                "WHERE country_iso3='USA' AND indicator_id='cpi_inflation'"
            )
        ).scalar()
        sql_cpi_multi = conn.execute(
            text(
                "SELECT count(*) FROM (SELECT period FROM normalized_observations "
                "WHERE country_iso3='USA' AND indicator_id='cpi_inflation' "
                "GROUP BY period HAVING count(*) > 1) t"
            )
        ).scalar()
        sql_conf = conn.execute(
            text(
                "SELECT indicator_id, count(*) FILTER (WHERE release_time <> retrieval_time) "
                "FROM normalized_observations WHERE country_iso3='USA' "
                "AND indicator_id IN ('cpi_inflation','gdp_real_growth','gdp_real_level_usa') "
                "GROUP BY indicator_id ORDER BY indicator_id"
            )
        ).all()
    eng.dispose()
    assert sql_cpi == len(cpi_all), f"API cpi rows {len(cpi_all)} != SQL {sql_cpi}"
    assert sql_cpi_multi == cpi_pins["nMulti"], (
        f"API cpi multi {cpi_pins['nMulti']} != SQL {sql_cpi_multi}"
    )
    conf_map = {row[0]: row[1] for row in sql_conf}
    assert conf_map.get("cpi_inflation", 0) == cpi_confirmed
    assert conf_map.get("gdp_real_growth", 0) == gdp_confirmed
    print(
        f"SQL cross-check: count={sql_count} head={sql_head} cpi_rows={sql_cpi} "
        f"cpi_multi={sql_cpi_multi} confirmed={conf_map}"
    )
    sentinel = {
        "alias": STAGING_ALIAS,
        "normalizedObservations": int(sql_count),
        "alembicHead": str(sql_head),
    }

    pins = {
        "usaCards": usa_cards,
        "braCards": bra_cards,
        "diagnosticsUrl": "127.0.0.1:8001",
        "registered": registered,
        "survey": survey,
        "u05": u05,
        "u06": u06,
        "u07": u07,
        "u08": u08,
        "u09": {"cpi": cpi_pins, "gdp": gdp_pins},
        "u10": u10,
        "u12": u12,
        "u14": u14,
        "u15": u15,
        "sentinel": sentinel,
    }
    with open(OUT, "w") as f:
        json.dump(pins, f, indent=2)
        f.write("\n")
    print(f"\nWROTE {OUT}")


if __name__ == "__main__":
    main()
