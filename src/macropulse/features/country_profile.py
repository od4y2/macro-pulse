"""Country Profiles, registered through the shared boundary (U16.6).

Pure module: NO streamlit / plotly / DB import at import (pinned by a
fresh-subprocess test), mirroring ``features.research_cases``. A Country
Profile lets a visitor understand ONE economy and compare it to a peer
without rebuilding a query. This boundary adds NO new data logic and never
reimplements a statistic: every figure is shaped by REUSING the pinned pure
engines (``views.assembly`` / ``labels`` / ``overview`` / ``naming`` /
``annual_comparison`` / ``gdp_levels`` and ``metrics.transforms.percent_change``)
and enveloped in the shared ``FeatureResult``.

The dashboard fetches served rows ONCE per economy
(``fetch_observations(api_url, None, iso3, vintage_mode="latest")`` - a cache
hit with the detailed Country view) and passes the flat list to the builders,
which filter by ``indicator_id`` / ``country_iso3`` internally.

Governance carried into every profile:

- the snapshot's ``latest_value`` is the latest OBSERVED row's RAW exact value
  (``overview.latest_observed``); a NULL tail row never wins. Missing / stale /
  unavailable are NAMED with reasons, never imputed or zero-filled; undefined
  estimates stay ``None``.
- the prior change is COMPARABLE: a survey-wave prior is the prior WAVE (not
  the prior calendar year), every other prior is exactly one frequency step
  back (``overview.consecutive_prior`` - no comparison across gaps). The change
  number is unit-aware: percentage POINTS (``overview._diff`` /
  ``overview.change_display``) for the percent family (``overview.PERCENT_UNITS``),
  and a relative PERCENT change (``metrics.transforms.percent_change``) for any
  other unit - the two semantics are different numbers, never conflated.
- a peer comparison happens at ONE COMMON date only (``latest_common_period``
  / ``latest_common_complete_year``) - never a ranking on different dates.
  Cross-currency constant-LCU levels are REFUSED as levels (empty values) and
  the guard offers ``gdp_real_growth`` or the common-base INDEXED path; monthly
  rates use the complete-year annual mean (``annual_comparison``); same-unit
  annual rates use the level. No common period yields an explicit reason plus a
  supported alternative indicator and EMPTY values - never a fabricated figure.
- ``parameters`` record the canonical request so a result is reproducible and
  cacheable by its full query.

The real ``country`` entity kind is registered by ``build_default_profile_registry``;
a test-only SECOND kind (``peer_bloc``, a group of REAL panel economies)
registers through ``register()`` alone and reuses the same presentation - no
edit to the catalog, the scope, the navigation core or the schema.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from macropulse.catalog import CATALOG
from macropulse.features.result import FeatureResult
from macropulse.metrics.transforms import percent_change
from macropulse.scope import COUNTRIES
from macropulse.views import annual_comparison, assembly, labels, overview
from macropulse.views.gdp_levels import GDP_RELATIVE_GROWTH_NOTE
from macropulse.views.naming import display_name, unit_display
from macropulse.views.overview import source_label, source_url

# Closed capability vocabulary for profile entity kinds (what the shell
# renders). A kind may not request an unsupported capability through this
# boundary - it is refused at registration, never silently rendered.
KNOWN_PROFILE_CAPABILITIES = frozenset(
    {
        "dated_snapshot",
        "section_trends",
        "coverage_panel",
        "definitions",
        "evidence_link",
        "peer_comparison",
        "coverage_explanation",
    }
)

COUNTRY_PROFILE_FEATURE_ID = "country_profile"
PEER_COMPARISON_FEATURE_ID = "peer_comparison"

# Presentation convention: the snapshot sparkline window keeps the last N
# SERVED periods (NULL gaps included, so a survey wave renders its gaps).
RECENT_VALUES_WINDOW = 10


@dataclass(frozen=True)
class ProfileSection:
    """One named group of indicators in the profile (economy-aware membership).

    ``indicator_ids`` are the SUPPORTED members for the economy the adapter
    resolved; USA-only indicators are listed only for the USA. The snapshot
    still names a USA-only indicator as an explicit ``unavailable`` row in its
    home section for a non-USA economy (never a value).
    """

    id: str
    label: str
    indicator_ids: tuple[str, ...]


@dataclass(frozen=True)
class ProfileEntityKind:
    """One registered profile entity kind: stable identity + how the shell renders it.

    ``resolver`` maps an entity id to ``{"economies": [iso3, ...], "label": str}``
    using REAL panel economies only (never a fake ISO3). ``widget_namespace``
    prefixes the kind's Streamlit widget keys so two kinds never collide; it
    defaults to ``country-profile-<id>``.
    """

    id: str
    label: str
    order: int
    capabilities: frozenset[str]
    resolver: Callable[..., dict]
    widget_namespace: str = ""

    def __post_init__(self) -> None:
        if not self.widget_namespace:
            object.__setattr__(self, "widget_namespace", f"country-profile-{self.id}")


class ProfileEntityKindRegistry:
    """An explicit, ordered collection of profile entity-kind descriptors.

    Mirrors ``features.research_cases.ResearchCaseRegistry`` exactly: rejects a
    duplicate id, an empty / non-string id, and any capability outside
    ``KNOWN_PROFILE_CAPABILITIES`` (an unsupported capability is refused at
    registration, never silently rendered).
    """

    def __init__(self) -> None:
        self._kinds: dict[str, ProfileEntityKind] = {}

    def register(self, descriptor: ProfileEntityKind) -> ProfileEntityKind:
        """Register one kind; refuse duplicates and unsupported capabilities."""
        if not isinstance(descriptor.id, str) or not descriptor.id:
            raise ValueError("profile entity kind id must be a non-empty string")
        if descriptor.id in self._kinds:
            raise ValueError(f"duplicate profile entity kind id {descriptor.id!r}")
        unsupported = descriptor.capabilities - KNOWN_PROFILE_CAPABILITIES
        if unsupported:
            raise ValueError(
                "unsupported capabilities for profile entity kind "
                f"{descriptor.id!r}: {sorted(unsupported)}"
            )
        self._kinds[descriptor.id] = descriptor
        return descriptor

    def get(self, kind_id: str) -> ProfileEntityKind:
        """Look up a registered kind by its stable id (KeyError if absent)."""
        return self._kinds[kind_id]

    def has(self, kind_id: str) -> bool:
        return kind_id in self._kinds

    def ids(self) -> tuple[str, ...]:
        """Registered ids in registration order."""
        return tuple(self._kinds)

    def ordered(self) -> tuple[ProfileEntityKind, ...]:
        """Descriptors sorted by their declared order."""
        return tuple(sorted(self._kinds.values(), key=lambda d: d.order))

    def __len__(self) -> int:
        return len(self._kinds)


# --- catalog / scope anchors (single source of truth, never re-typed) -----------

_CATALOG_BY_ID = {ind.indicator_id: ind for ind in CATALOG}
_COUNTRY_BY_ISO3 = {c.iso3: c for c in COUNTRIES}
_REGISTERED_ISO3 = frozenset(_COUNTRY_BY_ISO3)

# The full section layout (every catalog indicator, in profile order). The
# adapter filters USA-only members out of ``sections_for`` for a non-USA
# economy; the snapshot still names them as explicit unavailable rows.
_SECTION_LAYOUT: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("output", "Output", ("gdp_real_growth", "gdp_real_level", "gdp_real_level_usa")),
    ("prices", "Prices", ("cpi_inflation",)),
    (
        "labour",
        "Labour",
        (
            "unemployment_rate",
            "youth_unemployment_rate",
            "neet_rate",
            "tertiary_enrollment",
        ),
    ),
    ("monetary", "Monetary", ("policy_rate", "policy_rate_international")),
    (
        "structural",
        "Structural",
        (
            "internet_users_pct",
            "mobile_subscriptions_per100",
            "account_ownership_pct",
            "digital_payments_made_pct",
            "health_expenditure_pct_gdp",
        ),
    ),
)
_SECTION_BY_INDICATOR = {
    indicator_id: section_id
    for section_id, _label, ids in _SECTION_LAYOUT
    for indicator_id in ids
}
_LAYOUT_IDS = tuple(_SECTION_BY_INDICATOR)

# Catalog-anchored economy-specific assumptions (the adapter owns these).
_USA_ONLY = frozenset({"policy_rate", "gdp_real_level_usa"})
_SURVEY_WAVES = frozenset({"account_ownership_pct", "digital_payments_made_pct"})
_CROSS_CURRENCY_LEVEL = "gdp_real_level"


class CountryProfileAdapter:
    """ALL economy-specific profile assumptions, in one pure place.

    No I/O, no clock, no streamlit: every method is a deterministic function of
    the economy / indicator id and the locked catalog + scope. The builders
    consult the adapter instead of hard-coding which economy shows which rate,
    which indicators are survey waves, and which levels are cross-currency.
    """

    def sections_for(self, economy: str) -> tuple[ProfileSection, ...]:
        """The profile sections with economy-aware SUPPORTED membership.

        USA-only indicators (``policy_rate`` FEDFUNDS, ``gdp_real_level_usa``
        GDPC1) are members only for the USA; every other economy's monetary
        section shows ``policy_rate_international`` (BIS) only. The snapshot
        still names the excluded USA-only indicators as unavailable rows.
        """
        sections: list[ProfileSection] = []
        for section_id, label, ids in _SECTION_LAYOUT:
            kept = tuple(i for i in ids if i not in _USA_ONLY or economy == "USA")
            sections.append(
                ProfileSection(id=section_id, label=label, indicator_ids=kept)
            )
        return tuple(sections)

    def rate_indicator_for(self, economy: str) -> str:
        """The headline policy-rate convention: USA FEDFUNDS, else BIS."""
        return "policy_rate" if economy == "USA" else "policy_rate_international"

    def is_survey_wave(self, indicator_id: str) -> bool:
        """True for the triennial Findex/g20 survey waves (not continuous annual)."""
        return indicator_id in _SURVEY_WAVES

    def is_cross_currency_level(self, indicator_id: str) -> bool:
        """True for constant-LCU GDP levels (NOT comparable across currencies)."""
        return indicator_id == _CROSS_CURRENCY_LEVEL

    def unavailable_reason(self, indicator_id: str, economy: str) -> str | None:
        """Why a USA-only indicator is unavailable for ``economy``, else None.

        Anchored in the catalog's USA-only coverage; names the supported
        alternative. A supported indicator returns None (never a guessed reason).
        """
        if indicator_id not in _USA_ONLY or economy == "USA":
            return None
        if indicator_id == "policy_rate":
            return (
                "policy_rate (FRED FEDFUNDS) covers the USA only; for "
                f"{economy} use policy_rate_international (BIS WS_CBPOL, a "
                "distinct national instrument - never interchangeable)."
            )
        return (
            "gdp_real_level_usa (FRED GDPC1) is a USA-only quarterly SAAR level; "
            f"for {economy} use gdp_real_growth (annual %) or gdp_real_level "
            "(constant LCU, indexed for comparison)."
        )

    def comparable_indicators(self, economy: str) -> tuple[str, ...]:
        """The supported indicator ids for ``economy`` (the compare-selector pool).

        Section order; USA-only indicators are excluded for a non-USA economy.
        ``gdp_real_level`` is a supported indicator, but the peer guard REFUSES
        its raw cross-currency level and offers ``gdp_real_growth`` / the
        common-base indexed path instead (never a raw size comparison).
        """
        return tuple(
            indicator_id
            for section in self.sections_for(economy)
            for indicator_id in section.indicator_ids
        )


# --- shared helpers (projections of the pinned engines, never a second truth) ----


def _as_of_date(as_of: date | str) -> date:
    """Normalize the caller's as-of to a ``date`` (ISO string accepted)."""
    if isinstance(as_of, date):
        return as_of
    return date.fromisoformat(str(as_of))


