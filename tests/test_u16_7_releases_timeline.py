"""U16.7 worker B — independent fixture tests for ``features.releases_timeline``.

ALL DATA HERE IS FICTIONAL / SYNTHETIC / TEST-ONLY (every served row
``evidence_label="synthetic"``; the TSTX instrument does not exist). The GDPC1
vintage chain, the CPI look-ahead trap, the proxy series and the two market
sessions below are invented fixtures shaped like served ``ObservationOut`` rows
— never presented as observed macro/market data. No network, no DB, no clock
reads, no AppTest / from_file: pure-builder tests only.

Four layers, per evidence/U16.7/contract.md:

1. ENGINE CROSS-CHECKS against the EXISTING pure engines (views.replay /
   views.revisions / views.vintage_archive). They verify every hand-derived
   expectation used by the builder tests and pass independently of Agent A.
2. BUILDER tests (build_timeline / build_latest_updates / build_replay_timeline)
   against the FIXED contract interface. ``macropulse.features.releases_timeline``
   is Agent A's file, landing concurrently: it is imported guarded and an explicit
   fixture FAILS (never skips, never lowers an assertion) with a pending-A signal
   until it lands (the test_u16_5_research_cases.py / test_u16_6_country_profile.py
   pattern).
3. PURE AS-OF ALIGNMENT (align_publication_to_session) over the EXISTING fictional
   TSTX two-session fixture (tests/test_u16_3_market_adapter.py:45-68).
4. REGISTRY / SECOND-KIND / PURITY tests.

INDEPENDENT expected values (a DIFFERENT method than the engines):
- revision deltas via hand-written ``Decimal(repr)`` subtraction (the engines use
  overview._diff); the GDPC1 2024Q1 chain pins second-first = -19.020 EXACTLY,
  latest-first = +347.109, latest-second = +366.129;
- the three cutoffs via hand calendar arithmetic (first_release - 1 day; the
  first LATER confirmed release with a DIFFERENT value, so the same-value
  republication is NOT the revision point);
- timezone normalization via hand offset arithmetic (+5h / -2h) and explicit
  equal-instant comparison;
- replay selections via hand-derived publication-order constants (the trap is
  NEVER selected before its April 1 publication despite its Feb 1 vintage);
- market alignment via the hand-derived 16:00 UTC exchange close vs the
  publication instant (21:05Z / 21:03Z / 21:10Z are all AFTER close).
Numeric tolerance 1e-9 throughout; raw values are asserted EXACT (full precision).

CONTRACT AMBIGUITIES (reported, mirroring U16.5/U16.6 — followed literally here):
- ``values`` rows may be TimelineEvent dataclass instances OR plain dicts; the
  scanners normalize via dataclasses.asdict and pin the CONTRACT FIELDS exactly.
  build_replay_timeline values may be a flat row list OR a single
  {"timepoints": [...], "selection": {...}} wrapper; both are accepted, the
  CONTENT (three timepoint rows + one selection) is pinned.
- a per-event ``delta`` is read as the exact change vs a prior stored vintage of
  the SAME period. The contract pins "exact, consistent unit/precision" but not
  the reference, so for the later GDPC1 events a CLOSED candidate set of the two
  honest hand-derived references (vs-prior-vintage / vs-first-vintage) is
  accepted; the first vintage / single vintage / missing endpoint are None
  STRICTLY (never zero). The 2024-05-30 revision delta is -19.020 under BOTH
  references and is pinned exactly. The three-cutoff replay delta is the
  engine-reused three_timepoints.delta (-19.020), pinned exactly and GATED (None
  before the revision cutoff, the build_vintage_result 793-807 template).
- the date filter applies to the event's ORDERING date (confirmed publication
  when present, else stored vintage) — the no-look-ahead-consistent reading; the
  trap (vintage Feb 1, publication Apr 1) must NOT pass a March-only window.
- ``parameters`` filter keys use the contract's own kwarg names; the replay
  three cutoffs + selected are resolved under a CLOSED candidate-key list and
  fail loudly when absent. ``archive_state`` may live in parameters or prose.
- align_publication_to_session receives sessions in the EXISTING TSTX fixture
  shape and models the fictional exchange's 16:00 UTC close (CLOSE_HOUR_UTC)
  from the session date; ``cutoff`` accepts an ISO date string; "date" is treated
  as a KNOWN cutoff precision (the pinned macro convention — the full known
  vocabulary is not pinned). An unknown precision is refused: a returned
  alignment (status unknown_precision / unavailable) OR a ValueError — never
  available. A non-trading date is named, never imputed (session_close None).
- ``indicator_title`` accepts the curated naming.display_name OR the served full
  name (both honest). ``evidence_path`` must be non-empty and name a SPECIFIC
  evidence view (carry the period or vintage).
- the second "market_session" kind's resolver is TEST-ONLY (fictional TSTX); the
  real "macro_release" kind is pinned byte-unchanged by identity + asdict.

Run:
  PYTHONPATH=src ~/venvs/mp-dev/bin/python -m pytest \
    tests/test_u16_7_releases_timeline.py -q -p no:cacheprovider
"""

from __future__ import annotations

import copy
import dataclasses
import inspect
import json
import os
import subprocess
import sys
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from macropulse.case_study.macro_episodes import MACRO_EPISODES
from macropulse.features.result import FeatureResult
from macropulse.views import replay, revisions, vintage_archive
from macropulse.views.annotations import assert_no_causal_wording
from macropulse.views.naming import display_name
from macropulse.views.summary import SUMMARY_PREAMBLE

try:
    from macropulse.features import releases_timeline as rt
except ModuleNotFoundError:  # Agent A's module is landing concurrently.
    rt = None


@pytest.fixture()
def releases_timeline():
    """Fail (not skip) with an explicit pending-A signal until A's module lands."""
    if rt is None:
        pytest.fail(
            "pending-A: macropulse.features.releases_timeline has not landed yet"
        )
    return rt


# --- contract vocabularies (exact per evidence/U16.7/contract.md) ----------------

KNOWN_CAPS = frozenset(
    {
        "chronological_list",
        "latest_updates",
        "three_cutoff_replay",
        "evidence_link",
        "as_of_alignment",
        "filter_reset",
    }
)
EVENT_TYPES = (
    "confirmed_release",
    "revision",
    "stored_update",
    "contextual_event",
)
EVENT_FIELDS = (
    "event_id",
    "event_type",
    "economy",
    "indicator_id",
    "indicator_title",
    "observation_period",
    "confirmed_publication",
    "stored_vintage",
    "retrieval_time",
    "source_system",
    "source_code",
    "source_url",
    "evidence_path",
    "value",
    "delta",
    "unit",
    "precision",
    "timezone",
    "date_meaning",
    "uncertain_order",
    "missing_confirmation",
    "evidence_label",
)
ALIGNMENT_FIELDS = (
    "cutoff",
    "cutoff_precision",
    "session_id",
    "session_close",
    "publication",
    "available",
    "status",
    "reason",
)
ALIGNMENT_STATUSES = (
    "ok",
    "after_close",
    "unknown_precision",
    "non_trading",
    "unavailable",
)
_THREE_TIMEPOINTS = ("before_release", "after_first_release", "after_revision")

# --- synthetic served-row fixtures (the ObservationOut wire shape) --------------

TOL = 1e-9
GDPC1_ID = "gdp_real_level_usa"
GDPC1_UNIT = "billions_chained_2017_usd_saar"
GDPC1_NAME = "Real GDP level (quarterly, chained 2017 dollars)"
CPI_ID = "cpi_inflation"
CPI_UNIT = "percent_per_year"
IMPORT_INSTANT = "2026-12-16T10:00:00Z"
FRED_GDPC1_URL = "https://fred.stlouisfed.org/series/GDPC1"

META = {
    GDPC1_ID: {"name": GDPC1_NAME},
    CPI_ID: {"name": "Inflation, consumer prices (annual %)"},
    "unemployment_rate": {"name": "Unemployment, total (% of total labor force)"},
}

# Hand-derived GDPC1 2024Q1 constants (the test_u14_dashboard.gdpc1_chain pattern).
GDPC1_FIRST = 22768.866
GDPC1_SECOND = 22749.846
GDPC1_LATEST = 23115.975
DELTA_FIRST_TO_SECOND = float(Decimal("22749.846") - Decimal("22768.866"))  # -19.020
DELTA_SECOND_TO_LATEST = float(Decimal("23115.975") - Decimal("22749.846"))  # 366.129
DELTA_CHAIN = float(Decimal("23115.975") - Decimal("22768.866"))  # +347.109
BEFORE_CUTOFF = date(2024, 4, 24)  # first_release - 1 day (hand calendar math)
FIRST_RELEASE = date(2024, 4, 25)
REVISION_CUTOFF = date(2024, 5, 30)  # first LATER different-value release


def _obs(**overrides: object) -> dict:
    base: dict[str, object] = {
        "indicator_id": GDPC1_ID,
        "country_iso3": "USA",
        "period": "2024-01-01",
        "value": GDPC1_FIRST,
        "unit": GDPC1_UNIT,
        "frequency": "quarterly",
        "seasonal_adjustment": "seasonally_adjusted",
        "source": {
            "system": "fred",
            "code": "GDPC1",
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic fixture",
        },
        "release_time": "2024-04-25T00:00:00Z",
        "retrieval_time": IMPORT_INSTANT,
        "vintage": "2024-04-25",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None,
    }
    base.update(overrides)
    return base


def _gdpc1(vintage: str, value: float | None, period: str = "2024-01-01") -> dict:
    """A CONFIRMED GDPC1 row: release = vintage DATE at midnight UTC, retrieval
    is the fixed import instant (release != retrieval -> confirmed)."""
    return _obs(
        period=period,
        vintage=vintage,
        value=value,
        release_time=f"{vintage}T00:00:00Z",
        retrieval_time=IMPORT_INSTANT,
        missing_reason=None if value is not None else "synthetic_missing_value",
    )


