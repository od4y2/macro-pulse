"""Audit the existing query-service observation contract before using a value."""

from collections import defaultdict
from collections.abc import Mapping
from datetime import UTC, date, datetime
from math import isfinite
from sys import float_info
from urllib.parse import urlsplit

from macropulse.analysis.publication import confirmed_publication
from macropulse.catalog import CATALOG
from macropulse.scope import COUNTRIES
from macropulse.views.overview import source_url

CAT = {indicator.indicator_id: indicator for indicator in CATALOG}
PANEL = {country.iso3 for country in COUNTRIES}
# Numerators and denominators matter even when two rates use the same unit.
DEFINITIONS = {
    "unemployment_rate": ("unemployed", "all_sexes_15_plus", "labor_force"),
    "youth_unemployment_rate": ("unemployed", "all_sexes_15_to_24", "labor_force"),
    "neet_rate": (
        "youth_not_in_employment_education_or_training",
        "youth",
        "youth_population",
    ),
    "tertiary_enrollment": (
        "tertiary_students",
        "tertiary_population",
        "official_tertiary_age_population",
    ),
    "internet_users_pct": ("internet_users", "total_population", "total_population"),
    "mobile_subscriptions_per100": (
        "mobile_subscriptions",
        "total_population",
        "total_population",
    ),
    "account_ownership_pct": ("account_owners", "adults_15_plus", "adults_15_plus"),
    "digital_payments_made_pct": (
        "digital_payment_users",
        "adults_15_plus",
        "adults_15_plus",
    ),
    "health_expenditure_pct_gdp": ("current_health_expenditure", "economy_wide", "gdp"),
    "gdp_real_growth": ("real_gdp_growth", "economy_wide", "prior_year_real_gdp"),
    "gdp_real_level": ("real_gdp_level", "economy_wide", "not_applicable"),
    "gdp_real_level_usa": ("real_gdp_level", "economy_wide", "not_applicable"),
    "cpi_inflation": ("consumer_price_inflation", "consumer_basket", "prior_year_cpi"),
    "policy_rate": (
        "effective_federal_funds_rate",
        "us_federal_funds_market",
        "annualized_rate",
    ),
    "policy_rate_international": (
        "central_bank_policy_rate",
        "monetary_jurisdiction",
        "annualized_rate",
    ),
}
PRICE_BASES = {
    "gdp_real_growth": "constant_prices",
    "gdp_real_level": "constant_local_currency",
    "gdp_real_level_usa": "chained_2017_usd_saar",
    "cpi_inflation": "consumer_price_index",
    "policy_rate": "nominal",
    "policy_rate_international": "nominal",
}
SUBANNUAL_FALLBACKS = {
    "CLVMNACSCAB1GQDE": "quarterly",
    "CPIAUCSL": "monthly",
    "UNRATE": "monthly",
}
PERIOD_STEP = {"annual": 12, "quarterly": 3, "monthly": 1}


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _day(value):
    try:
        parsed = date.fromisoformat(value)
        return parsed if parsed.isoformat() == value else None
    except (TypeError, ValueError):
        return None


def _stamp(value):
    if not _text(value):
        return None
    try:
        stamp = datetime.fromisoformat(value)
        return stamp.replace(tzinfo=stamp.tzinfo or UTC).astimezone(UTC)
    except (ValueError, OverflowError):
        return None


def _valid_url(value):
    if not _text(value) or any(c.isspace() for c in value):
        return False
    try:
        url = urlsplit(value)
        return (
            url.scheme in {"https", "http"}
            and bool(url.hostname)
            and url.username is None
        )
    except ValueError:
        return False


def _link(source):
    link = source_url(source)
    system, code = source.get("system"), source.get("code")
    if system == "bis" and code == "WS_CBPOL":
        return "https://data.bis.org/topics/CBPOL"
    if system == "ilostat":
        return f"https://sdmx.ilo.org/rest/data/ILO,{code}/"
    return link


def _source_ref(indicator, source_id):
    if not indicator:
        return None, None
    for candidate, role in (
        (indicator.primary_source, "primary"),
        (indicator.fallback_source, "fallback"),
    ):
        if candidate and source_id == (candidate.system, candidate.code):
            return candidate, role
    return None, None