def _catalog_source(indicator_id: str) -> dict:
    entry = _CATALOG_BY_ID.get(indicator_id)
    if entry is None:
        return {"system": "", "code": ""}
    return {"system": entry.primary_source.system, "code": entry.primary_source.code}


def _indicator_name(indicator_id: str, indicator_by_id: dict[str, dict]) -> str:
    meta = indicator_by_id.get(indicator_id) or {}
    entry = _CATALOG_BY_ID.get(indicator_id)
    full = meta.get("name") or (entry.name if entry is not None else indicator_id)
    return display_name(indicator_id, full)


def _indicator_frequency(indicator_id: str, rows: list[dict]) -> str:
    if rows:
        return rows[0]["frequency"]
    entry = _CATALOG_BY_ID.get(indicator_id)
    return entry.frequency if entry is not None else ""


def _rows_for(observations: list[dict], indicator_id: str, economy: str) -> list[dict]:
    """The served rows for one indicator + economy (the builder filters internally)."""
    return [
        o
        for o in observations
        if o["indicator_id"] == indicator_id and o["country_iso3"] == economy
    ]


def _no_data_freshness() -> dict:
    """The ``labels.freshness_summary`` no_data shape (nothing observed)."""
    return {
        "last_observed": None,
        "age_months": None,
        "age_steps": None,
        "days_since_retrieval": None,
        "state": "no_data",
    }