def gdpc1_chain() -> list[dict]:
    """2024Q1 mirrors the probed real chain (U14 pattern): advance 22768.866 ->
    second 22749.846 (DOWNWARD) -> a same-value republication -> a later revision
    23115.975. The three-point delta is EXACTLY -19.020 (hand Decimal)."""
    return [
        _gdpc1("2024-04-25", GDPC1_FIRST),
        _gdpc1("2024-05-30", GDPC1_SECOND),
        _gdpc1("2024-06-27", GDPC1_SECOND),
        _gdpc1("2026-11-25", GDPC1_LATEST),
    ]


def _cpi(
    period: str,
    value: float | None,
    vintage: str,
    release: str,
    retrieval: str,
    country: str = "USA",
) -> dict:
    return _obs(
        indicator_id=CPI_ID,
        country_iso3=country,
        period=period,
        value=value,
        unit=CPI_UNIT,
        frequency="monthly",
        seasonal_adjustment="not_seasonally_adjusted",
        source={
            "system": "fred",
            "code": "CPIAUCSL",
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic fixture",
        },
        release_time=release,
        retrieval_time=retrieval,
        vintage=vintage,
        missing_reason=None if value is not None else "synthetic_missing_value",
    )


def jan_rows() -> list[dict]:
    """LOOK-AHEAD TRAP (the test_replay_lab._jan_rows pattern), out-of-order:
    initial 2.1 published Feb 10; revision 2.4 published Mar 15; TRAP 2.9 stored
    EARLY (vintage Feb 1) but published LATE (Apr 1); a proxy period 2025-01-01
    (release == retrieval -> ingestion proxy -> excluded)."""
    return [
        _cpi(
            "2026-01-01",
            2.9,
            "2026-02-01",
            "2026-04-01T13:30:00Z",
            "2026-02-01T14:00:00Z",
        ),
        _cpi(
            "2026-01-01",
            2.4,
            "2026-03-15",
            "2026-03-15T13:30:00Z",
            "2026-03-15T14:00:00Z",
        ),
        _cpi(
            "2026-01-01",
            2.1,
            "2026-02-10",
            "2026-02-10T13:30:00Z",
            "2026-02-10T14:00:00Z",
        ),
        _cpi(
            "2025-01-01",
            1.5,
            "2026-09-10",
            "2026-09-10T00:00:00Z",
            "2026-09-10T00:00:00Z",
        ),
    ]


def _proxyize(rows: list[dict]) -> list[dict]:
    """Mirror the verified REAL-data condition: release_time == retrieval_time
    for every row (an ingestion proxy, never a confirmed publication)."""
    out = []
    for r in rows:
        r2 = dict(r)
        r2["release_time"] = r2["retrieval_time"]
        out.append(r2)
    return out


def _mixed_economy_rows() -> list[dict]:
    return (
        jan_rows()
        + gdpc1_chain()
        + [
            _cpi(
                "2026-01-01",
                5.0,
                "2026-02-12",
                "2026-02-12T13:30:00Z",
                "2026-02-12T14:00:00Z",
                country="BRA",
            ),
            _cpi(
                "2026-01-01",
                5.5,
                "2026-03-20",
                "2026-03-20T13:30:00Z",
                "2026-03-20T14:00:00Z",
                country="BRA",
            ),
        ]
    )


def _updates_rows() -> list[dict]:
    """Confirmed USA cpi (the 2026-01-01 trap group only) + a proxy unemployment
    series (release == retrieval -> archive-only)."""
    rows = [r for r in jan_rows() if r["period"] == "2026-01-01"]
    rows.append(
        _obs(
            indicator_id="unemployment_rate",
            period="2026-01-01",
            value=4.5,
            unit="percent",
            frequency="monthly",
            source={
                "system": "fred",
                "code": "UNRATE",
                "role": "primary",
                "verified": "confirmed",
                "coverage": "synthetic fixture",
            },
            vintage="2026-09-10",
            release_time="2026-09-10T00:00:00Z",
            retrieval_time="2026-09-10T00:00:00Z",
        )
    )
    return rows


# --- the fictional TSTX two-session fixture (test_u16_3_market_adapter.py:45-68) -

INSTRUMENT_SYMBOL = "TSTX"
CLOSE_HOUR_UTC = 16  # the fictional exchange closes at 16:00 UTC
NON_TRADING_DATES = ["2026-12-12", "2026-12-13"]  # a weekend, never imputed


def _session(day: str, close: float, vintage: str, released: str) -> dict:
    return {
        "symbol": INSTRUMENT_SYMBOL,
        "date": day,
        "close": close,
        "unit": "index_points",
        "vintage": vintage,
        "release_time": released,
        "retrieval_time": released,
        "evidence_label": "synthetic",
    }


def tstx_sessions() -> list[dict]:
    """Two trading sessions; 2026-12-14 carries TWO vintages (a later revision
    published 2026-12-16T21:10Z, AFTER close). All releases are after 16:00Z."""
    return [
        _session("2026-12-14", 100.0, "2026-12-14", "2026-12-14T21:05:00Z"),
        _session("2026-12-15", 101.5, "2026-12-15", "2026-12-15T21:03:00Z"),
        _session("2026-12-14", 100.25, "2026-12-16", "2026-12-16T21:10:00Z"),
    ]


# --- envelope scanners (closed shapes; full precision; fail loudly) -------------


def _approx(a: float, b: float) -> bool:
    return abs(a - b) <= TOL


def _dump(obj: object) -> str:
    return json.dumps(obj, sort_keys=True, default=str)


def _value_dicts(result: FeatureResult) -> list[dict]:
    """values rows -> plain dicts. Accepts dataclass instances OR dict rows (the
    contract pins the FIELDS, not the container); fails loudly otherwise."""
    assert isinstance(result, FeatureResult)
    out: list[dict] = []
    for row in result.values:
        if dataclasses.is_dataclass(row) and not isinstance(row, type):
            out.append(dataclasses.asdict(row))
        elif isinstance(row, dict):
            out.append(row)
        else:
            pytest.fail(f"values row is neither a dataclass nor a dict: {row!r}")
    return out


def _assert_contract_events(events: list[dict]) -> None:
    for ev in events:
        missing = [f for f in EVENT_FIELDS if f not in ev]
        assert not missing, f"TimelineEvent contract fields missing: {missing}"
        assert ev["event_type"] in EVENT_TYPES
        assert isinstance(ev["event_id"], str) and ev["event_id"]
        assert isinstance(ev["date_meaning"], str) and ev["date_meaning"]
        assert isinstance(ev["evidence_path"], str) and ev["evidence_path"]
        assert ev["precision"] == "date"
        assert ev["timezone"] == "UTC"
        assert isinstance(ev["uncertain_order"], bool)
        assert isinstance(ev["missing_confirmation"], bool)


def _event_dicts(result: FeatureResult) -> list[dict]:
    events = _value_dicts(result)
    _assert_contract_events(events)
    return events


def _assert_value(actual: object, expected: float | None) -> None:
    """Exact value pin: a raw number within TOL, or the pinned full-precision
    repr string (assembly._fmt_value). None is named missing/unavailable, NEVER
    a number (missing never zero)."""
    if expected is None:
        if isinstance(actual, str):
            low = actual.lower()
            assert "missing" in low or "unavailable" in low, (
                f"absent value must be named missing/unavailable, got {actual!r}"
            )
            try:
                float(actual)
            except ValueError:
                return
            pytest.fail(f"missing value rendered as a number: {actual!r}")
        assert actual is None, f"expected missing (None), got {actual!r}"
        return
    if isinstance(actual, (int, float)) and not isinstance(actual, bool):
        assert _approx(float(actual), expected), (
            f"value {actual!r} != expected {expected!r} (tol {TOL})"
        )
        return
    if isinstance(actual, str):
        assert actual == repr(expected), (
            f"value string {actual!r} != full-precision {expected!r}"
        )
        return
    pytest.fail(f"value has an unsupported type: {actual!r}")


def _assert_delta(actual: object, expected: float | None) -> None:
    """delta is float|None by contract: None STRICTLY (never a string, never 0)."""
    if expected is None:
        assert actual is None, f"delta must be None (never zero), got {actual!r}"
    else:
        assert isinstance(actual, (int, float)) and not isinstance(actual, bool)
        assert _approx(float(actual), expected), (
            f"delta {actual!r} != exact {expected!r}"
        )


def _ordering_date(ev: dict) -> str:
    return ev["confirmed_publication"] or ev["stored_vintage"]


def _named(result: FeatureResult) -> str:
    parts = [str(x) for x in list(result.warnings) + list(result.exclusions)]
    return " ".join(parts) + " " + result.text_summary