def _definition(row, key, indicator, ref, reasons):
    concept, population, denominator = (
        DEFINITIONS.get(key, (None, None, None)) if indicator else (None, None, None)
    )
    if ref and ref.code == "UNRATE":
        population = "civilian_noninstitutional_16_plus"
    if ref and ref.code == "FX.OWN.TOTL.FE.ZS":
        population, denominator = "women_15_plus", "women_15_plus"
    price_basis = PRICE_BASES.get(key, "not_applicable") if indicator else None
    methodology = (
        (ref.code if ref else indicator.primary_source.code) if indicator else None
    )
    definition = {
        "concept": concept,
        "population": population,
        "denominator": denominator,
        "price_basis": price_basis,
        "methodology": methodology,
    }
    for field, expected in definition.items():
        if field in row and row[field] != expected:
            reasons.append(field)
    return definition


def _version(row, frequency, reasons):
    period, vintage = _day(row.get("period")), _day(row.get("vintage"))
    if (
        period is None
        or period.day != 1
        or (period.month - 1)
        % PERIOD_STEP.get(frequency if _text(frequency) else "", 1)
    ):
        reasons.append("period")
    if vintage is None:
        reasons.append("vintage")
    version = row.get("version", row.get("vintage"))
    if not _text(version) or row.get("version_reconstructible", True) is not True:
        reasons.append("version")
    retrieved = _stamp(row.get("retrieval_time"))
    first_collected = _stamp(row.get("first_collected", row.get("retrieval_time")))
    declared_chain = row.get("revision_chain")
    if "revision_chain" in row and (
        not isinstance(declared_chain, list)
        or not declared_chain
        or any(_day(item) is None for item in declared_chain)
        or declared_chain != sorted(set(declared_chain))
        or row.get("vintage") not in declared_chain
    ):
        reasons.append("revision_chain")
    if retrieved is None or first_collected is None or first_collected > retrieved:
        reasons.append("first_collected")
    return period, vintage, version, retrieved, first_collected


def _number(value):
    if type(value) is int:
        return -float_info.max <= value <= float_info.max
    return type(value) is float and isfinite(value)


def _publication(row, retrieved, reasons):
    release, publication_reason = confirmed_publication(dict(row))
    precision = row.get("publication_precision")
    if precision is None and release is not None:
        # The archive uses midnight UTC for calendar-day-only evidence.
        precision = "date" if release.time() == datetime.min.time() else "datetime"
    if precision not in (None, "date", "datetime", "unknown"):
        reasons.append("publication_precision")
    if release is not None and retrieved is not None and release > retrieved:
        publication_reason = "release_after_retrieval"
        release = None
    if precision == "unknown":
        publication_reason = "unknown_publication_precision"
        release = None
    elif precision == "datetime" and _day(row.get("release_time")):
        reasons.append("publication_precision")
    return release, precision, publication_reason