def _freshness_for(
    rows: list[dict], economy: str, indicator_id: str, as_of: date
) -> dict:
    """The pinned freshness row for this economy + indicator, or no_data."""
    for f in labels.freshness_summary(rows, as_of):
        if f["country_iso3"] == economy and f["indicator_id"] == indicator_id:
            return f
    return _no_data_freshness()


def _missing_reason(rows: list[dict], indicator_id: str) -> str:
    """Name a supported-but-unobserved series (mirrors ``overview_cards``)."""
    if rows:
        newest = max(rows, key=lambda r: r["period"])
        reason = newest.get("missing_reason") or "no reason recorded"
        return (
            f"No observed value in the latest vintage: {len(rows)} served "
            f"periods, all missing (newest {newest['period']}: {reason})."
        )
    entry = _CATALOG_BY_ID.get(indicator_id)
    note = ""
    countries = getattr(getattr(entry, "primary_source", None), "countries", None)
    if countries:
        note = " The catalog covers " + ", ".join(countries) + " only."
    return "No observations served for this economy." + note


def _stale_reason(latest_period: str, freshness: dict, as_of: date) -> str:
    age = freshness.get("age_steps")
    age_text = f"{age:.4g}" if age is not None else "unknown"
    return (
        f"Last observed {latest_period} is {age_text} frequency steps before "
        f"as_of {as_of.isoformat()} (lagging at >= {labels.FRESHNESS_LAG_STEPS} "
        "steps); the value is shown but flagged stale."
    )