def _dicts(obj: object):
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _dicts(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _dicts(v)


def _leaves(value: object):
    if isinstance(value, dict):
        for v in value.values():
            yield from _leaves(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _leaves(v)
    else:
        yield value


def _numbers(obj: object) -> list[float]:
    return [
        v
        for v in _leaves(obj)
        if isinstance(v, (int, float)) and not isinstance(v, bool)
    ]


def _delta_values(result: FeatureResult) -> list:
    """Every 'delta'/'revision_delta' leaf carried in values/parameters."""
    found = []
    for d in _dicts([result.values, result.parameters]):
        for key in ("delta", "revision_delta"):
            if key in d:
                found.append(d[key])
    return found


def _exclusion_entries(result: FeatureResult) -> list[dict]:
    out = []
    for e in result.exclusions:
        if isinstance(e, dict):
            out.append(e)
        else:
            out.append({"text": str(e)})
    return out


def _split_replay_values(result: FeatureResult) -> tuple[list[dict], list[dict]]:
    """(three timepoint rows, the rest). Accepts a flat row list OR a single
    {"timepoints": [...], "selection": {...}} wrapper."""
    rows = _value_dicts(result)
    if len(rows) == 1 and "timepoints" in rows[0]:
        wrapper = rows[0]
        tp = list(wrapper["timepoints"])
        sel = wrapper.get("selection")
        rest = [sel] if sel is not None else []
    else:
        tp = [r for r in rows if r.get("timepoint") in _THREE_TIMEPOINTS]
        rest = [r for r in rows if r.get("timepoint") not in _THREE_TIMEPOINTS]
    assert [r.get("timepoint") for r in tp] == list(_THREE_TIMEPOINTS), (
        f"expected three timepoint rows in order, got {tp!r}"
    )
    return tp, rest


_SEL_VALUE_KEYS = ("selected_value", "value")
_SEL_VINTAGE_KEYS = ("selected_vintage", "vintage")
_SEL_RELEASE_KEYS = ("confirmed_release", "confirmed_publication")


def _sel_field(row: dict, keys: tuple) -> object:
    for k in keys:
        if k in row:
            return row[k]
    pytest.fail(f"selection row missing all of {keys}: {row!r}")


def _selection_row(rest: list[dict]) -> dict:
    candidates = []
    for r in rest:
        if isinstance(r.get("selection"), dict):
            candidates.append(r["selection"])
        else:
            candidates.append(r)
    scored = [
        r
        for r in candidates
        if any(
            k in r
            for k in (
                "status",
                "selected_value",
                "value",
                "selected_vintage",
                "confirmed_release",
            )
        )
    ]
    assert len(scored) == 1, (
        f"expected exactly one selected-cutoff selection row, got {rest!r}"
    )
    return scored[0]


def _assert_absent(actual: object, allowed: set) -> None:
    if actual is None:
        return
    assert isinstance(actual, str) and actual.lower() in allowed, (
        f"absent field must be None or one of {allowed}, got {actual!r}"
    )


_BEFORE_KEYS = ("before_cutoff", "before_release", "before")
_FIRST_KEYS = (
    "first_release",
    "first_release_cutoff",
    "after_first_release",
    "first_cutoff",
)
_REVISION_KEYS = ("revision_cutoff", "after_revision", "revision")
_SELECTED_KEYS = ("cutoff", "selected_cutoff", "selected", "selected_timepoint")


def _param_cutoff(params: dict, candidates: tuple) -> str | None:
    for key in candidates:
        if key in params:
            v = params[key]
            if v is None:
                return None
            if isinstance(v, date):
                return v.isoformat()
            s = str(v)
            if s in ("unavailable", "latest", ""):
                return None
            return s
    pytest.fail(f"none of the cutoff keys {candidates} in parameters {params!r}")


def _assert_replay_params(
    result: FeatureResult,
    before: str | None,
    first: str | None,
    revision: str | None,
    selected: str | None,
) -> None:
    p = result.parameters
    assert _param_cutoff(p, _BEFORE_KEYS) == before
    assert _param_cutoff(p, _FIRST_KEYS) == first
    assert _param_cutoff(p, _REVISION_KEYS) == revision
    sel = None
    for key in _SELECTED_KEYS:
        if key in p:
            v = p[key]
            if v is None:
                sel = None
            elif isinstance(v, date):
                sel = v.isoformat()
            else:
                s = str(v)
                if s in ("latest", ""):
                    sel = None
                elif s in _THREE_TIMEPOINTS:
                    sel = {
                        "before_release": before,
                        "after_first_release": first,
                        "after_revision": revision,
                    }[s]
                else:
                    sel = s
            break
    else:
        pytest.fail(f"no selected-cutoff key {_SELECTED_KEYS} in parameters {p!r}")
    assert sel == selected, f"selected cutoff {sel!r} != {selected!r}"


def _instant(stamp: str) -> datetime:
    # Python 3.12+ fromisoformat parses the "Z" suffix directly (views/replay.py).
    return datetime.fromisoformat(stamp).astimezone(UTC)


def _replay(
    module,
    rows: list[dict],
    cutoff: date | None = None,
    period: str = "2024-01-01",
    unit: str = GDPC1_UNIT,
    indicator: str = GDPC1_ID,
    country: str = "USA",
) -> FeatureResult:
    return module.build_replay_timeline(
        rows,
        META,
        country_iso3=country,
        indicator_id=indicator,
        unit=unit,
        period=period,
        cutoff=cutoff,
    )


# =================================================================================
# LAYER 1 — ENGINE CROSS-CHECKS (existing engines; verify the hand expectations)
# =================================================================================


def test_engine_gdpc1_index_hand_utc_midnight() -> None:
    index = replay.confirmed_release_index(gdpc1_chain())
    key = ("USA", GDPC1_ID, GDPC1_UNIT, "2024-01-01")
    assert index == {
        (*key, "2024-04-25"): datetime(2024, 4, 25, tzinfo=UTC),
        (*key, "2024-05-30"): datetime(2024, 5, 30, tzinfo=UTC),
        (*key, "2024-06-27"): datetime(2024, 6, 27, tzinfo=UTC),
        (*key, "2026-11-25"): datetime(2026, 11, 25, tzinfo=UTC),
    }


def test_engine_gdpc1_three_timepoints_hand_cutoffs_values_delta() -> None:
    tp = vintage_archive.three_timepoints(
        gdpc1_chain(), "USA", GDPC1_ID, GDPC1_UNIT, "2024-01-01"
    )
    assert tp.before_cutoff == BEFORE_CUTOFF
    assert tp.first_release == FIRST_RELEASE
    assert tp.first_value == GDPC1_FIRST
    assert tp.first_vintage == "2024-04-25"
    # The revision point is the first LATER DIFFERENT-value release (May 30);
    # the same-value Jun 27 republication is NOT the revision point.
    assert tp.revision_cutoff == REVISION_CUTOFF
    assert tp.revision_value == GDPC1_SECOND
    assert tp.revision_vintage == "2024-05-30"
    assert tp.delta == DELTA_FIRST_TO_SECOND == -19.02
    assert tp.verified is True
    assert tp.rows == (
        {
            "timepoint": "before_release",
            "cutoff": "2024-04-24",
            "status": "after_cutoff",
            "vintage": "missing",
            "value": "missing (no reason recorded)",
            "confirmed_release": "unavailable",
        },
        {
            "timepoint": "after_first_release",
            "cutoff": "2024-04-25",
            "status": "ok",
            "vintage": "2024-04-25",
            "value": "22768.866",
            "confirmed_release": "2024-04-25",
        },
        {
            "timepoint": "after_revision",
            "cutoff": "2024-05-30",
            "status": "ok",
            "vintage": "2024-05-30",
            "value": "22749.846",
            "confirmed_release": "2024-05-30",
        },
    )


def test_engine_gdpc1_chain_delta_exact_decimal() -> None:
    chain = revisions.build_revision_chains(gdpc1_chain())[0]
    assert chain.status == "ok"
    assert chain.n_vintages == 4
    assert chain.timestamp_conflict is False
    assert chain.delta == DELTA_CHAIN == 347.109
    assert [p.vintage for p in chain.points] == [
        "2024-04-25",
        "2024-05-30",
        "2024-06-27",
        "2026-11-25",
    ]


def test_engine_gdpc1_marks_and_release_evidence_hand_pinned() -> None:
    marks = vintage_archive.vintage_marks(gdpc1_chain())
    assert marks == [
        {
            "country_iso3": "USA",
            "indicator_id": GDPC1_ID,
            "unit": GDPC1_UNIT,
            "period": "2024-01-01",
            "first_stored": "2024-04-25",
            "earliest_archive_visible": "2024-04-25",
            "confirmed_first_release": "2024-04-25",
            "n_vintages": 4,
            "n_value_changes": 2,
            "n_same_value_transitions": 1,
        }
    ]
    evidence = vintage_archive.release_evidence_rows(gdpc1_chain())
    assert evidence == [
        {
            "period": "2024-01-01",
            "vintage": "2024-04-25",
            "confirmed_release": "2024-04-25",
            "value": "22768.866",
            "precision": "date",
        },
        {
            "period": "2024-01-01",
            "vintage": "2024-05-30",
            "confirmed_release": "2024-05-30",
            "value": "22749.846",
            "precision": "date",
        },
        {
            "period": "2024-01-01",
            "vintage": "2024-06-27",
            "confirmed_release": "2024-06-27",
            "value": "22749.846",
            "precision": "date",
        },
        {
            "period": "2024-01-01",
            "vintage": "2026-11-25",
            "confirmed_release": "2026-11-25",
            "value": "23115.975",
            "precision": "date",
        },
    ]


@pytest.mark.parametrize(
    ("cutoff", "value", "vintage"),
    [
        (BEFORE_CUTOFF, None, None),
        (FIRST_RELEASE, GDPC1_FIRST, "2024-04-25"),
        (REVISION_CUTOFF, GDPC1_SECOND, "2024-05-30"),
        (date(2024, 6, 27), GDPC1_SECOND, "2024-06-27"),
        (None, GDPC1_LATEST, "2026-11-25"),
    ],
)
def test_engine_gdpc1_replay_hand_selections(cutoff, value, vintage) -> None:
    sel = replay.replay_at_cutoff(gdpc1_chain(), cutoff).selections[0]
    assert sel.selected_value == value  # None never zero-filled
    assert sel.selected_vintage == vintage
    if value is None:
        assert sel.status == "after_cutoff"
        assert sel.confirmed_release is None
    else:
        assert sel.status == "ok"
        # midnight-UTC convention: the release DATE equals the vintage date.
        assert sel.confirmed_release == vintage


@pytest.mark.parametrize(
    ("cutoff", "value"),
    [
        (date(2026, 2, 9), None),
        (date(2026, 2, 10), 2.1),
        (date(2026, 3, 15), 2.4),
        (date(2026, 4, 1), 2.9),
        (None, 2.9),
    ],
)
def test_engine_jan_trap_selection_by_publication(cutoff, value) -> None:
    res = replay.replay_at_cutoff(jan_rows(), cutoff)
    jan = next(s for s in res.selections if s.period == "2026-01-01")
    proxy = next(s for s in res.selections if s.period == "2025-01-01")
    assert jan.selected_value == value
    if value is None:
        assert jan.status == "after_cutoff"
    # The proxy period is ALWAYS excluded + reported; 1.5 never enters replay.
    assert proxy.status == "no_confirmed_release"
    assert proxy.selected_value is None
    assert any(
        e["period"] == "2025-01-01" and e["reason"] == "no_confirmed_release"
        for e in res.exclusions
    )


def test_engine_jan_chain_timestamp_conflict_flagged_not_reordered() -> None:
    chains = {c.period: c for c in revisions.build_revision_chains(jan_rows())}
    jan = chains["2026-01-01"]
    assert jan.timestamp_conflict is True
    # vintage order kept; release stamps preserved, never reordered.
    assert [p.vintage for p in jan.points] == [
        "2026-02-01",
        "2026-02-10",
        "2026-03-15",
    ]
    assert [p.release_time for p in jan.points] == [
        "2026-04-01T13:30:00Z",
        "2026-02-10T13:30:00Z",
        "2026-03-15T13:30:00Z",
    ]
    assert chains["2025-01-01"].status == "single_vintage"
    assert chains["2025-01-01"].delta is None  # never zero


def test_engine_equal_stamps_and_equal_instants_are_proxy() -> None:
    equal = _cpi(
        "2026-01-01",
        2.1,
        "2026-02-10",
        "2026-02-10T14:00:00Z",
        "2026-02-10T14:00:00Z",
    )
    assert replay.confirmed_release_index([equal]) == {}
    # 14:00+00:00 == 09:00-05:00: the SAME instant, different offsets -> proxy.
    offset = _cpi(
        "2026-01-01",
        2.1,
        "2026-02-10",
        "2026-02-10T14:00:00+00:00",
        "2026-02-10T09:00:00-05:00",
    )
    assert replay.confirmed_release_index([offset]) == {}


def test_engine_offset_and_naive_stamps_normalized_to_utc() -> None:
    key = ("USA", CPI_ID, CPI_UNIT, "2026-01-01", "2026-02-10")
    # 08:30-05:00 == 13:30Z (hand: +5h).
    offset = _cpi(
        "2026-01-01",
        2.1,
        "2026-02-10",
        "2026-02-10T08:30:00-05:00",
        "2026-02-10T14:00:00Z",
    )
    assert replay.confirmed_release_index([offset])[key] == datetime(
        2026, 2, 10, 13, 30, tzinfo=UTC
    )
    naive = _cpi(
        "2026-01-01",
        2.1,
        "2026-02-10",
        "2026-02-10T13:30:00",
        "2026-02-10T14:00:00",
    )
    assert replay.confirmed_release_index([naive])[key] == datetime(
        2026, 2, 10, 13, 30, tzinfo=UTC
    )


def test_engine_duplicate_identity_latest_confirmed_wins_order_independent() -> None:
    early = _cpi(
        "2026-01-01",
        2.1,
        "2026-02-10",
        "2026-02-10T13:30:00Z",
        "2026-02-10T14:00:00Z",
    )
    late = _cpi(
        "2026-01-01",
        2.1,
        "2026-02-10",
        "2026-02-11T13:30:00Z",
        "2026-02-11T14:00:00Z",
    )
    expected = {
        ("USA", CPI_ID, CPI_UNIT, "2026-01-01", "2026-02-10"): datetime(
            2026, 2, 11, 13, 30, tzinfo=UTC
        )
    }
    assert replay.confirmed_release_index([early, late]) == expected
    assert replay.confirmed_release_index([late, early]) == expected


@pytest.mark.parametrize("release", ["2026-02-10T23:59:00Z", "2026-02-10T23:59:59Z"])
def test_engine_release_on_cutoff_day_available(release) -> None:
    row = _cpi("2026-01-01", 2.1, "2026-02-10", release, "2026-02-11T00:00:00Z")
    sel = replay.replay_at_cutoff([row], date(2026, 2, 10)).selections[0]
    assert sel.status == "ok"
    assert sel.confirmed_release == "2026-02-10"
    assert sel.selected_value == 2.1


def test_engine_next_day_midnight_not_available() -> None:
    row = _cpi(
        "2026-01-01",
        2.1,
        "2026-02-11",
        "2026-02-11T00:00:00Z",
        "2026-02-11T00:00:30Z",
    )
    before = replay.replay_at_cutoff([row], date(2026, 2, 10)).selections[0]
    assert before.status == "after_cutoff"
    assert before.selected_row is None
    on_day = replay.replay_at_cutoff([row], date(2026, 2, 11)).selections[0]
    assert on_day.status == "ok"
    assert on_day.confirmed_release == "2026-02-11"


def test_engine_offset_release_crosses_utc_day_boundary() -> None:
    # 2026-02-11T01:00+02:00 == 2026-02-10T23:00Z (hand: -2h).
    row = _cpi(
        "2026-01-01",
        2.1,
        "2026-02-10",
        "2026-02-11T01:00:00+02:00",
        "2026-02-12T00:00:00Z",
    )
    ok = replay.replay_at_cutoff([row], date(2026, 2, 10)).selections[0]
    assert ok.status == "ok"
    assert ok.confirmed_release == "2026-02-10"  # the UTC date, not local Feb 11
    excluded = replay.replay_at_cutoff([row], date(2026, 2, 9)).selections[0]
    assert excluded.status == "after_cutoff"


def test_engine_proxy_only_archive_unavailable() -> None:
    rows = _proxyize(jan_rows())
    for cutoff in (None, date(2026, 12, 16)):
        res = replay.replay_at_cutoff(rows, cutoff)
        assert res.confirmed_release_count == 0
        assert res.archive_state == "unavailable"
        assert res.selected_rows == ()
        assert all(s.status == "no_confirmed_release" for s in res.selections)
        assert {e["reason"] for e in res.exclusions} == {"no_confirmed_release"}


def test_engine_single_confirmed_release_no_revision_point() -> None:
    rows = [_gdpc1("2024-04-25", GDPC1_FIRST)]
    tp = vintage_archive.three_timepoints(
        rows, "USA", GDPC1_ID, GDPC1_UNIT, "2024-01-01"
    )
    assert tp.revision_cutoff is None
    assert tp.delta is None  # never zero
    assert tp.verified is False
    assert tp.rows[2]["cutoff"] == "unavailable"
    assert tp.rows[2]["value"] == repr(GDPC1_FIRST)  # honest latest-mode verdict
    chain = revisions.build_revision_chains(rows)[0]
    assert chain.status == "single_vintage"
    assert chain.delta is None


def test_engine_missing_endpoint_no_comparable_delta_none() -> None:
    rows = [_gdpc1("2024-04-25", GDPC1_FIRST), _gdpc1("2024-05-30", None)]
    chain = revisions.build_revision_chains(rows)[0]
    assert chain.status == "no_comparable"
    assert chain.delta is None
    sel = replay.replay_at_cutoff(rows, REVISION_CUTOFF).selections[0]
    assert sel.status == "ok"
    assert sel.selected_value is None  # missing selected, never zero-filled


# =================================================================================
# LAYER 2 — build_timeline (the contract interface)
# =================================================================================


def test_timeline_event_dataclass_fields_exact(releases_timeline) -> None:
    fields = tuple(f.name for f in dataclasses.fields(releases_timeline.TimelineEvent))
    assert fields == EVENT_FIELDS


def test_timeline_envelope_and_event_contract(releases_timeline) -> None:
    result = releases_timeline.build_timeline(gdpc1_chain(), META)
    assert isinstance(result, FeatureResult)
    assert isinstance(result.feature_id, str) and result.feature_id
    events = _event_dicts(result)
    # A's model: one confirmed_release per publication identity (4) PLUS one
    # revision event per multi-vintage chain (1) = 5 event rows.
    assert len(events) == 5
    assert len({ev["event_id"] for ev in events}) == 5
    for ev in events:
        assert ev["economy"] == "USA"
        assert ev["indicator_id"] == GDPC1_ID
        assert ev["unit"] == GDPC1_UNIT
        assert ev["observation_period"] == "2024-01-01"
        assert ev["source_system"] == "fred"
        assert ev["source_code"] == "GDPC1"
        assert ev["source_url"] == FRED_GDPC1_URL
        assert ev["evidence_label"] == "synthetic"  # verbatim, never laundered
        assert ev["indicator_title"] in (
            display_name(GDPC1_ID, GDPC1_NAME),
            GDPC1_NAME,
        )
        # evidence_path links a SPECIFIC evidence view (names period or vintage).
        assert (
            ev["observation_period"] in ev["evidence_path"]
            or ev["stored_vintage"] in ev["evidence_path"]
        )
        assert_no_causal_wording(ev["date_meaning"])
    assert SUMMARY_PREAMBLE not in result.text_summary
    assert_no_causal_wording(result.text_summary)


def test_timeline_gdpc1_values_dates_exact_deltas(releases_timeline) -> None:
    events = _event_dicts(releases_timeline.build_timeline(gdpc1_chain(), META))
    confirmed = [ev for ev in events if ev["event_type"] == "confirmed_release"]
    revision_events = [ev for ev in events if ev["event_type"] == "revision"]
    # One confirmed_release per publication identity: the RAW value is exact and
    # a publication record carries NO delta. The chain delta lives on the revision
    # event; the three-point -19.020 lives in build_replay_timeline (pinned there).
    assert len(confirmed) == 4
    by_pub = {ev["confirmed_publication"]: ev for ev in confirmed}
    assert set(by_pub) == {
        "2024-04-25",
        "2024-05-30",
        "2024-06-27",
        "2026-11-25",
    }
    for pub, value in (
        ("2024-04-25", GDPC1_FIRST),
        ("2024-05-30", GDPC1_SECOND),
        ("2024-06-27", GDPC1_SECOND),
        ("2026-11-25", GDPC1_LATEST),
    ):
        _assert_value(by_pub[pub]["value"], value)
        _assert_delta(by_pub[pub]["delta"], None)
        assert by_pub[pub]["stored_vintage"] == pub
        assert by_pub[pub]["retrieval_time"] == IMPORT_INSTANT
    # Exactly one revision event per chain: latest stored vintage, exact
    # latest-minus-first stored delta (hand Decimal 23115.975 - 22768.866).
    assert len(revision_events) == 1
    rev = revision_events[0]
    assert rev["stored_vintage"] == "2026-11-25"
    assert rev["confirmed_publication"] == "2026-11-25"
    _assert_value(rev["value"], GDPC1_LATEST)
    _assert_delta(rev["delta"], DELTA_CHAIN)  # +347.109 exact, never zero
    for ev in events:
        assert ev["missing_confirmation"] is False
        assert ev["uncertain_order"] is False


def test_timeline_chronological_publication_order_trap_never_promoted(
    releases_timeline,
) -> None:
    events = _event_dicts(releases_timeline.build_timeline(jan_rows(), META))
    dates = [_ordering_date(ev) for ev in events]
    assert dates == sorted(dates)
    # 3 confirmed_release + 1 revision (at the Mar 15 latest stored vintage) +
    # 1 proxy stored_update; the trap publication sorts AFTER the Mar 15 revision.
    assert dates == [
        "2026-02-10",
        "2026-03-15",
        "2026-03-15",
        "2026-04-01",
        "2026-09-10",
    ]
    trap = next(ev for ev in events if ev["stored_vintage"] == "2026-02-01")
    assert trap["confirmed_publication"] == "2026-04-01"
    # The trap sorts AFTER the Mar 15 revision despite its EARLIER vintage.
    assert dates.index("2026-04-01") > dates.index("2026-03-15")


def test_timeline_retrieval_never_promotes_to_publication(releases_timeline) -> None:
    rows = jan_rows() + [
        _cpi(
            "2024-01-01",
            3.0,
            "2025-06-01",
            "2026-12-01T00:00:00Z",
            "2026-12-01T00:00:00Z",
        )
    ]
    events = _event_dicts(releases_timeline.build_timeline(rows, META))
    first = events[0]
    # EARLIEST vintage sorts FIRST despite the LATEST retrieval (proxy).
    assert first["stored_vintage"] == "2025-06-01"
    assert first["confirmed_publication"] is None
    assert first["missing_confirmation"] is True
    assert first["event_type"] == "stored_update"
    assert first["retrieval_time"] == "2026-12-01T00:00:00Z"


def test_timeline_four_date_kinds_distinct_in_display(releases_timeline) -> None:
    events = _event_dicts(releases_timeline.build_timeline(jan_rows(), META))
    trap = next(ev for ev in events if ev["stored_vintage"] == "2026-02-01")
    kinds = {
        trap["observation_period"],
        trap["confirmed_publication"],
        trap["stored_vintage"],
        trap["retrieval_time"],
    }
    assert kinds == {
        "2026-01-01",
        "2026-04-01",
        "2026-02-01",
        "2026-02-01T14:00:00Z",
    }
    assert len(kinds) == 4
    assert isinstance(trap["date_meaning"], str) and trap["date_meaning"]


def test_timeline_proxy_only_stored_update_never_publication(releases_timeline) -> None:
    result = releases_timeline.build_timeline(_proxyize(jan_rows()), META)
    events = _event_dicts(result)
    # 4 stored identities + 1 stored-revision event; NONE is ever a publication.
    assert len(events) == 5
    for ev in events:
        assert ev["event_type"] in ("stored_update", "revision")
        assert ev["confirmed_publication"] is None
        assert ev["missing_confirmation"] is True
        assert any(
            w in ev["date_meaning"].lower() for w in ("stored", "vintage", "ingest")
        )
    named = _named(result).lower()
    assert "proxy" in named or "unavailable" in named


def test_timeline_uncertain_order_flagged_from_timestamp_conflict(
    releases_timeline,
) -> None:
    events = _event_dicts(releases_timeline.build_timeline(jan_rows(), META))
    jan = [ev for ev in events if ev["observation_period"] == "2026-01-01"]
    assert len(jan) == 4  # 3 confirmed_release + 1 revision, all flagged
    assert all(ev["uncertain_order"] is True for ev in jan)
    proxy = next(ev for ev in events if ev["observation_period"] == "2025-01-01")
    assert proxy["uncertain_order"] is False
    clean = _event_dicts(releases_timeline.build_timeline(gdpc1_chain(), META))
    assert all(ev["uncertain_order"] is False for ev in clean)


def test_timeline_dedup_latest_wins_order_independent(releases_timeline) -> None:
    early = _cpi(
        "2026-01-01",
        2.1,
        "2026-02-10",
        "2026-02-10T13:30:00Z",
        "2026-02-10T14:00:00Z",
    )
    late = _cpi(
        "2026-01-01",
        2.1,
        "2026-02-10",
        "2026-02-11T13:30:00Z",
        "2026-02-11T14:00:00Z",
    )
    a = releases_timeline.build_timeline([early, late], META)
    b = releases_timeline.build_timeline([late, early], META)
    ea = _event_dicts(a)
    assert len(ea) == 1  # repeated ingestion deduped by _release_key identity
    assert ea[0]["confirmed_publication"] == "2026-02-11"  # latest confirmed wins
    _assert_value(ea[0]["value"], 2.1)
    assert _dump(_value_dicts(a)) == _dump(_value_dicts(b))


def test_timeline_timezone_equal_instants_proxy_offset_utc_date(
    releases_timeline,
) -> None:
    rows = [
        # equal instant, different offsets -> proxy.
        _cpi(
            "2026-01-01",
            2.1,
            "2026-02-10",
            "2026-02-10T14:00:00+00:00",
            "2026-02-10T09:00:00-05:00",
        ),
        # 08:30-05:00 == 13:30Z same UTC day.
        _cpi(
            "2026-02-01",
            2.2,
            "2026-03-10",
            "2026-03-10T08:30:00-05:00",
            "2026-03-10T14:00:00Z",
        ),
        # 2026-04-11T01:00+02:00 == 2026-04-10T23:00Z (hand: -2h).
        _cpi(
            "2026-03-01",
            2.3,
            "2026-04-10",
            "2026-04-11T01:00:00+02:00",
            "2026-04-12T00:00:00Z",
        ),
    ]
    events = {
        ev["observation_period"]: ev
        for ev in _event_dicts(releases_timeline.build_timeline(rows, META))
    }
    assert events["2026-01-01"]["confirmed_publication"] is None
    assert events["2026-01-01"]["missing_confirmation"] is True
    assert events["2026-02-01"]["confirmed_publication"] == "2026-03-10"
    # the UTC date, not the local Apr 11.
    assert events["2026-03-01"]["confirmed_publication"] == "2026-04-10"
    assert events["2026-03-01"]["missing_confirmation"] is False


def test_timeline_filter_economy_and_indicator(releases_timeline) -> None:
    rows = _mixed_economy_rows()
    usa = releases_timeline.build_timeline(rows, META, economy="USA")
    events = _event_dicts(usa)
    assert events and all(ev["economy"] == "USA" for ev in events)
    assert "BRA" in _named(usa)  # filtered-out named
    assert usa.parameters.get("economy") == "USA"
    ind = releases_timeline.build_timeline(rows, META, indicator_id=CPI_ID)
    ind_events = _event_dicts(ind)
    assert ind_events and all(ev["indicator_id"] == CPI_ID for ev in ind_events)
    assert GDPC1_ID in _named(ind)  # the filtered-out indicator named
    assert ind.parameters.get("indicator_id") == CPI_ID
    both = releases_timeline.build_timeline(
        rows, META, economy="BRA", indicator_id=CPI_ID
    )
    evs = _event_dicts(both)
    assert len(evs) == 3  # 2 BRA confirmed_release + 1 BRA revision
    assert all(ev["economy"] == "BRA" for ev in evs)


def test_timeline_filter_date_window_uses_publication_not_vintage(
    releases_timeline,
) -> None:
    result = releases_timeline.build_timeline(
        jan_rows(), META, date_from="2026-03-01", date_to="2026-03-31"
    )
    events = _event_dicts(result)
    # confirmed_release 2.4 + the chain revision event, both at the Mar 15 pub.
    assert len(events) == 2
    assert all(ev["confirmed_publication"] == "2026-03-15" for ev in events)
    assert any(ev["value"] == 2.4 for ev in events)
    # the trap (vintage Feb 1, publication Apr 1) is OUTSIDE the March window.
    assert all(ev["stored_vintage"] != "2026-02-01" for ev in events)
    p = result.parameters
    assert str(p.get("date_from")) == "2026-03-01"
    assert str(p.get("date_to")) == "2026-03-31"
    # the window is INCLUSIVE on both ends.
    edge = releases_timeline.build_timeline(
        jan_rows(), META, date_from="2026-02-10", date_to="2026-02-10"
    )
    edge_events = _event_dicts(edge)
    assert len(edge_events) == 1
    assert edge_events[0]["confirmed_publication"] == "2026-02-10"


def test_timeline_filter_event_types_and_unsupported_named(releases_timeline) -> None:
    proxy = _proxyize(jan_rows())
    stored = releases_timeline.build_timeline(
        proxy, META, event_types=["stored_update"]
    )
    assert len(_event_dicts(stored)) == 4
    confirmed = releases_timeline.build_timeline(
        proxy, META, event_types=["confirmed_release"]
    )
    assert _event_dicts(confirmed) == []  # none exist; never fabricated
    named = _named(confirmed).lower()
    assert "confirmed_release" in named or "unavailable" in named
    assert set(confirmed.parameters.get("event_types")) == {"confirmed_release"}


def test_timeline_filter_reset_restores_full_envelope(releases_timeline) -> None:
    rows = _mixed_economy_rows()
    baseline = releases_timeline.build_timeline(rows, META)
    filtered = releases_timeline.build_timeline(
        rows,
        META,
        economy="USA",
        indicator_id=CPI_ID,
        date_from="2026-03-01",
        date_to="2026-03-31",
        event_types=["revision"],
    )
    reset = releases_timeline.build_timeline(rows, META)
    assert _dump(_value_dicts(reset)) == _dump(_value_dicts(baseline))
    assert len(_event_dicts(filtered)) < len(_event_dicts(baseline))
    p = reset.parameters
    for key in ("economy", "indicator_id", "date_from", "date_to", "event_types"):
        assert p.get(key) is None


def test_timeline_out_of_order_input_order_independent_and_pure(
    releases_timeline,
) -> None:
    rows = jan_rows()
    snapshot = copy.deepcopy(rows)
    base = releases_timeline.build_timeline(rows, META)
    rev = releases_timeline.build_timeline(list(reversed(rows)), META)
    rot = releases_timeline.build_timeline(rows[2:] + rows[:2], META)
    assert (
        _dump(_value_dicts(base))
        == _dump(_value_dicts(rev))
        == _dump(_value_dicts(rot))
    )
    assert rows == snapshot  # never mutated


def test_timeline_missing_value_never_zero(releases_timeline) -> None:
    rows = [_gdpc1("2024-04-25", GDPC1_FIRST), _gdpc1("2024-05-30", None)]
    result = releases_timeline.build_timeline(rows, META)
    events = _event_dicts(result)
    missing = next(ev for ev in events if ev["stored_vintage"] == "2024-05-30")
    assert missing["value"] is None  # RAW exact: None, never 0.0
    assert missing["delta"] is None  # no_comparable: never zero
    named = _named(result).lower()
    assert "missing" in named or "not comparable" in named


def test_timeline_single_vintage_delta_none_never_zero(releases_timeline) -> None:
    result = releases_timeline.build_timeline([_gdpc1("2024-04-25", GDPC1_FIRST)], META)
    events = _event_dicts(result)
    assert len(events) == 1
    assert events[0]["delta"] is None
    named = _named(result).lower()
    assert "single vintage" in named or "unavailable" in named


def test_timeline_evidence_label_verbatim_never_laundered(releases_timeline) -> None:
    rows = gdpc1_chain()
    rows[1]["evidence_label"] = "mocked"
    rows[2]["evidence_label"] = "external"
    events = _event_dicts(releases_timeline.build_timeline(rows, META))
    by_vintage = {ev["stored_vintage"]: ev for ev in events}
    assert by_vintage["2024-04-25"]["evidence_label"] == "synthetic"
    assert by_vintage["2024-05-30"]["evidence_label"] == "mocked"
    assert by_vintage["2024-06-27"]["evidence_label"] == "external"


def test_timeline_contextual_events_sourced_non_causal(releases_timeline) -> None:
    rows = [
        _cpi(
            "2020-01-01",
            2.0,
            "2020-02-10",
            "2020-02-10T13:30:00Z",
            "2020-02-10T14:00:00Z",
        )
    ]
    result = releases_timeline.build_timeline(rows, META)
    events = _event_dicts(result)
    contextual = [ev for ev in events if ev["event_type"] == "contextual_event"]
    urls = {e.source_url for e in MACRO_EPISODES}
    for ev in contextual:
        assert ev["source_url"] in urls  # sourced from MACRO_EPISODES only
        assert ev["evidence_label"] == "external"
        assert_no_causal_wording(ev["date_meaning"])
    assert_no_causal_wording(result.text_summary)
    # No invented holiday registry: every non-contextual event traces to a row.
    served = {
        (r["country_iso3"], r["indicator_id"], r["period"], r["vintage"]) for r in rows
    }
    for ev in events:
        if ev["event_type"] != "contextual_event":
            assert (
                ev["economy"],
                ev["indicator_id"],
                ev["observation_period"],
                ev["stored_vintage"],
            ) in served


def test_timeline_explicit_confirmed_releases_index_honored(releases_timeline) -> None:
    rows = gdpc1_chain()
    index = replay.confirmed_release_index(rows)
    a = releases_timeline.build_timeline(rows, META)
    b = releases_timeline.build_timeline(rows, META, confirmed_releases=index)
    assert _dump(_value_dicts(a)) == _dump(_value_dicts(b))


def test_timeline_fallback_component_free_no_preamble(releases_timeline) -> None:
    rows = gdpc1_chain()
    result = releases_timeline.build_timeline(rows, META)
    text = releases_timeline.timeline_fallback(rows, META)
    assert isinstance(text, str) and text
    assert text == result.text_summary
    assert SUMMARY_PREAMBLE not in text
    assert_no_causal_wording(text)


# =================================================================================
# LAYER 2 — build_latest_updates (compact Overview feed)
# =================================================================================

_CONFIRMED_KEYS = (
    "latest_confirmed_release",
    "confirmed_release",
    "confirmed_publication",
)


def _entry_field(entry: dict, keys: tuple) -> object:
    for k in keys:
        if k in entry:
            return entry[k]
    pytest.fail(f"latest-updates entry missing all of {keys}: {entry!r}")


def _update_entry(entries: list[dict], indicator_id: str) -> dict:
    matches = [r for r in entries if r.get("indicator_id") == indicator_id]
    assert len(matches) == 1, (
        f"expected one latest-updates entry for {indicator_id}, got {matches!r}"
    )
    return matches[0]


def test_latest_updates_confirmed_vs_stored_distinct(releases_timeline) -> None:
    result = releases_timeline.build_latest_updates(_updates_rows(), META)
    assert isinstance(result, FeatureResult)
    entries = _value_dicts(result)
    cpi = _update_entry(entries, CPI_ID)
    # A projects latest_releases_rows under latest_release_panel: the max
    # CONFIRMED release (hand: the Apr 1 trap publication) ...
    panel = cpi["latest_release_panel"]
    assert str(panel["latest_confirmed_release"]) == "2026-04-01"
    # ... DISTINCT from the max STORED vintage (hand: Mar 15).
    assert str(panel["latest_stored_vintage"]) == "2026-03-15"
    unemp = _update_entry(entries, "unemployment_rate")
    uc = unemp["latest_release_panel"]["latest_confirmed_release"]
    assert uc is None or "unavailable" in str(uc).lower()  # never fabricated
    assert "2026-09-10" not in str(uc)  # retrieval proxy never a publication
    assert SUMMARY_PREAMBLE not in result.text_summary


def test_latest_updates_limit_compact(releases_timeline) -> None:
    rows = _updates_rows()
    default = releases_timeline.build_latest_updates(rows, META)
    assert len(default.values) <= 8
    one = releases_timeline.build_latest_updates(rows, META, limit=1)
    assert len(one.values) <= 1


def test_latest_updates_proxy_never_ingestion_as_publication(releases_timeline) -> None:
    result = releases_timeline.build_latest_updates(_proxyize(jan_rows()), META)
    for entry in _value_dicts(result):
        confirmed = _entry_field(entry, _CONFIRMED_KEYS)
        assert confirmed is None or "unavailable" in str(confirmed).lower()
    named = _named(result).lower()
    assert "unavailable" in named or "proxy" in named


def test_latest_updates_empty_input_no_fabrication(releases_timeline) -> None:
    result = releases_timeline.build_latest_updates([], META)
    assert isinstance(result, FeatureResult)
    assert result.values == []


# =================================================================================
# LAYER 2 — build_replay_timeline (three-cutoff replay, no look-ahead)
# =================================================================================


def test_replay_timeline_three_timepoints_and_parameters_hand_pinned(
    releases_timeline,
) -> None:
    result = _replay(releases_timeline, gdpc1_chain(), cutoff=REVISION_CUTOFF)
    tp, rest = _split_replay_values(result)
    assert tp[0]["cutoff"] == "2024-04-24"
    assert tp[0]["status"] == "after_cutoff"
    assert tp[0]["confirmed_release"] == "unavailable"
    assert tp[1]["cutoff"] == "2024-04-25"
    assert tp[1]["status"] == "ok"
    _assert_value(tp[1]["value"], GDPC1_FIRST)
    assert tp[1]["vintage"] == "2024-04-25"
    assert tp[1]["confirmed_release"] == "2024-04-25"
    assert tp[2]["cutoff"] == "2024-05-30"
    assert tp[2]["status"] == "ok"
    _assert_value(tp[2]["value"], GDPC1_SECOND)
    assert tp[2]["vintage"] == "2024-05-30"
    assert tp[2]["confirmed_release"] == "2024-05-30"
    _assert_replay_params(
        result, "2024-04-24", "2024-04-25", "2024-05-30", "2024-05-30"
    )
    assert len(rest) == 1  # exactly one selected-cutoff selection


def test_replay_timeline_before_publication_no_lookahead(releases_timeline) -> None:
    result = _replay(releases_timeline, gdpc1_chain(), cutoff=BEFORE_CUTOFF)
    _, rest = _split_replay_values(result)
    sel = _selection_row(rest)
    assert _sel_field(sel, ("status",)) == "after_cutoff"
    _assert_value(_sel_field(sel, _SEL_VALUE_KEYS), None)
    _assert_absent(_sel_field(sel, _SEL_VINTAGE_KEYS), {"missing", "unavailable"})
    _assert_absent(_sel_field(sel, _SEL_RELEASE_KEYS), {"unavailable"})
    # The later revision / trap values are NEVER selected before publication.
    assert GDPC1_LATEST not in _numbers(sel)
    assert GDPC1_SECOND not in _numbers(sel)
    # Gated delta: the revision is not public -> None, never -19.020.
    assert all(d is None for d in _delta_values(result))


def test_replay_timeline_after_first_release_first_value_only(
    releases_timeline,
) -> None:
    result = _replay(releases_timeline, gdpc1_chain(), cutoff=FIRST_RELEASE)
    _, rest = _split_replay_values(result)
    sel = _selection_row(rest)
    assert _sel_field(sel, ("status",)) == "ok"
    _assert_value(_sel_field(sel, _SEL_VALUE_KEYS), GDPC1_FIRST)
    assert _sel_field(sel, _SEL_VINTAGE_KEYS) == "2024-04-25"
    assert _sel_field(sel, _SEL_RELEASE_KEYS) == "2024-04-25"
    assert GDPC1_LATEST not in _numbers(sel)
    assert GDPC1_SECOND not in _numbers(sel)
    assert all(d is None for d in _delta_values(result))  # revision not public


def test_replay_timeline_after_revision_revised_value_exact_delta(
    releases_timeline,
) -> None:
    result = _replay(releases_timeline, gdpc1_chain(), cutoff=REVISION_CUTOFF)
    _, rest = _split_replay_values(result)
    sel = _selection_row(rest)
    assert _sel_field(sel, ("status",)) == "ok"
    _assert_value(_sel_field(sel, _SEL_VALUE_KEYS), GDPC1_SECOND)
    assert _sel_field(sel, _SEL_VINTAGE_KEYS) == "2024-05-30"
    assert _sel_field(sel, _SEL_RELEASE_KEYS) == "2024-05-30"
    deltas = _delta_values(result)
    assert any(
        isinstance(d, (int, float))
        and not isinstance(d, bool)
        and _approx(d, DELTA_FIRST_TO_SECOND)
        for d in deltas
    ), f"exact revision delta -19.020 absent from {deltas!r}"
    assert GDPC1_LATEST not in _numbers(sel)  # the 2026 revision still not public


@pytest.mark.parametrize(
    ("cutoff", "value", "vintage"),
    [
        (None, GDPC1_LATEST, "2026-11-25"),
        (date(2024, 6, 27), GDPC1_SECOND, "2024-06-27"),
    ],
)
def test_replay_timeline_latest_and_same_value_republication(
    releases_timeline, cutoff, value, vintage
) -> None:
    result = _replay(releases_timeline, gdpc1_chain(), cutoff=cutoff)
    _, rest = _split_replay_values(result)
    sel = _selection_row(rest)
    assert _sel_field(sel, ("status",)) == "ok"
    _assert_value(_sel_field(sel, _SEL_VALUE_KEYS), value)
    assert _sel_field(sel, _SEL_VINTAGE_KEYS) == vintage
    assert _sel_field(sel, _SEL_RELEASE_KEYS) == vintage


def test_replay_timeline_boundary_day_inclusive_next_midnight_excluded(
    releases_timeline,
) -> None:
    on_day = [
        _cpi(
            "2026-01-01",
            2.1,
            "2026-02-10",
            "2026-02-10T23:59:59Z",
            "2026-02-11T00:00:00Z",
        )
    ]
    sel = _selection_row(
        _split_replay_values(
            _replay(
                releases_timeline,
                on_day,
                cutoff=date(2026, 2, 10),
                period="2026-01-01",
                unit=CPI_UNIT,
                indicator=CPI_ID,
            )
        )[1]
    )
    assert _sel_field(sel, ("status",)) == "ok"
    _assert_value(_sel_field(sel, _SEL_VALUE_KEYS), 2.1)
    next_day = [
        _cpi(
            "2026-01-01",
            2.1,
            "2026-02-11",
            "2026-02-11T00:00:00Z",
            "2026-02-11T00:00:30Z",
        )
    ]
    before = _selection_row(
        _split_replay_values(
            _replay(
                releases_timeline,
                next_day,
                cutoff=date(2026, 2, 10),
                period="2026-01-01",
                unit=CPI_UNIT,
                indicator=CPI_ID,
            )
        )[1]
    )
    assert _sel_field(before, ("status",)) == "after_cutoff"
    _assert_value(_sel_field(before, _SEL_VALUE_KEYS), None)
    on = _selection_row(
        _split_replay_values(
            _replay(
                releases_timeline,
                next_day,
                cutoff=date(2026, 2, 11),
                period="2026-01-01",
                unit=CPI_UNIT,
                indicator=CPI_ID,
            )
        )[1]
    )
    assert _sel_field(on, ("status",)) == "ok"


def test_replay_timeline_proxy_only_unavailable_never_plotted(
    releases_timeline,
) -> None:
    rows = [
        _cpi(
            "2025-01-01",
            1.5,
            "2026-09-10",
            "2026-09-10T00:00:00Z",
            "2026-09-10T00:00:00Z",
        )
    ]
    for cutoff in (None, date(2026, 12, 16)):
        result = _replay(
            releases_timeline,
            rows,
            cutoff=cutoff,
            period="2025-01-01",
            unit=CPI_UNIT,
            indicator=CPI_ID,
        )
        _, rest = _split_replay_values(result)
        sel = _selection_row(rest)
        assert _sel_field(sel, ("status",)) == "no_confirmed_release"
        _assert_value(_sel_field(sel, _SEL_VALUE_KEYS), None)  # 1.5 never plotted
        assert 1.5 not in _numbers(sel)
        named = _named(result).lower()
        assert "unavailable" in named
        assert (
            result.parameters.get("archive_state") == "unavailable"
            or "unavailable" in named
        )
        excl = _exclusion_entries(result)
        matched = [
            e
            for e in excl
            if e.get("period") == "2025-01-01" or "2025-01-01" in e.get("text", "")
        ]
        assert matched
        for e in matched:
            if "reason" in e:
                assert e["reason"] == "no_confirmed_release"
                assert {"period", "reason", "detail", "n_vintages"} <= set(e)


def test_replay_timeline_single_confirmed_release_unverified(
    releases_timeline,
) -> None:
    rows = [_gdpc1("2024-04-25", GDPC1_FIRST)]
    result = _replay(releases_timeline, rows, cutoff=None)
    tp, rest = _split_replay_values(result)
    assert tp[2]["cutoff"] == "unavailable"  # no distinct revision point
    _assert_replay_params(result, "2024-04-24", "2024-04-25", None, None)
    assert all(d is None for d in _delta_values(result))
    sel = _selection_row(rest)
    assert _sel_field(sel, ("status",)) == "ok"
    _assert_value(_sel_field(sel, _SEL_VALUE_KEYS), GDPC1_FIRST)


@pytest.mark.parametrize(
    ("cutoff", "value"),
    [(date(2026, 2, 10), 2.1), (date(2026, 3, 15), 2.4), (date(2026, 4, 1), 2.9)],
)
def test_replay_timeline_jan_trap_never_selected_before_publication(
    releases_timeline, cutoff, value
) -> None:
    result = _replay(
        releases_timeline,
        jan_rows(),
        cutoff=cutoff,
        period="2026-01-01",
        unit=CPI_UNIT,
        indicator=CPI_ID,
    )
    _, rest = _split_replay_values(result)
    sel = _selection_row(rest)
    assert _sel_field(sel, ("status",)) == "ok"
    _assert_value(_sel_field(sel, _SEL_VALUE_KEYS), value)
    if cutoff < date(2026, 4, 1):
        assert 2.9 not in _numbers(sel)  # the trap never selected early


def test_replay_timeline_order_independent_and_pure(releases_timeline) -> None:
    rows = gdpc1_chain()
    snapshot = copy.deepcopy(rows)
    a = _replay(releases_timeline, rows, cutoff=REVISION_CUTOFF)
    b = _replay(releases_timeline, list(reversed(rows)), cutoff=REVISION_CUTOFF)
    assert _dump(_value_dicts(a)) == _dump(_value_dicts(b))
    assert rows == snapshot


def test_replay_timeline_explicit_index_honored(releases_timeline) -> None:
    rows = gdpc1_chain()
    a = _replay(releases_timeline, rows, cutoff=REVISION_CUTOFF)
    b = releases_timeline.build_replay_timeline(
        rows,
        META,
        country_iso3="USA",
        indicator_id=GDPC1_ID,
        unit=GDPC1_UNIT,
        period="2024-01-01",
        cutoff=REVISION_CUTOFF,
        confirmed_releases=replay.confirmed_release_index(rows),
    )
    assert _dump(_value_dicts(a)) == _dump(_value_dicts(b))


# =================================================================================
# LAYER 3 — PURE AS-OF ALIGNMENT (the fictional TSTX two-session fixture)
# =================================================================================


def _align(
    module,
    publication: str | None,
    cutoff: str,
    precision: str = "date",
    sessions: list[dict] | None = None,
):
    return module.align_publication_to_session(
        tstx_sessions() if sessions is None else sessions,
        publication,
        cutoff=cutoff,
        cutoff_precision=precision,
    )


def test_alignment_dataclass_fields_and_status_vocabulary(releases_timeline) -> None:
    fields = tuple(f.name for f in dataclasses.fields(releases_timeline.AsOfAlignment))
    assert fields == ALIGNMENT_FIELDS
    # No price/value field: forward-fill of unobserved prices is structurally
    # impossible (the alignment carries availability, never a close).
    assert not ({"close", "value", "price"} & set(fields))
    a = _align(releases_timeline, "2026-12-15T15:00:00Z", "2026-12-15")
    assert a.status in ALIGNMENT_STATUSES
    assert isinstance(a.available, bool)
    assert isinstance(a.reason, str) and a.reason


def test_alignment_after_close_cannot_join_earlier_close(releases_timeline) -> None:
    # CONTRACT (req 5): "an AFTER-CLOSE release cannot join an earlier close".
    # The TSTX fixture pins CLOSE_HOUR_UTC = 16 (the exchange close instant); the
    # session's release_time (21:05Z) is the close-RELEASE stamp, AFTER that close.
    # session_close must therefore be the 16:00Z exchange close, NOT release_time,
    # and a 21:05Z publication must be after_close (joins the NEXT session). These
    # assertions are intentionally contract-faithful: they FAIL if the module models
    # session_close as release_time (which would mark an after-close release "ok").
    a = _align(releases_timeline, "2026-12-14T21:05:00Z", "2026-12-14")
    assert a.status == "after_close"
    assert a.available is False
    # hand: the fictional exchange closes at 16:00 UTC; 21:05Z is AFTER close.
    assert _instant(a.session_close) == datetime(2026, 12, 14, 16, 0, tzinfo=UTC)
    assert _instant(a.publication) == datetime(2026, 12, 14, 21, 5, tzinfo=UTC)
    assert str(a.cutoff) == "2026-12-14"
    # joins the NEXT session: named, never the earlier close.
    assert "2026-12-15" in (a.reason + " " + str(a.session_id))


def test_alignment_before_close_joins_session(releases_timeline) -> None:
    a = _align(releases_timeline, "2026-12-15T15:00:00Z", "2026-12-15")
    assert a.status == "ok"
    assert a.available is True
    assert "2026-12-15" in str(a.session_id)
    assert _instant(a.session_close) == datetime(2026, 12, 15, 16, 0, tzinfo=UTC)
    assert a.cutoff_precision == "date"
    assert _instant(a.publication) == datetime(2026, 12, 15, 15, 0, tzinfo=UTC)


@pytest.mark.parametrize("precision", ["unknown", "fortnight", ""])
def test_alignment_unknown_cutoff_precision_rejected(
    releases_timeline, precision
) -> None:
    try:
        a = _align(
            releases_timeline,
            "2026-12-15T15:00:00Z",
            "2026-12-15",
            precision=precision,
        )
    except ValueError:
        return  # rejected at the boundary
    assert a.available is False
    assert a.status in ("unknown_precision", "unavailable")
    if a.status == "unavailable":
        assert "precision" in a.reason.lower()


@pytest.mark.parametrize("day", NON_TRADING_DATES)
def test_alignment_non_trading_named_never_imputed(releases_timeline, day) -> None:
    a = _align(releases_timeline, f"{day}T12:00:00Z", day)
    assert a.status == "non_trading"
    assert a.available is False
    assert day in a.reason  # named, never imputed
    # no session -> no close fabricated (A's absent sentinel is "" or None).
    assert a.session_close in (None, "")
    assert a.session_id in (None, "") or day in str(a.session_id)


def test_alignment_no_publication_unavailable_no_forward_fill(
    releases_timeline,
) -> None:
    a = _align(releases_timeline, None, "2026-12-15")
    assert a.available is False
    assert a.status == "unavailable"
    assert a.publication is None


def test_alignment_later_revision_never_backfills_earlier_close(
    releases_timeline,
) -> None:
    # the 2026-12-14 revision published 2026-12-16T21:10Z (after close).
    a = _align(releases_timeline, "2026-12-16T21:10:00Z", "2026-12-14")
    assert a.available is False
    assert a.status in ("after_close", "unavailable")
    # No session on Dec 16 in the fixture: never imputed as a trading session.
    b = _align(releases_timeline, "2026-12-16T21:10:00Z", "2026-12-16")
    assert b.available is False
    assert b.status in ("non_trading", "unavailable", "after_close")


def test_alignment_publication_before_any_session_no_backfill(
    releases_timeline,
) -> None:
    a = _align(releases_timeline, "2026-12-10T12:00:00Z", "2026-12-10")
    assert a.available is False
    assert a.status in ("unavailable", "non_trading")


def test_alignment_second_session_after_close_no_next_fabricated(
    releases_timeline,
) -> None:
    a = _align(releases_timeline, "2026-12-15T21:03:00Z", "2026-12-15")
    assert a.status == "after_close"
    assert a.available is False
    assert _instant(a.session_close) == datetime(2026, 12, 15, 16, 0, tzinfo=UTC)


# =================================================================================
# LAYER 4 — REGISTRY / SECOND-KIND / PURITY
# =================================================================================


def _market_resolver(selection) -> dict:
    """TEST-ONLY resolver: the fictional TSTX sessions (no real symbol)."""
    return {
        "sessions": tstx_sessions(),
        "label": "TEST Market Session (fictional TSTX)",
        "selection": str(selection),
    }


def _second_kind(module):
    return module.TimelineEventKind(
        id="market_session",
        label="TEST Market Session (fictional TSTX)",
        order=1,
        capabilities=frozenset(
            {"chronological_list", "as_of_alignment", "evidence_link"}
        ),
        resolver=_market_resolver,
        widget_namespace="timeline-market_session",
    )


def test_known_timeline_capabilities_closed_vocabulary(releases_timeline) -> None:
    assert releases_timeline.KNOWN_TIMELINE_CAPABILITIES == KNOWN_CAPS


def test_default_registry_exactly_macro_release(releases_timeline) -> None:
    registry = releases_timeline.build_default_timeline_registry()
    assert registry.ids() == ("macro_release",)
    assert len(registry) == 1
    kind = registry.get("macro_release")
    assert kind.id == "macro_release"
    assert kind.widget_namespace == "timeline-macro_release"
    assert kind.capabilities <= releases_timeline.KNOWN_TIMELINE_CAPABILITIES
    assert callable(kind.resolver)
    assert registry.has("macro_release")
    assert not registry.has("market_session")
    with pytest.raises(KeyError):
        registry.get("market_session")


def test_second_kind_registers_by_register_alone(releases_timeline) -> None:
    registry = releases_timeline.build_default_timeline_registry()
    descriptor = _second_kind(releases_timeline)
    returned = registry.register(descriptor)  # ONE call, no catalog/scope edit
    assert returned is descriptor
    assert len(registry) == 2
    assert registry.ids() == ("macro_release", "market_session")
    assert registry.get("market_session") is descriptor
    resolved = descriptor.resolver("TSTX")
    assert resolved["sessions"] == tstx_sessions()
    assert all(
        s["symbol"] == "TSTX" and s["evidence_label"] == "synthetic"
        for s in resolved["sessions"]
    )


def test_second_kind_macro_release_byte_unchanged(releases_timeline) -> None:
    registry = releases_timeline.build_default_timeline_registry()
    kind_before = registry.get("macro_release")
    before = dataclasses.asdict(kind_before)
    registry.register(_second_kind(releases_timeline))
    after = dataclasses.asdict(registry.get("macro_release"))
    assert registry.get("macro_release") is kind_before  # same frozen object
    assert _dump(before) == _dump(after)  # byte-unchanged
    assert registry.get("macro_release").resolver is kind_before.resolver
    assert len(registry) == 2


def test_ordered_sorts_by_declared_order_not_registration(releases_timeline) -> None:
    macro = releases_timeline.build_default_timeline_registry().get("macro_release")
    market = dataclasses.replace(_second_kind(releases_timeline), order=macro.order + 1)
    fresh = releases_timeline.TimelineEventKindRegistry()
    fresh.register(market)  # higher order, registered FIRST
    fresh.register(macro)  # lower order, registered SECOND
    assert fresh.ids() == ("market_session", "macro_release")
    assert [k.id for k in fresh.ordered()] == ["macro_release", "market_session"]


@pytest.mark.parametrize("bad_id", ["", None, 123])
def test_second_kind_bad_id_rejected(releases_timeline, bad_id) -> None:
    registry = releases_timeline.build_default_timeline_registry()
    descriptor = dataclasses.replace(_second_kind(releases_timeline), id=bad_id)
    with pytest.raises(ValueError, match="(?i)id"):
        registry.register(descriptor)
    assert len(registry) == 1


def test_second_kind_duplicate_rejected(releases_timeline) -> None:
    registry = releases_timeline.build_default_timeline_registry()
    descriptor = _second_kind(releases_timeline)
    registry.register(descriptor)
    with pytest.raises(ValueError, match="(?i)duplicate"):
        registry.register(dataclasses.replace(descriptor, order=9))
    with pytest.raises(ValueError, match="(?i)duplicate"):
        registry.register(registry.get("macro_release"))
    assert len(registry) == 2


@pytest.mark.parametrize("cap", ["forecast", "interpolate"])
def test_second_kind_unsupported_capability_rejected(releases_timeline, cap) -> None:
    registry = releases_timeline.TimelineEventKindRegistry()
    descriptor = dataclasses.replace(
        _second_kind(releases_timeline),
        capabilities=frozenset({"chronological_list", cap}),
    )
    with pytest.raises(ValueError, match=cap):
        registry.register(descriptor)
    assert len(registry) == 0
    assert not registry.has("market_session")


def test_widget_namespace_defaults_to_timeline_id(releases_timeline) -> None:
    kind = releases_timeline.TimelineEventKind(
        id="market_session",
        label="TEST",
        order=1,
        capabilities=frozenset({"chronological_list"}),
        resolver=_market_resolver,
    )
    assert kind.widget_namespace == "timeline-market_session"
    macro = releases_timeline.build_default_timeline_registry().get("macro_release")
    assert macro.widget_namespace == "timeline-macro_release"
    assert kind.widget_namespace != macro.widget_namespace


_PURITY_PROBE = """
import sys
import macropulse.features.releases_timeline
assert "macropulse.features.releases_timeline" in sys.modules
bad = sorted(m for m in sys.modules if m.split(".")[0] in {"streamlit", "plotly"})
assert not bad, f"impure import: {bad}"
print("PURE")
"""


def test_releases_timeline_import_is_pure(releases_timeline) -> None:
    # Source-level pin: the module never imports the component / DB layer.
    src = inspect.getsource(releases_timeline)
    assert "import streamlit" not in src
    assert "import plotly" not in src
    assert "from macropulse.db" not in src
    assert "import sqlalchemy" not in src
    assert "create_engine(" not in src
    # ... and a FRESH subprocess: the import chain stays component-free.
    repo_src = str(Path(__file__).resolve().parents[1] / "src")
    proc = subprocess.run(
        [sys.executable, "-c", _PURITY_PROBE],
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "PYTHONPATH": repo_src},
    )
    assert proc.returncode == 0, proc.stderr
    assert "PURE" in proc.stdout
