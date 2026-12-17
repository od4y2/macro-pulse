"""One-click research cases, registered through the shared boundary (U16.5).

Pure module: NO streamlit / plotly / DB import at import (pinned by a
fresh-subprocess test), mirroring ``features.overview_feature``. Each case
is a real, reproducible economic question answered by REUSING the existing
pure analysis engines - this boundary adds no new data logic and never
reimplements a statistic.

R05 (A3): the paired-sample + OLS computation lives BELOW views in
``analysis.research`` (``compute_pair_research`` - ONE sample and ONE fit
per request, carried on the envelope as ``computation`` so the dashboard
chart consumes the same result instead of refitting). Presets and
frequency helpers come from the same analysis module; the remaining
``views`` imports are presentation (labels / naming / overview formatting)
or the still-view-resident engines (``indexing`` / ``annual_comparison``
messages / ``replay`` / ``vintage_archive`` / ``revisions``), whose engine
moves are deferred and recorded in the R05 handoff.

The dashboard fetches served rows ONCE per active case and passes the flat
combined list to the builder, which filters by ``indicator_id`` internally
and envelopes the engines' decision in the shared ``FeatureResult``. The
result is rendered INLINE on Overview through the same engines + charts
helpers the Research lab / Comparison / Provenance tabs use (DESIGN.md: no
unsafe programmatic tab switch).

Governance carried into every case:

- ``values[0]`` is a ``headline`` dict with the fixed metadata keys plus the
  case's key statistic; undefined estimates stay ``None`` - NEVER fabricated.
- ``text_summary`` = finding + " " + limitation (the component-free fallback).
- The finding is one short DESCRIPTIVE sentence computed from CURRENT data;
  association is never causation and no sign is assumed.
- Missing prerequisites become ``warnings`` naming the reason plus a valid
  alternative path; ``exclusions`` name what was not served.
- ``parameters`` record the canonical merged params + sample metadata so a
  result is reproducible.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

from macropulse.analysis.research import (
    AGGREGATION_ANNUAL_MEAN,
    ANNUAL_POLICY_COMPLETE,
    compute_pair_research,
    frequencies_compatible,
    indicator_frequency,
    request_from_preset,
)
from macropulse.catalog import CATALOG
from macropulse.features.result import FeatureResult
from macropulse.views import (
    annual_comparison,
    indexing,
    labels,
    replay,
    revisions,
    vintage_archive,
)
from macropulse.views.gdp_levels import GDP_INDICATOR_ID
from macropulse.views.naming import display_name
from macropulse.views.overview import source_label, source_url

if TYPE_CHECKING:  # pragma: no cover - typing only; keeps the module light
    from macropulse.analysis.research import PairResearch

# Closed capability vocabulary for research cases (what the shell renders).
# A case may not request an unsupported transform through this boundary.
KNOWN_CASE_CAPABILITIES = frozenset(
    {
        "scatter_fit",
        "indexed_paths",
        "annual_means_lag",
        "vintage_replay",
        "descriptive_finding",
        "evidence_link",
        "editable_controls",
    }
)


@dataclass(frozen=True)
class ResearchCaseDescriptor:
    """One registered research case: stable identity + how the shell renders it.

    ``builder`` shapes real served rows into a ``FeatureResult``;
    ``fallback`` returns the component-free text summary that survives a
    rich-component bundle failure. ``widget_namespace`` prefixes the case's
    Streamlit widget keys so two cases never collide.
    """

    id: str
    title: str
    question: str
    order: int
    capabilities: frozenset[str]
    default_params: dict
    builder: Callable[..., FeatureResult]
    fallback: Callable[..., str]
    widget_namespace: str


class ResearchCaseRegistry:
    """An explicit, ordered collection of research-case descriptors.

    Mirrors ``features.registry.FeatureRegistry`` exactly: rejects a
    duplicate id, an empty / non-string id, and any capability outside
    ``KNOWN_CASE_CAPABILITIES`` (an unsupported transform is refused at
    registration, never silently rendered).
    """

    def __init__(self) -> None:
        self._cases: dict[str, ResearchCaseDescriptor] = {}

    def register(self, descriptor: ResearchCaseDescriptor) -> ResearchCaseDescriptor:
        """Register one case; refuse duplicates and unsupported capabilities."""
        if not isinstance(descriptor.id, str) or not descriptor.id:
            raise ValueError("research case id must be a non-empty string")
        if descriptor.id in self._cases:
            raise ValueError(f"duplicate research case id {descriptor.id!r}")
        unsupported = descriptor.capabilities - KNOWN_CASE_CAPABILITIES
        if unsupported:
            raise ValueError(
                "unsupported capabilities/transforms for research case "
                f"{descriptor.id!r}: {sorted(unsupported)}"
            )
        self._cases[descriptor.id] = descriptor
        return descriptor

    def get(self, case_id: str) -> ResearchCaseDescriptor:
        """Look up a registered case by its stable id (KeyError if absent)."""
        return self._cases[case_id]

    def has(self, case_id: str) -> bool:
        return case_id in self._cases

    def ids(self) -> tuple[str, ...]:
        """Registered ids in registration order."""
        return tuple(self._cases)

    def ordered(self) -> tuple[ResearchCaseDescriptor, ...]:
        """Descriptors sorted by their declared order."""
        return tuple(sorted(self._cases.values(), key=lambda d: d.order))

    def __len__(self) -> int:
        return len(self._cases)


# --- catalog-anchored metadata fallbacks (single source of truth) ---------------

_CATALOG_BY_ID = {ind.indicator_id: ind for ind in CATALOG}


def _catalog_source(indicator_id: str) -> dict:
    entry = _CATALOG_BY_ID.get(indicator_id)
    if entry is None:
        return {"system": "", "code": ""}
    return {"system": entry.primary_source.system, "code": entry.primary_source.code}


def _catalog_unit(indicator_id: str) -> str:
    entry = _CATALOG_BY_ID.get(indicator_id)
    return entry.unit if entry is not None else ""


# --- shared envelope helpers (projections, never a second source of truth) -------


def _rows_for(
    observations: list[dict], indicator_id: str, countries: list[str] | None = None
) -> list[dict]:
    """The served rows for one indicator (optionally restricted to countries).

    ``observations`` is the flat combined list the dashboard fetched for the
    case; the builder filters internally. ALL vintages are kept (the vintage
    case needs them); the pair/index engines resolve latest vintage themselves.
    """
    selected = set(countries) if countries is not None else None
    return [
        o
        for o in observations
        if o["indicator_id"] == indicator_id
        and (selected is None or o["country_iso3"] in selected)
    ]


def _year_span(periods: list[str]) -> str | None:
    """A year span like "1990-2024" (single year -> "2024"); None when empty."""
    years = sorted({int(p[:4]) for p in periods})
    if not years:
        return None
    return str(years[0]) if len(years) == 1 else f"{years[0]}-{years[-1]}"


def _variables_text(indicator_ids: list[str]) -> str:
    """The display variables string, e.g. "unemployment_rate × cpi_inflation"."""
    return " × ".join(indicator_ids)


def _source_text(rows: list[dict], indicator_ids: list[str]) -> str:
    found = sorted({source_label(o["source"]) for o in rows})
    if not found:
        found = sorted({source_label(_catalog_source(i)) for i in indicator_ids})
    return "; ".join(found)


def _units(rows: list[dict], indicator_ids: list[str]) -> list[str]:
    found = sorted({o["unit"] for o in rows})
    if not found:
        found = sorted({_catalog_unit(i) for i in indicator_ids})
    return found


def _provenance(rows_by_indicator: dict[str, list[dict]]) -> list[dict]:
    out: list[dict] = []
    for indicator_id, rows in rows_by_indicator.items():
        src = rows[0]["source"] if rows else _catalog_source(indicator_id)
        out.append(
            {
                "indicator_id": indicator_id,
                "source": source_label(src),
                "source_url": source_url(src) or "",
                "n_rows": len(rows),
                "max_vintage": max((o["vintage"] for o in rows), default=None),
            }
        )
    return out


def _evidence_ref(tab: str, rows: list[dict], indicator_ids: list[str]) -> str:
    """A provider source URL from the served rows, else a descriptive reference.

    Never invented: the URL comes from the served (or catalog-anchored) source
    via ``overview.source_url``; an unmapped system falls back to a descriptive
    evidence reference naming the source and the tab that holds the evidence.
    """
    for o in rows:
        url = source_url(o["source"])
        if url:
            return url
    src = rows[0]["source"] if rows else _catalog_source(indicator_ids[0])
    url = source_url(src)
    if url:
        return url
    return f"{tab}: {source_label(src)} (no provider URL mapped)"


def _name(indicator_id: str, indicator_by_id: dict[str, dict]) -> str:
    meta = indicator_by_id.get(indicator_id) or {}
    return display_name(indicator_id, meta.get("name", indicator_id))


def _assemble(
    *,
    case_id: str,
    kind: str,
    stats: dict,
    finding: str,
    limitation: str,
    evidence_ref: dict,
    merged: dict,
    countries: list[str],
    variables: str,
    lag: int,
    source: str,
    sample_period: str | None,
    sample_size: int,
    units: list[str],
    provenance: list[dict],
    dates: list[str],
    warnings: list[str],
    exclusions: list[str],
    suppress_values: bool = False,
    computation: PairResearch | None = None,
) -> FeatureResult:
    """Build the headline + the shared FeatureResult envelope (one place).

    ``suppress_values`` returns an EMPTY ``values`` list (the explicit
    incompatible-frequency rejection state) - never a fabricated figure.
    ``computation`` carries the ONE shared sample+fit (R05/A3) so the chart
    and the summary consume the same result; it never affects equality.
    """
    headline = {
        "case_id": case_id,
        "kind": kind,
        "sample_size": sample_size,
        "sample_period": sample_period,
        "countries": list(countries),
        "variables": variables,
        "lag": lag,
        "source": source,
        "finding": finding,
        "limitation": limitation,
        "evidence_ref": evidence_ref,
        **stats,
    }
    parameters = {
        **merged,
        "sample_period": sample_period,
        "countries": list(countries),
        "variables": variables,
        "lag": lag,
        "source": source,
        "sample_size": sample_size,
    }
    return FeatureResult(
        feature_id=case_id,
        values=[] if suppress_values else [headline],
        text_summary=f"{finding} {limitation}",
        units=units,
        provenance=provenance,
        dates=dates,
        warnings=warnings,
        exclusions=exclusions,
        parameters=parameters,
        computation=computation,
    )


def _missing_rows_warning(
    indicator_id: str, countries: list[str], alternative: str
) -> str:
    return (
        f"{indicator_id}: no served rows for {', '.join(countries)}; "
        f"nothing is fabricated. Recover: {alternative}"
    )


# --- canonical default parameters (shared by descriptor + builder) --------------

_PHILLIPS_DEFAULTS: dict = {
    "country_order": ["USA"],
    "lag_steps": 0,
    "date_range": None,
}
_GDP_DEFAULTS: dict = {"country_order": ["USA", "CHN"], "base_period": None}
_RATES_DEFAULTS: dict = {
    "country_order": ["USA"],
    "lag_steps": 1,
    "aggregation": "annual_mean",
    "date_range": None,
}
_VINTAGE_DEFAULTS: dict = {"country_iso3": "USA", "period": None, "cutoff": None}

_VINTAGE_INDICATOR_ID = "gdp_real_level_usa"


# --- case 1: Phillips curve (USA annual unemployment X vs CPI inflation Y) -------


def build_phillips_result(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    *,
    params: dict | None = None,
) -> FeatureResult:
    """USA unemployment (X) vs CPI inflation (Y), lag 0, OLS fit with 95% CI.

    Reuses ``analysis.research.compute_pair_research`` (preset "phillips"):
    ONE shared sample + fit, carried on the envelope so the dashboard chart
    consumes the same computation. The slope sign is whatever the data show
    - never assumed negative; association is descriptive, not causal.
    """
    merged = {**_PHILLIPS_DEFAULTS, **(params or {})}
    countries = list(dict.fromkeys(merged["country_order"]))
    request = request_from_preset(
        "phillips",
        lag_steps=int(merged["lag_steps"]),
        date_range=merged.get("date_range"),
        country_order=countries,
    )
    x_ind, y_ind = request.x_indicator, request.y_indicator
    x_obs = _rows_for(observations, x_ind, countries)
    y_obs = _rows_for(observations, y_ind, countries)
    rows = x_obs + y_obs
    inds = [x_ind, y_ind]
    variables = _variables_text(inds)
    warnings: list[str] = []
    exclusions: list[str] = []
    for ind, rws in ((x_ind, x_obs), (y_ind, y_obs)):
        if not rws:
            warnings.append(
                _missing_rows_warning(
                    ind,
                    countries,
                    "serve the indicator for the selection or pick another economy.",
                )
            )
            exclusions.append(ind)

    comp = compute_pair_research(request, x_obs, y_obs)
    sample, fit = comp.sample, comp.fit
    x_name = _name(x_ind, indicator_by_id)
    y_name = _name(y_ind, indicator_by_id)
    country_text = ", ".join(countries)
    span = _year_span(list(sample.matched_y_periods))

    if fit.status == "ok" and fit.slope is not None:
        finding = (
            f"{country_text} {span}: {x_name} vs {y_name} OLS slope "
            f"{fit.slope:+.4g} (n={fit.n}, 95% CI {fit.slope_ci_low:.4g}.."
            f"{fit.slope_ci_high:.4g}); the sign is the data's, association is descriptive."
        )
    else:
        finding = (
            f"{country_text}: {x_name} vs {y_name} has no defined slope "
            f"({fit.status}, n={fit.n}); undefined estimates stay unavailable."
        )
    if not sample.points:
        warnings.append(labels.empty_pair_message(sample))
    elif fit.status != "ok":
        warnings.append(labels.fit_unavailable_message(fit))

    limitation = (
        "Descriptive association, not causation: annual time-series pairs are "
        "serially correlated and trending, so the 95% interval is descriptive, "
        "not reliable inference."
    )
    return _assemble(
        case_id="phillips_curve",
        kind="ols_fit",
        stats={
            "slope": fit.slope,
            "slope_ci_low": fit.slope_ci_low,
            "slope_ci_high": fit.slope_ci_high,
            "status": fit.status,
            "n": fit.n,
        },
        finding=finding,
        limitation=limitation,
        evidence_ref=_evidence_ref("Research lab", rows, inds),
        merged=merged,
        countries=countries,
        variables=variables,
        lag=sample.lag_steps,
        source=_source_text(rows, inds),
        sample_period=span,
        sample_size=fit.n,
        units=_units(rows, inds),
        provenance=_provenance({x_ind: x_obs, y_ind: y_obs}),
        dates=list(sample.matched_y_periods),
        warnings=warnings,
        exclusions=exclusions,
        computation=comp,
    )


# --- case 2: US vs China GDP paths (common-base index, proportional change) ------


def build_gdp_result(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    *,
    params: dict | None = None,
) -> FeatureResult:
    """Constant-LCU real GDP indexed to one common base (=100), USA + CHN.

    Reuses ``indexing.eligible_common_bases`` + ``indexing.indexed_series``.
    Default base = the earliest eligible common base. Proportional change
    ONLY - never compare country sizes or index growth rates across currencies.
    """
    merged = {**_GDP_DEFAULTS, **(params or {})}
    ind = GDP_INDICATOR_ID
    countries = list(dict.fromkeys(merged["country_order"]))
    rows = _rows_for(observations, ind, countries)
    inds = [ind]
    variables = _variables_text(inds)
    warnings: list[str] = []
    exclusions: list[str] = []
    if not rows:
        warnings.append(
            _missing_rows_warning(
                ind,
                countries,
                "serve the GDP-level family or change the country selection.",
            )
        )
        exclusions.append(ind)

    bases = indexing.eligible_common_bases(rows, countries)
    requested = merged.get("base_period")
    base = requested if requested is not None else (bases[0] if bases else None)
    country_text = ", ".join(countries)
    gdp_name = _name(ind, indicator_by_id)
    indexed_rows: list[dict] = []

    if base is None:
        warnings.append(labels.no_eligible_base_message(countries))
        finding = (
            f"{country_text}: no common base year with an observed, strictly "
            f"positive {gdp_name} for every selected economy, so no indexed path is drawn."
        )
    elif base not in bases:
        warnings.append(
            f"base period {base!r} is not an eligible common base (every selected "
            f"country needs an observed, strictly positive value there); eligible "
            f"bases: {bases}. Recover: choose an eligible base or reset to the "
            f"earliest ({bases[0] if bases else 'none'})."
        )
        finding = (
            f"{country_text}: base {base!r} is ineligible, so no indexed path is "
            f"drawn; choose an eligible common base."
        )
    else:
        series = indexing.indexed_series(rows, countries, base)
        for c in countries:
            for r in series.get(c, []):
                indexed_rows.append(
                    {"country": c, "period": r["period"], "index_value": r["indexed"]}
                )
        parts = []
        for c in countries:
            observed = [r for r in series.get(c, []) if r["indexed"] is not None]
            if observed:
                last = observed[-1]
                parts.append(f"{c} {last['period'][:4]}={last['indexed']:.4g}")
        finding = (
            f"{country_text}: {gdp_name} indexed to {base[:4]}=100 - "
            + (", ".join(parts) if parts else "no observed path")
            + " (each economy's OWN relative growth from a shared base)."
        )

    limitation = (
        "Relative growth only: each curve is that economy's OWN real GDP indexed "
        "to 100 at one common base; constant-LCU levels are in different national "
        "currencies and must never be compared as economy size."
    )
    return _assemble(
        case_id="us_china_gdp",
        kind="indexed_paths",
        stats={"base_period": base, "indexed": indexed_rows},
        finding=finding,
        limitation=limitation,
        evidence_ref=_evidence_ref("Comparison", rows, inds),
        merged=merged,
        countries=countries,
        variables=variables,
        lag=0,
        source=_source_text(rows, inds),
        sample_period=_year_span([r["period"] for r in indexed_rows]),
        sample_size=sum(1 for r in indexed_rows if r["index_value"] is not None),
        units=_units(rows, inds),
        provenance=_provenance({ind: rows}),
        dates=sorted({r["period"] for r in indexed_rows}),
        warnings=warnings,
        exclusions=exclusions,
    )


# --- case 3: policy rates vs inflation (complete-year means, one-year lag) -------


def build_rates_result(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    *,
    params: dict | None = None,
) -> FeatureResult:
    """Monthly US policy rate (X) vs annual CPI inflation (Y), lag 1 default.

    Reuses ``analysis.research.compute_pair_research`` (preset "policy_rate",
    aggregation "annual_mean") with the EXPLICIT ``complete_12`` annual
    policy - the shared kernel's complete calendar-year basis (all 12 months
    observed; never partial-averaged), distinct from the Research lab
    preset's documented partial-observed bridge. ONE shared sample + fit is
    carried on the envelope. Incompatible frequencies are REJECTED, never
    silently resampled. Endogeneity is explained.
    """
    merged = {**_RATES_DEFAULTS, **(params or {})}
    countries = list(dict.fromkeys(merged["country_order"]))
    lag = int(merged["lag_steps"])
    aggregation = merged.get("aggregation")
    request = request_from_preset(
        "policy_rate",
        lag_steps=lag,
        date_range=merged.get("date_range"),
        country_order=countries,
        aggregation=aggregation,
        annual_policy=ANNUAL_POLICY_COMPLETE,
    )
    x_ind, y_ind = request.x_indicator, request.y_indicator
    x_rows = _rows_for(observations, x_ind, countries)
    y_rows = _rows_for(observations, y_ind, countries)
    rows = x_rows + y_rows
    inds = [x_ind, y_ind]
    variables = _variables_text(inds)
    warnings: list[str] = []
    exclusions: list[str] = []
    for ind, rws in ((x_ind, x_rows), (y_ind, y_rows)):
        if not rws:
            warnings.append(
                _missing_rows_warning(
                    ind,
                    countries,
                    "serve the indicator for the selection or pick another economy.",
                )
            )
            exclusions.append(ind)

    complete_years = annual_comparison.common_complete_years(x_rows, countries)
    coverage = annual_comparison.annual_incompatible_coverage(x_rows, countries)
    if coverage:
        warnings.append(annual_comparison.annual_coverage_note(coverage))
    if not complete_years:
        warnings.append(
            annual_comparison.no_common_annual_message(x_rows, countries)
            + " Recover: serve all 12 months for a calendar year, or read the "
            "Research lab policy-rate preset (documented observed-member annual mean)."
        )

    x_freq = indicator_frequency(x_ind)
    y_freq = indicator_frequency(y_ind)
    compatible = frequencies_compatible(x_freq, y_freq)
    can_pair = compatible or (
        aggregation == AGGREGATION_ANNUAL_MEAN and "annual" in (x_freq, y_freq)
    )
    country_text = ", ".join(countries)
    x_name = _name(x_ind, indicator_by_id)
    y_name = _name(y_ind, indicator_by_id)
    sample = None
    fit = None
    comp = None

    if not can_pair:
        warnings.append(
            labels.frequency_incompatibility_message(x_ind, x_freq, y_ind, y_freq)
        )
        finding = (
            f"{country_text}: {x_name} ({x_freq}) vs {y_name} ({y_freq}) cannot "
            f"pair without compatible frequencies or the documented annual-mean "
            f"bridge; no fit is drawn (never silently resampled)."
        )
        span = None
    else:
        # Complete-year basis (explicit "complete_12" policy): the shared
        # engine keeps only monthly rows whose calendar year is complete for
        # their country (all 12 months observed), then aggregates those
        # observed members; a partial year is excluded, never partial-
        # averaged. ONE sample + ONE fit, shared with the dashboard chart.
        comp = compute_pair_research(request, x_rows, y_rows)
        sample, fit = comp.sample, comp.fit
        span = _year_span(list(sample.matched_y_periods))
        if fit.status == "ok" and fit.slope is not None:
            finding = (
                f"{country_text} {span}: {y_name} on {x_name} lagged {lag} "
                f"year(s) - OLS slope {fit.slope:+.4g} (n={fit.n}, 95% CI "
                f"{fit.slope_ci_low:.4g}..{fit.slope_ci_high:.4g}) on complete-year means."
            )
        else:
            finding = (
                f"{country_text}: {x_name} vs {y_name} has no defined slope "
                f"({fit.status}, n={fit.n}); undefined estimates stay unavailable."
            )
        if not sample.points:
            warnings.append(labels.empty_pair_message(sample))
        elif fit.status != "ok":
            warnings.append(labels.fit_unavailable_message(fit))

    limitation = (
        "Endogeneity: policy rates respond to inflation, so the slope is "
        "descriptive association, not a causal policy effect; annual means are "
        "derived from observed months (complete years only), never raw "
        "observations, and serial correlation makes the interval descriptive."
    )
    return _assemble(
        case_id="rates_inflation",
        kind="annual_mean_fit",
        stats={
            "slope": fit.slope if fit is not None else None,
            "slope_ci_low": fit.slope_ci_low if fit is not None else None,
            "slope_ci_high": fit.slope_ci_high if fit is not None else None,
            "status": fit.status if fit is not None else None,
            "n": fit.n if fit is not None else None,
            "complete_years": complete_years,
            "lag": lag,
        },
        finding=finding,
        limitation=limitation,
        evidence_ref=_evidence_ref("Research lab", rows, inds),
        merged=merged,
        countries=countries,
        variables=variables,
        lag=lag,
        source=_source_text(rows, inds),
        sample_period=span,
        sample_size=fit.n if fit is not None else 0,
        units=_units(rows, inds),
        provenance=_provenance({x_ind: x_rows, y_ind: y_rows}),
        dates=list(sample.matched_y_periods) if sample is not None else [],
        warnings=warnings,
        exclusions=exclusions,
        suppress_values=not can_pair,
        computation=comp,
    )


# --- case 4: what policymakers knew (GDPC1 first release vs revision) ------------


def build_vintage_result(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    *,
    params: dict | None = None,
) -> FeatureResult:
    """One revised GDPC1 quarter: first confirmed release vs later revision.

    ``observations`` are ALL-vintage raw rows for ``gdp_real_level_usa``.
    Reuses ``vintage_archive.three_timepoints`` (which replays through the
    UNCHANGED U10 engine) + ``replay.replay_at_cutoff`` at a selectable cutoff,
    and ``revisions.build_revision_chains`` for the stored-vintage count.
    Unknown dates stay excluded (never look-ahead); a single vintage -> delta
    None. Default period = the latest revised quarter with a confirmed release.
    """
    merged = {**_VINTAGE_DEFAULTS, **(params or {})}
    ind = _VINTAGE_INDICATOR_ID
    country = merged["country_iso3"]
    countries = [country]
    rows = _rows_for(observations, ind, countries)  # ALL vintages, never resolved
    inds = [ind]
    variables = _variables_text(inds)
    warnings: list[str] = []
    exclusions: list[str] = []
    if not rows:
        warnings.append(
            _missing_rows_warning(
                ind,
                countries,
                "fetch the GDPC1 all-vintage chain (Provenance) or choose a served period.",
            )
        )
        exclusions.append(ind)

    marks = vintage_archive.vintage_marks(rows)
    period = merged.get("period")
    if period is None:
        revised = [
            m
            for m in marks
            if m["n_value_changes"] > 0 and m["confirmed_first_release"] is not None
        ]
        confirmed = [m for m in marks if m["confirmed_first_release"] is not None]
        pool = revised or confirmed or marks
        period = max((m["period"] for m in pool), default=None)

    group_rows = (
        [o for o in rows if o["period"] == period] if period is not None else []
    )
    if period is not None and not group_rows:
        served = marks[-1]["period"] if marks else "none"
        warnings.append(
            f"period {period!r} has no served vintage for {country}/{ind}; "
            f"nothing is fabricated. Recover: choose a served period (e.g. {served})."
        )
        exclusions.append(period)
    unit = group_rows[0]["unit"] if group_rows else _catalog_unit(ind)

    cutoff_raw = merged.get("cutoff")
    cutoff_date: date | None = None
    if isinstance(cutoff_raw, date):
        cutoff_date = cutoff_raw
    elif cutoff_raw is not None:
        try:
            cutoff_date = date.fromisoformat(str(cutoff_raw))
        except ValueError:
            warnings.append(
                f"cutoff {cutoff_raw!r} is not an ISO date; replay falls back to "
                "latest mode (no historical restriction)."
            )
            cutoff_date = None

    tp = (
        vintage_archive.three_timepoints(rows, country, ind, unit, period)
        if period is not None
        else None
    )
    chains = revisions.build_revision_chains(group_rows)
    chain = chains[0] if chains else None
    n_vintages = chain.n_vintages if chain is not None else 0
    if chain is not None and chain.status == "single_vintage":
        warnings.append(labels.SINGLE_VINTAGE_NOTE)
    if tp is not None and tp.first_release is None:
        warnings.append(
            labels.REPLAY_NO_RELEASE_NOTE
            + " Recover: the Provenance archive view shows stored vintages "
            "(archive visibility, never a claimed public release)."
        )
    replay_result = replay.replay_at_cutoff(group_rows, cutoff_date)
    selection = replay_result.selections[0] if replay_result.selections else None
    for e in replay_result.exclusions:
        if e["reason"] == "after_cutoff":
            warnings.append(f"{e['period']}: {e['detail']}")

    # Cutoff gate (never look ahead): a value is only "known" at the cutoff if its
    # confirmed release is at/before that inclusive UTC day. Before the first
    # release nothing is public; between releases only the first estimate is
    # public; the revision delta requires BOTH releases public. cutoff None =
    # latest mode (no historical restriction). The historical three_timepoints
    # comparison stays the archive evidence; the headline reports what was known.
    if tp is not None:
        first_public = tp.first_release is not None and (
            cutoff_date is None or cutoff_date >= tp.first_release
        )
        revision_public = tp.revision_cutoff is not None and (
            cutoff_date is None or cutoff_date >= tp.revision_cutoff
        )
        g_first_value = tp.first_value if first_public else None
        g_revision_value = tp.revision_value if revision_public else None
        g_verified = bool(tp.verified and first_public and revision_public)
        g_delta = tp.delta if g_verified else None
    else:
        first_public = revision_public = False
        g_first_value = g_revision_value = g_delta = None
        g_verified = False

    v_name = _name(ind, indicator_by_id)
    cutoff_text = cutoff_date.isoformat() if cutoff_date is not None else "latest"
    if tp is None or period is None:
        finding = (
            f"No {v_name} vintage rows served for {country}; no first-release/"
            f"revision comparison is possible."
        )
    elif g_verified:
        finding = (
            f"{country} {period}: {v_name} first confirmed release "
            f"{tp.first_release.isoformat()} showed {g_first_value!r}, revised to "
            f"{g_revision_value!r} by {tp.revision_cutoff.isoformat()} "
            f"(delta {g_delta:+}); both releases are public at the cutoff."
        )
    elif first_public:
        finding = (
            f"{country} {period}: at cutoff {cutoff_text} only the first confirmed "
            f"release ({tp.first_release.isoformat()}, value {g_first_value!r}) was "
            f"public; the later revision is not yet evidenced, so the revision delta "
            f"is unavailable (None, never look-ahead)."
        )
    elif tp.first_release is not None:
        finding = (
            f"{country} {period}: cutoff {cutoff_text} is before the first confirmed "
            f"release ({tp.first_release.isoformat()}); nothing was demonstrably "
            f"public yet, so no value or delta is reported (never look-ahead)."
        )
    else:
        finding = (
            f"{country} {period}: {v_name} has no confirmed public release "
            f"evidenced; first-release vs revision cannot be verified."
        )
    if selection is not None and cutoff_date is not None:
        if selection.status == "ok":
            finding += (
                f" At cutoff {cutoff_text}, the replay shows {selection.selected_value!r} "
                f"(released {selection.confirmed_release})."
            )
        else:
            finding += (
                f" At cutoff {cutoff_text}, nothing was demonstrably public yet "
                f"({selection.status})."
            )

    limitation = (
        "A stored vintage is not proof of public availability: a confirmed release "
        "requires release_time distinct from retrieval_time; unknown dates stay "
        "excluded (never look-ahead) and a single vintage has no delta (None, never zero)."
    )
    return _assemble(
        case_id="policymakers_knew",
        kind="three_point",
        stats={
            "period": period,
            "cutoff": cutoff_date.isoformat() if cutoff_date is not None else None,
            "first_release_value": g_first_value,
            "revision_value": g_revision_value,
            "delta": g_delta,
            "verified": g_verified,
        },
        finding=finding,
        limitation=limitation,
        evidence_ref=_evidence_ref("Provenance", group_rows or rows, inds),
        merged=merged,
        countries=countries,
        variables=variables,
        lag=0,
        source=_source_text(group_rows or rows, inds),
        sample_period=_year_span([period]) if period is not None else None,
        sample_size=n_vintages,
        units=_units(group_rows or rows, inds),
        provenance=_provenance({ind: rows}),
        dates=[period] if period is not None else [],
        warnings=warnings,
        exclusions=exclusions,
    )


# --- component-free fallbacks (survive a rich-component bundle failure) ----------


def phillips_fallback(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    *,
    params: dict | None = None,
) -> str:
    return build_phillips_result(
        observations, indicator_by_id, params=params
    ).text_summary


def gdp_fallback(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    *,
    params: dict | None = None,
) -> str:
    return build_gdp_result(observations, indicator_by_id, params=params).text_summary


def rates_fallback(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    *,
    params: dict | None = None,
) -> str:
    return build_rates_result(observations, indicator_by_id, params=params).text_summary


def vintage_fallback(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    *,
    params: dict | None = None,
) -> str:
    return build_vintage_result(
        observations, indicator_by_id, params=params
    ).text_summary


# --- descriptors (stable ids, orders 0..3, namespaced widgets) -------------------

PHILLIPS_DESCRIPTOR = ResearchCaseDescriptor(
    id="phillips_curve",
    title="Phillips curve",
    question="Does USA unemployment move with CPI inflation?",
    order=0,
    capabilities=frozenset(
        {"scatter_fit", "descriptive_finding", "evidence_link", "editable_controls"}
    ),
    default_params=_PHILLIPS_DEFAULTS,
    builder=build_phillips_result,
    fallback=phillips_fallback,
    widget_namespace="research-case-phillips_curve",
)

GDP_DESCRIPTOR = ResearchCaseDescriptor(
    id="us_china_gdp",
    title="US vs China GDP paths",
    question="How do USA and China real GDP growth paths compare from a common base?",
    order=1,
    capabilities=frozenset(
        {"indexed_paths", "descriptive_finding", "evidence_link", "editable_controls"}
    ),
    default_params=_GDP_DEFAULTS,
    builder=build_gdp_result,
    fallback=gdp_fallback,
    widget_namespace="research-case-us_china_gdp",
)

RATES_DESCRIPTOR = ResearchCaseDescriptor(
    id="rates_inflation",
    title="Policy rates vs inflation",
    question="Does last year's US policy rate move with this year's inflation?",
    order=2,
    capabilities=frozenset(
        {
            "annual_means_lag",
            "scatter_fit",
            "descriptive_finding",
            "evidence_link",
            "editable_controls",
        }
    ),
    default_params=_RATES_DEFAULTS,
    builder=build_rates_result,
    fallback=rates_fallback,
    widget_namespace="research-case-rates_inflation",
)

VINTAGE_DESCRIPTOR = ResearchCaseDescriptor(
    id="policymakers_knew",
    title="What policymakers knew",
    question="What was USA real GDP first published as, and how was it revised?",
    order=3,
    capabilities=frozenset(
        {"vintage_replay", "descriptive_finding", "evidence_link", "editable_controls"}
    ),
    default_params=_VINTAGE_DEFAULTS,
    builder=build_vintage_result,
    fallback=vintage_fallback,
    widget_namespace="research-case-policymakers_knew",
)


def build_default_case_registry() -> ResearchCaseRegistry:
    """The explicit research-case registry: exactly the four real cases, in order.

    A fifth case registers through ``registry.register(...)`` with its own
    descriptor + builder - no edit to this function, the macro calculation,
    the navigation core or the schema is required.
    """
    registry = ResearchCaseRegistry()
    registry.register(PHILLIPS_DESCRIPTOR)
    registry.register(GDP_DESCRIPTOR)
    registry.register(RATES_DESCRIPTOR)
    registry.register(VINTAGE_DESCRIPTOR)
    return registry


__all__ = [
    "GDP_DESCRIPTOR",
    "KNOWN_CASE_CAPABILITIES",
    "PHILLIPS_DESCRIPTOR",
    "RATES_DESCRIPTOR",
    "VINTAGE_DESCRIPTOR",
    "ResearchCaseDescriptor",
    "ResearchCaseRegistry",
    "build_default_case_registry",
    "build_gdp_result",
    "build_phillips_result",
    "build_rates_result",
    "build_vintage_result",
    "gdp_fallback",
    "phillips_fallback",
    "rates_fallback",
    "vintage_fallback",
]