def _change_for(
    latest: dict, rows: list[dict], indicator_id: str, adapter: CountryProfileAdapter
) -> tuple[dict | None, str | None]:
    """The COMPARABLE prior change: prior WAVE for a survey, else one step back.

    Reuses ``overview.latest_observed`` / ``overview.consecutive_prior`` for the
    prior, then a UNIT-AWARE change number: percentage POINTS for the percent
    family (``overview._diff`` / ``overview.change_display``) and a relative
    PERCENT change for any other unit (``metrics.transforms.percent_change``).
    No new statistic is invented. Returns ``(change_dict, reason)``; the dict is
    None when no comparable prior exists or the change is undefined (zero /
    non-finite prior) - the reason names why, never a fabricated change.
    """
    if adapter.is_survey_wave(indicator_id):
        prior_rows = [
            r for r in rows if r["value"] is not None and r["period"] < latest["period"]
        ]
        prior = overview.latest_observed(prior_rows)
        basis = "wave"
        no_prior_reason = (
            "No earlier survey wave is observed - no prior-wave comparison "
            "(waves are triennial, never a prior-calendar-year change)."
        )
    else:
        try:
            prior = overview.consecutive_prior(latest, rows)
        except ValueError as exc:
            return None, f"No comparison made: {exc}"
        basis = "consecutive"
        no_prior_reason = (
            "No observed period exactly one frequency step before the latest - "
            "no comparison across gaps."
        )
    if prior is None:
        return None, no_prior_reason

    latest_value, prior_value, unit = latest["value"], prior["value"], latest["unit"]
    if unit in overview.PERCENT_UNITS:
        semantics = "pp"
        diff = overview._diff(latest_value, prior_value)
        number = None if diff is None else float(diff)
    else:
        semantics = "percent"
        if (
            not (math.isfinite(latest_value) and math.isfinite(prior_value))
            or prior_value == 0
        ):
            number = None
        else:
            number = percent_change(latest_value, prior_value)
    if number is None:
        return None, (
            "No comparable change: the latest/prior value is non-finite or the "
            "prior is zero (a relative % change is undefined)."
        )
    if semantics == "pp":
        display = overview.change_display(latest_value, prior_value, unit)
    else:
        sign = "+" if number > 0 else "-" if number < 0 else ""
        display = f"{sign}{overview.display_value(abs(number))} %"
    direction = "up" if number > 0 else "down" if number < 0 else "unchanged"
    change = {
        "prior_period": prior["period"],
        "prior_value": prior_value,
        "value": number,
        "display": display,
        "direction": direction,
        "basis": basis,
        "unit_semantics": semantics,
    }
    return change, None


def _recent_values(rows: list[dict]) -> list[dict]:
    """The last ``RECENT_VALUES_WINDOW`` served periods, raw values (None kept).

    Gaps stay gaps: the renderer feeds ``[r["value"] for r in recent_values]``
    to ``views.sparkline.sparkline`` so a missing period is a gap marker, never
    an interpolated point.
    """
    recent = sorted(rows, key=lambda r: r["period"])[-RECENT_VALUES_WINDOW:]
    return [{"period": r["period"], "value": r["value"]} for r in recent]


def _survey_note(indicator_id: str) -> str | None:
    """The metadata-gated survey-wave label (``labels.survey_wave_note``), or None."""
    entry = _CATALOG_BY_ID.get(indicator_id)
    if entry is None:
        return None
    return labels.survey_wave_note(
        {
            "coverage": entry.primary_source.coverage,
            "comparability_notes": entry.comparability_notes,
            "limitations": entry.limitations,
        }
    )


def _snapshot_row(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    catalog_by_id: dict,
    *,
    indicator_id: str,
    section_id: str,
    economy: str,
    as_of: date,
    adapter: CountryProfileAdapter,
) -> dict:
    """One snapshot row for one indicator (raw value, comparable change, named state)."""
    catalog = catalog_by_id or _CATALOG_BY_ID
    entry = catalog.get(indicator_id)
    meta = indicator_by_id.get(indicator_id)
    rows = _rows_for(observations, indicator_id, economy)
    survey = adapter.is_survey_wave(indicator_id)

    unavailable = adapter.unavailable_reason(indicator_id, economy)
    latest = None
    if unavailable is not None:
        status, reason = "unavailable", unavailable
    elif meta is None:
        status, reason = "unavailable", "Not registered in the query service."
    else:
        latest = overview.latest_observed(rows)
        if latest is None:
            status, reason = "missing", _missing_reason(rows, indicator_id)
        else:
            freshness = _freshness_for(rows, economy, indicator_id, as_of)
            if freshness["state"] == "lagging":
                status = "stale"
                reason = _stale_reason(latest["period"], freshness, as_of)
            else:
                status, reason = "ok", None

    ref = latest or (max(rows, key=lambda r: r["period"]) if rows else None)
    unit = ref["unit"] if ref is not None else (entry.unit if entry else "")
    frequency = (
        ref["frequency"] if ref is not None else (entry.frequency if entry else "")
    )
    src = ref["source"] if ref is not None else _catalog_source(indicator_id)
    freshness = _freshness_for(rows, economy, indicator_id, as_of)
    coverage = assembly.coverage_counts(rows, [economy])[0]

    change, change_reason = (
        _change_for(latest, rows, indicator_id, adapter)
        if latest is not None
        else (None, None)
    )
    return {
        "indicator_id": indicator_id,
        "name": _indicator_name(indicator_id, indicator_by_id),
        "section": section_id,
        "unit": unit,
        "frequency": frequency,
        "survey_wave": survey,
        "source": source_label(src),
        "source_url": source_url(src),
        "latest_period": latest["period"] if latest is not None else None,
        "latest_value": latest["value"] if latest is not None else None,
        "prior_period": change["prior_period"] if change else None,
        "prior_value": change["prior_value"] if change else None,
        "change": change,
        "change_reason": change_reason,
        "recent_values": _recent_values(rows),
        "freshness": freshness,
        "status": status,
        "reason": reason,
        "coverage": coverage,
        "survey_note": _survey_note(indicator_id) if survey else None,
    }