def audit(row: Mapping, batch_id: str) -> dict:
    """Return admission decisions and an evidence record without changing the row.

    A catalog source supplies definitions absent from legacy service rows. The
    stored vintage is the version key within the named batch. Publication
    evidence is independent of that key and of the ingestion timestamp.
    """
    reasons = []
    key, country = row.get("indicator_id"), row.get("country_iso3")
    indicator = CAT.get(key) if _text(key) else None
    raw_source = row.get("source")
    source = dict(raw_source) if isinstance(raw_source, Mapping) else {}
    source_id = (source.get("system"), source.get("code"))
    source_role = source.get("role")
    ref, role = _source_ref(indicator, source_id)
    if not indicator:
        reasons.append("indicator")
    if not ref or (source_role is not None and source_role != role):
        reasons.append("source")
    if (
        not _text(country)
        or country not in PANEL
        or (ref and ref.countries and country not in ref.countries)
    ):
        reasons.append("coverage")
    if row.get("subject", country) != country:
        reasons.append("subject")
    if not _text(batch_id) or row.get("batch_id", batch_id) != batch_id:
        reasons.append("batch")

    frequency = row.get("frequency")
    expected_frequency = indicator.frequency if indicator else None
    if ref and role == "fallback":
        expected_frequency = SUBANNUAL_FALLBACKS.get(ref.code, expected_frequency)
    if (
        not _text(frequency)
        or frequency not in PERIOD_STEP
        or frequency != expected_frequency
    ):
        reasons.append("frequency")
    if not indicator or row.get("unit") != indicator.unit:
        reasons.append("unit")

    definition = _definition(row, key, indicator, ref, reasons)
    period, vintage, version, retrieved, first_collected = _version(
        row, frequency, reasons
    )
    value = row.get("value")
    valid_value = _number(value)
    missing = value is None or bool(row.get("missing_reason"))
    bounded_rate = (
        definition["concept"] == "unemployed" and valid_value and not 0 <= value <= 100
    )
    if (value is not None and (not valid_value or missing)) or bounded_rate:
        reasons.append("value")

    link = row.get("source_url", source.get("url"))
    if link is None and ref:
        link = _link(source)
    if not _valid_url(link):
        reasons.append("source_url")
        link = None

    release, precision, publication_reason = _publication(row, retrieved, reasons)
    admitted = not reasons
    scope = "archive_only"
    if admitted:
        scope = "publication_and_description" if release else "description_only"
    if publication_reason:
        reasons.append(publication_reason)
    return {
        "admitted": admitted,
        "has_value": valid_value and not missing,
        "use_scope": scope,
        "publication_eligible": admitted and release is not None,
        "intraday_publication_eligible": admitted
        and release is not None
        and precision == "datetime",
        "reasons": reasons,
        "indicator_id": key if _text(key) else None,
        "subject": country if _text(country) else None,
        "source": {
            "system": source_id[0],
            "code": source_id[1],
            "role": source_role or role,
        },
        "source_url": link,
        "coverage": ref.coverage if ref else None,
        "version": version if _text(version) else None,
        "vintage": vintage.isoformat() if vintage else None,
        **definition,
        "unit": row.get("unit"),
        "frequency": frequency,
        "period": period.isoformat() if period else None,
        "publication": release.isoformat() if release else None,
        "publication_precision": (precision or "unknown") if release else "unknown",
        "first_collected": first_collected.isoformat() if first_collected else None,
        "first_collection_basis": "reported"
        if "first_collected" in row
        else "stored_retrieval",
        "batch_id": batch_id,
        "row_batch_id": row.get("batch_id"),
        "value": value if valid_value else None,
        "evidence_label": row.get("evidence_label"),
        "revision_chain": [vintage.isoformat()] if vintage else [],
        "retrieval_time": retrieved.isoformat() if retrieved else None,
        "reported_release_time": row.get("release_time"),
        "missing_reason": row.get("missing_reason"),
    }


def _archive(record, reason):
    """Keep the row and all reasons, revoke every form of eligibility."""
    record["reasons"].append(reason)
    record.update(
        admitted=False,
        publication_eligible=False,
        intraday_publication_eligible=False,
        use_scope="archive_only",
    )


def audit_rows(rows, batch_id):
    """Reconstruct stored chains and flag incompatible series without deleting evidence."""
    rows = list(rows)
    records = [audit(row, batch_id) for row in rows]
    series = defaultdict(list)
    for row, record in zip(rows, records, strict=True):
        series[record["indicator_id"]].append((row, record))
    for group in series.values():
        signatures = {
            (
                r["source"]["system"],
                r["source"]["code"],
                r["methodology"],
                r["price_basis"],
                r["frequency"],
            )
            for _, r in group
            if r["admitted"]
        }
        cells = defaultdict(list)
        for row, record in group:
            cells[record["subject"], record["period"]].append((row, record))
            if len(signatures) > 1:
                _archive(record, "incompatible_series")
        for cell in cells.values():
            chain = sorted({r["vintage"] for _, r in cell if r["vintage"]})
            version_signatures = defaultdict(set)
            for _, record in cell:
                version_signatures[record["vintage"]].add(
                    (record["version"], record["value"], record["has_value"])
                )
            if any(len(versions) > 1 for versions in version_signatures.values()):
                for _, record in cell:
                    _archive(record, "revision_conflict")
            for row, record in cell:
                record["revision_chain"] = chain
                declared = row.get("revision_chain")
                if (
                    isinstance(declared, list)
                    and all(_text(item) for item in declared)
                    and not set(declared).issubset(chain)
                ):
                    _archive(record, "incomplete_revision_chain")
    return records