# --- public builders -------------------------------------------------------------


def build_profile_snapshot(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    catalog_by_id: dict,
    *,
    economy: str,
    as_of: date | str,
    data_version: str,
    adapter: CountryProfileAdapter | None = None,
) -> list[dict]:
    """One dated snapshot row per catalog indicator, in section order.

    Supported indicators get a data row (``ok`` / ``stale`` / ``missing``); a
    USA-only indicator on a non-USA economy (or an indicator not registered in
    the query service) gets an explicit ``unavailable`` row with its reason -
    never a value. ``latest_value`` is the RAW exact latest observation; the
    prior change is comparable (survey-wave prior = prior WAVE, unit-aware pp
    vs %); ``recent_values`` feeds the sparkline; ``freshness`` / ``coverage``
    are the pinned engines' projections. ``data_version`` is the caller's cache
    dimension (carried in ``build_country_profile``'s parameters).
    """
    adapter = adapter or CountryProfileAdapter()
    as_of_d = _as_of_date(as_of)
    rows: list[dict] = []
    for section_id, _label, ids in _SECTION_LAYOUT:
        for indicator_id in ids:
            rows.append(
                _snapshot_row(
                    observations,
                    indicator_by_id,
                    catalog_by_id,
                    indicator_id=indicator_id,
                    section_id=section_id,
                    economy=economy,
                    as_of=as_of_d,
                    adapter=adapter,
                )
            )
    return rows


def build_profile_coverage(
    rows_by_indicator: dict[str, list[dict]], country_order: list[str]
) -> list[dict]:
    """Per (indicator, country) coverage counts, reusing ``assembly.coverage_counts``.

    One flat row per indicator + country: ``{"indicator_id", ...}`` plus the
    engine's observed / missing / source_no_data / no_record / total_periods /
    first_observed / last_observed. The two kinds of missing stay distinct; a
    country with no rows keeps its (all-missing) row - never silently dropped.
    """
    out: list[dict] = []
    for indicator_id, rows in rows_by_indicator.items():
        for counts in assembly.coverage_counts(rows, country_order):
            out.append({"indicator_id": indicator_id, **counts})
    return out


def _alternative_indicator(
    observations: list[dict],
    economy: str,
    peer: str,
    adapter: CountryProfileAdapter,
    exclude: str,
) -> str | None:
    """A supported alternative indicator for both economies (a real catalog id).

    Scans the comparable pool in section order, skipping ``exclude`` and the
    cross-currency levels the peer guard refuses. Prefers an id that DOES share
    a common basis in the served rows (a common observed period for annual
    rates, a common complete year for monthly rates); when none overlaps it
    still names the first supported id so the visitor has a concrete next step
    (serve its rows to compare). None only when the pair shares no supported
    indicator at all - never a fabricated id.
    """
    peer_pool = set(adapter.comparable_indicators(peer))
    pool = [
        i
        for i in adapter.comparable_indicators(economy)
        if i in peer_pool and i != exclude and not adapter.is_cross_currency_level(i)
    ]
    countries = [economy, peer]
    for indicator_id in pool:
        rows = [
            o
            for o in observations
            if o["indicator_id"] == indicator_id and o["country_iso3"] in countries
        ]
        if not rows:
            continue
        if _indicator_frequency(indicator_id, rows) == "monthly":
            if (
                annual_comparison.latest_common_complete_year(rows, countries)
                is not None
            ):
                return indicator_id
        elif assembly.latest_common_period(rows, countries) is not None:
            return indicator_id
    return pool[0] if pool else None


def _alternative_text(
    observations: list[dict],
    economy: str,
    peer: str,
    adapter: CountryProfileAdapter,
    exclude: str,
) -> str:
    alt = _alternative_indicator(observations, economy, peer, adapter, exclude)
    if alt is None:
        return (
            "No supported alternative indicator for this pair; change the "
            "economy/peer selection."
        )
    return (
        f"Supported alternative: {alt} (a supported indicator for {economy} and "
        f"{peer}; serve overlapping periods to compare)."
    )


def _peer_envelope(
    *,
    name: str,
    economy: str,
    peer: str,
    indicator_id: str,
    as_of: date,
    transform: str | None,
    common_period: str | None,
    bars: list[dict],
    warnings: list[str],
    exclusions: list[str],
    rows: list[dict],
) -> FeatureResult:
    """The shared FeatureResult envelope for one peer comparison (one place)."""
    units = sorted({o["unit"] for o in rows})
    provenance: list[dict] = []
    for country in (economy, peer):
        crows = [o for o in rows if o["country_iso3"] == country]
        src = crows[0]["source"] if crows else _catalog_source(indicator_id)
        provenance.append(
            {
                "country": country,
                "indicator_id": indicator_id,
                "source": source_label(src),
                "source_url": source_url(src) or "",
                "n_rows": len(crows),
                "max_vintage": max((o["vintage"] for o in crows), default=None),
            }
        )
    if bars:
        values_text = ", ".join(f"{b['country']}={b['value']!r}" for b in bars)
        finding = (
            f"{economy} vs {peer} on {name} at common period {common_period}: "
            f"{values_text} ({unit_display(bars[0]['unit'])})."
        )
    else:
        finding = (
            f"{economy} vs {peer} on {name}: no common-period comparison is drawn."
        )
    limitation = (
        "Descriptive comparison at one common date, not a ranking or score of "
        "merit; missing is named, never zero-filled, and no value is fabricated."
    )
    if transform == "annual_mean":
        limitation += " " + annual_comparison.ANNUAL_MEAN_DEFINITION
    return FeatureResult(
        feature_id=PEER_COMPARISON_FEATURE_ID,
        values=bars,
        text_summary=f"{finding} {limitation}",
        units=units,
        provenance=provenance,
        dates=[common_period] if common_period else [],
        warnings=warnings,
        exclusions=exclusions,
        parameters={
            "economy": economy,
            "peer": peer,
            "indicator_id": indicator_id,
            "as_of": as_of.isoformat(),
            "transform": transform,
            "common_period": common_period,
            "n_bars": len(bars),
        },
    )


def build_peer_comparison(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    catalog_by_id: dict,
    *,
    economy: str,
    peer: str,
    indicator_id: str,
    as_of: date | str,
    adapter: CountryProfileAdapter | None = None,
) -> FeatureResult:
    """Compare ``economy`` to ``peer`` on one indicator at ONE COMMON date.

    Guards (each refuses with a named reason + a supported alternative and
    EMPTY values, never a fabricated figure): peer identity (peer != economy,
    both registered), USA-only / unsupported indicator, mixed units,
    cross-currency constant-LCU levels, and no common basis. The compatible
    transformation is chosen by the adapter + frequency: ``level`` for same-unit
    annual rates, ``annual_mean`` for monthly rates (complete calendar years
    only). Cross-currency ``gdp_real_level`` is REFUSED as a raw level (different
    national currencies are never compared as size); the guard offers
    ``gdp_real_growth`` or the common-base INDEXED path (rendered by the
    Comparison view via ``views.indexing``, not by this builder). Bars are read
    at the common date only - never a ranking on different dates.
    """
    adapter = adapter or CountryProfileAdapter()
    as_of_d = _as_of_date(as_of)
    countries = [economy, peer]
    rows = [
        o
        for o in observations
        if o["indicator_id"] == indicator_id and o["country_iso3"] in countries
    ]
    name = _indicator_name(indicator_id, indicator_by_id)

    def refuse(reason: str, alternative: str | None = None) -> FeatureResult:
        warnings = [reason]
        if alternative:
            warnings.append(alternative)
        return _peer_envelope(
            name=name,
            economy=economy,
            peer=peer,
            indicator_id=indicator_id,
            as_of=as_of_d,
            transform=None,
            common_period=None,
            bars=[],
            warnings=warnings,
            exclusions=[indicator_id],
            rows=rows,
        )

    # --- peer identity -------------------------------------------------------
    if peer == economy:
        return refuse(
            f"Peer must differ from the profile economy ({economy}); a "
            "self-comparison is not a peer comparison."
        )
    unregistered = [c for c in countries if c not in _REGISTERED_ISO3]
    if unregistered:
        return refuse(
            f"Unregistered economy {', '.join(unregistered)}: the panel is closed "
            "(scope.COUNTRIES); a comparison needs two registered economies."
        )

    # --- supported-indicator guard (USA-only / unknown) ----------------------
    for country in countries:
        reason = adapter.unavailable_reason(indicator_id, country)
        if reason is not None:
            return refuse(
                reason,
                _alternative_text(observations, economy, peer, adapter, indicator_id),
            )
    peer_pool = set(adapter.comparable_indicators(peer))
    if (
        indicator_id not in adapter.comparable_indicators(economy)
        or indicator_id not in peer_pool
    ):
        return refuse(
            f"{indicator_id} is not a supported comparable indicator for "
            f"{economy} and {peer}.",
            _alternative_text(observations, economy, peer, adapter, indicator_id),
        )

    # --- mixed-units guard ---------------------------------------------------
    units = {o["unit"] for o in rows}
    if len(units) > 1:
        return refuse(
            f"{labels.mixed_units_message(units)} Served unit tokens: "
            f"{', '.join(sorted(units))}."
        )

    warnings: list[str] = []
    frequency = _indicator_frequency(indicator_id, rows)

    # --- compatible transformation + common basis ----------------------------
    if adapter.is_cross_currency_level(indicator_id):
        # Constant-LCU levels are in DIFFERENT national currencies: never a raw
        # cross-country size comparison. Refuse with empty values and offer the
        # supported relative-growth / indexed alternatives (named, not drawn).
        return refuse(
            f"{indicator_id} is a constant-LCU level in different national "
            "currencies: raw levels are never compared across economies as size. "
            "Compare relative growth instead - gdp_real_growth (annual %), or the "
            "common-base INDEXED path (index base = 100) in the Comparison view. "
            + GDP_RELATIVE_GROWTH_NOTE
        )
    elif frequency == "monthly":
        transform = "annual_mean"
        year = annual_comparison.latest_common_complete_year(rows, countries)
        if year is None:
            return refuse(
                annual_comparison.no_common_annual_message(rows, countries),
                _alternative_text(observations, economy, peer, adapter, indicator_id),
            )
        common_period = str(year)
        bars = annual_comparison.common_annual_bars(rows, countries, year)
        coverage = annual_comparison.annual_incompatible_coverage(rows, countries)
        if coverage:
            warnings.append(annual_comparison.annual_coverage_note(coverage))
        warnings.append(annual_comparison.ANNUAL_MEAN_DEFINITION)
    else:
        transform = "level"
        common_period = assembly.latest_common_period(rows, countries)
        if common_period is None:
            return refuse(
                f"{indicator_id}: no common observed period for {economy} and "
                f"{peer} (latest_common_period is None); a comparison across "
                "different dates would mislead, so no values are drawn.",
                _alternative_text(observations, economy, peer, adapter, indicator_id),
            )
        bars = assembly.common_period_bars(rows, countries, common_period)

    # --- staleness disclosure (the common date may still be lagging) ----------
    for f in labels.freshness_summary(rows, as_of_d):
        if f["state"] == "lagging":
            warnings.append(
                f"{f['country_iso3']} {indicator_id}: last observed "
                f"{f['last_observed']} is lagging ({f['age_steps']:.4g} frequency "
                f"steps before as_of {as_of_d.isoformat()})."
            )

    return _peer_envelope(
        name=name,
        economy=economy,
        peer=peer,
        indicator_id=indicator_id,
        as_of=as_of_d,
        transform=transform,
        common_period=common_period,
        bars=bars,
        warnings=warnings,
        exclusions=[],
        rows=rows,
    )


def build_country_profile(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    catalog_by_id: dict,
    *,
    economy: str,
    as_of: date | str,
    data_version: str,
    peer: str | None = None,
    compare_indicator: str | None = None,
    adapter: CountryProfileAdapter | None = None,
    entity_kind: str = "country",
) -> FeatureResult:
    """The full Country Profile envelope: snapshot + coverage (+ peer comparison).

    ``values`` concatenates the snapshot rows (each carries ``status``), the
    coverage rows (each carries ``observed`` / ``country``) and, when ``peer``
    AND ``compare_indicator`` are given, the comparison bars (each carries
    ``value`` / ``period`` / ``country``). ``text_summary`` is one dated snapshot
    sentence + a limitation; ``warnings`` name every stale / missing /
    unavailable series plus the comparison reasons; ``exclusions`` name the
    unsupported indicators; ``parameters`` carry the canonical request.
    """
    adapter = adapter or CountryProfileAdapter()
    as_of_d = _as_of_date(as_of)
    snapshot = build_profile_snapshot(
        observations,
        indicator_by_id,
        catalog_by_id,
        economy=economy,
        as_of=as_of_d,
        data_version=data_version,
        adapter=adapter,
    )
    sections = adapter.sections_for(economy)
    rows_by_indicator = {
        indicator_id: _rows_for(observations, indicator_id, economy)
        for indicator_id in _LAYOUT_IDS
    }
    coverage = build_profile_coverage(rows_by_indicator, [economy])
    values: list[dict] = [*snapshot, *coverage]

    warnings: list[str] = []
    exclusions: list[str] = []
    for row in snapshot:
        if row["status"] != "ok":
            warnings.append(f"{row['name']} ({row['indicator_id']}): {row['reason']}")
        if row["status"] == "unavailable":
            exclusions.append(row["indicator_id"])

    comparison: FeatureResult | None = None
    if peer is not None and compare_indicator is not None:
        comparison = build_peer_comparison(
            observations,
            indicator_by_id,
            catalog_by_id,
            economy=economy,
            peer=peer,
            indicator_id=compare_indicator,
            as_of=as_of_d,
            adapter=adapter,
        )
        values.extend(comparison.values)
        warnings.extend(comparison.warnings)
        exclusions.extend(comparison.exclusions)
    exclusions = list(dict.fromkeys(exclusions))

    n_served = sum(1 for r in snapshot if r["status"] in ("ok", "stale"))
    n_unavailable = sum(
        1 for r in snapshot if r["status"] in ("missing", "unavailable")
    )

    units = sorted({r["unit"] for r in snapshot if r["unit"]})
    dates = sorted({r["latest_period"] for r in snapshot if r["latest_period"]})
    if comparison is not None:
        units = sorted(set(units) | set(comparison.units))
        dates = sorted(set(dates) | set(comparison.dates))
    provenance: list[dict] = []
    for indicator_id, ind_rows in rows_by_indicator.items():
        src = ind_rows[0]["source"] if ind_rows else _catalog_source(indicator_id)
        provenance.append(
            {
                "indicator_id": indicator_id,
                "source": source_label(src),
                "source_url": source_url(src) or "",
                "n_rows": len(ind_rows),
                "max_vintage": max((o["vintage"] for o in ind_rows), default=None),
            }
        )

    country = _COUNTRY_BY_ISO3.get(economy)
    economy_name = country.name if country is not None else economy
    finding = (
        f"{economy_name} ({economy}) profile as of {as_of_d.isoformat()} "
        f"(data version {data_version}): {n_served} indicators carry a latest "
        f"observation, {n_unavailable} are missing or unavailable."
    )
    limitation = (
        "Descriptive snapshot, not a ranking: cross-currency GDP levels are "
        "never compared as size, survey-wave priors are prior waves (not "
        "calendar years), and missing / stale / unavailable series are named "
        "with reasons - nothing is imputed or zero-filled."
    )
    return FeatureResult(
        feature_id=COUNTRY_PROFILE_FEATURE_ID,
        values=values,
        text_summary=f"{finding} {limitation}",
        units=units,
        provenance=provenance,
        dates=dates,
        warnings=warnings,
        exclusions=exclusions,
        parameters={
            "economy": economy,
            "as_of": as_of_d.isoformat(),
            "data_version": data_version,
            "entity_kind": entity_kind,
            "peer": peer,
            "compare_indicator": compare_indicator,
            "sections": [s.id for s in sections],
            "n_served": n_served,
            "n_unavailable": n_unavailable,
        },
    )


def country_profile_fallback(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    catalog_by_id: dict,
    *,
    economy: str,
    as_of: date | str,
    data_version: str,
    peer: str | None = None,
    compare_indicator: str | None = None,
    adapter: CountryProfileAdapter | None = None,
    entity_kind: str = "country",
) -> str:
    """Component-free text summary that survives a rich-component bundle failure."""
    return build_country_profile(
        observations,
        indicator_by_id,
        catalog_by_id,
        economy=economy,
        as_of=as_of,
        data_version=data_version,
        peer=peer,
        compare_indicator=compare_indicator,
        adapter=adapter,
        entity_kind=entity_kind,
    ).text_summary


# --- entity kinds + resolvers (REAL panel economies only, never a fake ISO3) -----


def _resolve_country(entity_id: str) -> dict:
    """Map a real COUNTRIES iso3 to its economies + label (ValueError if unknown)."""
    country = _COUNTRY_BY_ISO3.get(entity_id)
    if country is None:
        raise ValueError(
            f"unknown economy {entity_id!r}: the country profile resolves REAL "
            "panel economies only (scope.COUNTRIES); no fake ISO3 is accepted."
        )
    return {"economies": [country.iso3], "label": country.name}


# Test-only SECOND entity kind: a group of REAL panel economies (no fake ISO3,
# no catalog / COUNTRIES change). It registers through ``register()`` alone and
# reuses the same presentation (build_country_profile per member economy). It is
# deliberately NOT registered by build_default_profile_registry.
_PEER_BLOCS: dict[str, tuple[str, tuple[str, ...]]] = {
    "advanced_panel": ("Advanced panel economies", ("USA", "JPN", "DEU", "GBR", "KOR")),
    "emerging_panel": ("Emerging panel economies", ("CHN", "IND", "BRA", "ZAF", "MEX")),
}


def resolve_peer_bloc(entity_id: str) -> dict:
    """Map a test-only bloc key to its REAL member economies + label."""
    bloc = _PEER_BLOCS.get(entity_id)
    if bloc is None:
        raise ValueError(
            f"unknown peer bloc {entity_id!r}; expected one of {sorted(_PEER_BLOCS)} "
            "(each bloc is a group of REAL scope.COUNTRIES economies)."
        )
    label, members = bloc
    return {"economies": list(members), "label": label}


COUNTRY_PROFILE_KIND = ProfileEntityKind(
    id="country",
    label="Country",
    order=0,
    capabilities=KNOWN_PROFILE_CAPABILITIES,
    resolver=_resolve_country,
    widget_namespace="country-profile-country",
)

PEER_BLOC_KIND = ProfileEntityKind(
    id="peer_bloc",
    label="Peer bloc (test-only)",
    order=1,
    capabilities=frozenset(
        {"dated_snapshot", "coverage_panel", "peer_comparison", "coverage_explanation"}
    ),
    resolver=resolve_peer_bloc,
    widget_namespace="country-profile-peer_bloc",
)


def build_default_profile_registry() -> ProfileEntityKindRegistry:
    """The explicit profile registry: exactly the real ``country`` kind.

    A second entity kind (e.g. the test-only ``peer_bloc``) registers through
    ``registry.register(...)`` with its own descriptor + resolver - no edit to
    this function, the catalog, the scope, the navigation core or the schema.
    """
    registry = ProfileEntityKindRegistry()
    registry.register(COUNTRY_PROFILE_KIND)
    return registry


__all__ = [
    "COUNTRY_PROFILE_FEATURE_ID",
    "COUNTRY_PROFILE_KIND",
    "KNOWN_PROFILE_CAPABILITIES",
    "PEER_BLOC_KIND",
    "PEER_COMPARISON_FEATURE_ID",
    "RECENT_VALUES_WINDOW",
    "CountryProfileAdapter",
    "ProfileEntityKind",
    "ProfileEntityKindRegistry",
    "ProfileSection",
    "build_country_profile",
    "build_default_profile_registry",
    "build_peer_comparison",
    "build_profile_coverage",
    "build_profile_snapshot",
    "country_profile_fallback",
    "resolve_peer_bloc",
]
