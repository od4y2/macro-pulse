"""R07 provider binding-table contract tests (unit R07, audit finding A5:
provider dual dispatch).

Black-box against the FROZEN ``macropulse.connectors.adapters`` contract
ONLY; no implementation source was read to design these tests. The binding
table is the single dispatch authority: ``refresh.default_connector_factory``
and ``refresh._do_fetch`` are thin delegates resolved through the adapters
module at call time (late binding), so the FRED no-API-key check stays in
``refresh_series`` orchestration, not in adapters.

A5 acceptance proof: a FIFTH source is added by ONE table entry
(``register_binding`` / a ``PROVIDER_BINDINGS`` setitem) and flows through
the same ``connector_for`` / ``fetch_via_binding`` / refresh delegation —
no existing provider, adapter, or refresh macro is edited. That is the
point of the seam; ``test_fifth_fake_binding_flows_through_same_table``
demonstrates it with a monkeypatched fake (restored on teardown).

ALL payloads here are OFFLINE SYNTHETIC FIXTURES: recording fakes or
``make_series`` from test_ops, with explicit fixture markers in series_id /
raw_payload / error messages (e.g. "R07 fixture", "fixture"). ZERO network
egress; the two DB tests use the shared guarded disposable ``session``
fixture (skipped without PostgreSQL). Stricter readings of the contract are
documented at the relevant tests: dispatch args are asserted POSITIONAL-ONLY
(the frozen contract spells out exact positional provider calls), and raw
archive rows grow on re-runs while normalized rows are revision-diff
idempotent (0 new rows), per the locked S17 persistence semantics.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from unittest.mock import Mock

import pytest
from test_ops import (
    GDP_USA,
    FailingConnector,
    FakeConnector,
    factory_returning,
    make_series,
)

from macropulse.connectors import adapters
from macropulse.connectors.base import (
    ConnectorError,
    FetchedPoint,
    FetchedSeries,
    RetryableFetchError,
)
from macropulse.connectors.fred import FredConnector
from macropulse.connectors.ilostat import IlostatConnector
from macropulse.connectors.worldbank import WorldBankConnector
from macropulse.db.models import NormalizedObservation, RawObservation
from macropulse.ops import refresh
from macropulse.ops.refresh import SeriesTarget, ensure_reference_data, refresh_series
from macropulse.ops.retry import RetryPolicy, fetch_with_retries

# --- Contract constants ---------------------------------------------------------

FOUR_SYSTEMS = frozenset({"world_bank", "fred", "ilostat", "bis"})

# Realistic catalog codes per system; the BIS code is present on the target
# but must be IGNORED by its adapter (fetch_policy_rate takes country only).
PROVIDER_CODES = {
    "world_bank": "NY.GDP.MKTP.KD.ZG",
    "fred": "FEDFUNDS",
    "ilostat": "DF_SDG_0852_SEX_AGE_RT",
    "bis": "WS_CBPOL",
}

# Exact recorded provider calls: (method name, positional args, kwargs).
EXPECTED_CALLS = {
    "world_bank": ("fetch_indicator", ("NY.GDP.MKTP.KD.ZG", "USA"), {}),
    "fred": ("fetch_series", ("FEDFUNDS", "USA"), {}),
    "ilostat": ("fetch_dataflow", ("DF_SDG_0852_SEX_AGE_RT", "USA"), {}),
    "bis": ("fetch_policy_rate", ("USA",), {}),
}


def _target(system: str) -> SeriesTarget:
    """SeriesTarget structurally satisfies the adapters.FetchTarget protocol
    (system / code / country_iso3) without adapters importing ops."""
    return SeriesTarget(
        indicator_id="r07_fixture",
        country_iso3="USA",
        system=system,
        code=PROVIDER_CODES[system],
    )


# --- Local fakes (test_ops is NOT modified) --------------------------------------


class RecordingConnector:
    """Records (method, args, kwargs) of every provider call; returns the
    fixture series unchanged. All four provider methods exist so a wrong
    dispatch (e.g. bis.fetch_dataflow) is recorded, not an AttributeError."""

    live = True

    def __init__(self, series: FetchedSeries) -> None:
        self._series = series
        self.calls: list[tuple[str, tuple, dict]] = []

    def _record(self, name: str, args: tuple, kwargs: dict) -> FetchedSeries:
        self.calls.append((name, args, kwargs))
        return self._series

    def fetch_indicator(self, *args, **kwargs):
        return self._record("fetch_indicator", args, kwargs)

    def fetch_series(self, *args, **kwargs):
        return self._record("fetch_series", args, kwargs)

    def fetch_dataflow(self, *args, **kwargs):
        return self._record("fetch_dataflow", args, kwargs)

    def fetch_policy_rate(self, *args, **kwargs):
        return self._record("fetch_policy_rate", args, kwargs)


class RetryOnceConnector:
    """First fetch_indicator raises a transient error, later calls return the
    fixture series (retry-then-succeed through the binding + refresh path)."""

    live = True

    def __init__(self, series: FetchedSeries) -> None:
        self._series = series
        self.calls = 0

    def fetch_indicator(self, code, country_iso3, start_year=None, end_year=None):
        self.calls += 1
        if self.calls == 1:
            raise RetryableFetchError("R07 fixture: HTTP 503 from World Bank")
        return self._series


# --- Binding table shape ----------------------------------------------------------


def test_binding_table_covers_exactly_four_systems() -> None:
    assert set(adapters.PROVIDER_BINDINGS) == FOUR_SYSTEMS
    for binding in adapters.PROVIDER_BINDINGS.values():
        assert isinstance(binding, adapters.ProviderBinding)
        assert binding._fields == ("factory", "fetch")
        assert callable(binding.factory)
        assert callable(binding.fetch)


# --- Per-provider argument contract ------------------------------------------------


@pytest.mark.parametrize("system", sorted(FOUR_SYSTEMS))
def test_fetch_via_binding_makes_exact_provider_call(system) -> None:
    series = make_series({2020: 1.0, 2021: 2.0}, date(2026, 9, 10))
    connector = RecordingConnector(series)
    result = adapters.fetch_via_binding(connector, _target(system))
    assert result is series
    # Positional-only per the frozen contract; BIS ignores target.code and
    # must NOT call fetch_dataflow (its metadata accessor takes no args).
    assert connector.calls == [EXPECTED_CALLS[system]]


@pytest.mark.parametrize("system", sorted(FOUR_SYSTEMS))
def test_direct_adapter_matches_binding_dispatch(system) -> None:
    series = make_series({2020: 1.0, 2021: 2.0}, date(2026, 9, 10))
    target = _target(system)
    direct = getattr(adapters, f"fetch_{system}")
    via_table = adapters.PROVIDER_BINDINGS[system].fetch
    c_direct, c_table = RecordingConnector(series), RecordingConnector(series)
    assert direct(c_direct, target) is series
    assert via_table(c_table, target) is series
    assert c_direct.calls == c_table.calls == [EXPECTED_CALLS[system]]


# --- Payload preservation -----------------------------------------------------------


def test_adapter_preserves_payload_unchanged() -> None:
    points = (
        FetchedPoint(date(2020, 1, 1), 2.5, None, date(2026, 9, 10)),
        FetchedPoint(date(2021, 1, 1), None, "r07_fixture_missing", date(2026, 9, 10)),
        FetchedPoint(date(2022, 1, 1), 3.25, None, date(2026, 9, 10)),
    )
    raw = json.dumps(
        {"fixture": "R07-payload-preservation", "values": [2.5, None, 3.25]}
    )
    series = FetchedSeries(
        system="world_bank",
        series_id="R07.FIXTURE.PAYLOAD",
        country_iso3="USA",
        evidence_label="real",
        retrieval_time=datetime(2026, 9, 10, 12, 0, tzinfo=UTC),
        points=points,
        raw_payload=raw,
    )
    connector = RecordingConnector(series)
    result = adapters.fetch_via_binding(connector, _target("world_bank"))
    assert result is series  # pass-through: the very same object
    assert result.points == points
    assert result.points[1].value is None
    assert result.points[1].missing_reason == "r07_fixture_missing"
    assert hashlib.sha256(result.raw_payload.encode()).hexdigest() == (
        hashlib.sha256(raw.encode()).hexdigest()
    )
    assert result.system == "world_bank"
    assert result.series_id == "R07.FIXTURE.PAYLOAD"
    assert result.country_iso3 == "USA"
    assert result.evidence_label == "real"
    assert result.retrieval_time == datetime(2026, 9, 10, 12, 0, tzinfo=UTC)
    assert result.retrieval_time.utcoffset() == timedelta(0)


# --- Unknown-system refusal -----------------------------------------------------------


def test_unknown_system_is_refused_everywhere() -> None:
    connector = RecordingConnector(make_series({2020: 1.0}, date(2026, 9, 10)))
    target = _target("world_bank")._replace(system="nope")
    for call in (
        lambda: adapters.binding_for("nope"),
        lambda: adapters.connector_for("nope"),
        lambda: adapters.fetch_via_binding(connector, target),
        lambda: refresh.default_connector_factory("nope"),
        lambda: refresh._do_fetch(connector, target),
    ):
        with pytest.raises(ValueError, match="unknown source system 'nope'"):
            call()
    # Refusal happens BEFORE any provider dispatch: no call, no network.
    assert connector.calls == []


# --- Fifth source: the A5 acceptance proof ------------------------------------


def test_fifth_fake_binding_flows_through_same_table(monkeypatch) -> None:
    """Adding a fifth source is ONE table entry: no edit to any existing
    provider, adapter function, or refresh macro is needed — that is the
    point of the A5 binding-table seam. monkeypatch.setitem is undone on
    teardown, so the shipped table is never permanently mutated."""
    series = make_series({2020: 1.0, 2021: 2.0}, date(2026, 9, 10))
    fake_connector = RecordingConnector(series)
    fetch_calls: list[tuple] = []

    def fake_fetch(connector, target):
        fetch_calls.append((connector, target))
        return series

    binding = adapters.ProviderBinding(factory=lambda: fake_connector, fetch=fake_fetch)
    before = dict(adapters.PROVIDER_BINDINGS)
    monkeypatch.setitem(adapters.PROVIDER_BINDINGS, "fake_provider", binding)

    target = _target("world_bank")._replace(system="fake_provider", code="FAKE.CODE")
    assert adapters.binding_for("fake_provider") is binding
    assert adapters.connector_for("fake_provider") is fake_connector
    assert adapters.fetch_via_binding(fake_connector, target) is series
    # refresh delegates through the SAME patched table (late binding).
    assert refresh.default_connector_factory("fake_provider") is fake_connector
    assert refresh._do_fetch(fake_connector, target) is series
    assert fetch_calls == [(fake_connector, target), (fake_connector, target)]

    assert set(adapters.PROVIDER_BINDINGS) == FOUR_SYSTEMS | {"fake_provider"}
    unchanged = {
        s: b for s, b in adapters.PROVIDER_BINDINGS.items() if s in FOUR_SYSTEMS
    }
    assert unchanged == before  # factory/fetch objects of the four are untouched


def test_register_binding_adds_and_overrides_one_entry(monkeypatch) -> None:
    # Work on a monkeypatched COPY: register_binding mutates the module-level
    # dict in place; setattr restore puts the original object back untouched.
    monkeypatch.setattr(adapters, "PROVIDER_BINDINGS", dict(adapters.PROVIDER_BINDINGS))
    original = dict(adapters.PROVIDER_BINDINGS)

    added = adapters.ProviderBinding(factory=lambda: object(), fetch=lambda c, t: None)
    adapters.register_binding("fake_provider", added)
    assert adapters.binding_for("fake_provider") is added
    assert set(adapters.PROVIDER_BINDINGS) == set(original) | {"fake_provider"}

    replacement = adapters.ProviderBinding(
        factory=lambda: object(), fetch=lambda c, t: None
    )
    adapters.register_binding("world_bank", replacement)
    assert adapters.binding_for("world_bank") is replacement
    for system, binding in original.items():
        if system != "world_bank":
            assert adapters.PROVIDER_BINDINGS[system] == binding


# --- Factory identity ----------------------------------------------------------


@pytest.mark.parametrize("system", sorted(FOUR_SYSTEMS))
def test_connector_for_builds_the_real_connector(system) -> None:
    from macropulse.connectors.bis import BisConnector  # lazy, mirrors the factory

    expected = {
        "world_bank": WorldBankConnector,
        "fred": FredConnector,
        "ilostat": IlostatConnector,
        "bis": BisConnector,
    }
    # Constructors are offline-safe (no network; FRED without a key is live=False).
    assert isinstance(adapters.connector_for(system), expected[system])
    assert isinstance(adapters.binding_for(system).factory(), expected[system])


# --- Thin refresh delegation ----------------------------------------------------


def test_refresh_delegates_thinly_to_adapters(monkeypatch) -> None:
    series = make_series({2020: 1.0, 2021: 2.0}, date(2026, 9, 10))
    sentinel = object()
    factory_calls: list[str] = []
    fetch_calls: list[tuple] = []

    def spy_connector_for(system: str):
        factory_calls.append(system)
        return sentinel

    def spy_fetch_via_binding(connector, target):
        fetch_calls.append((connector, target))
        return series

    monkeypatch.setattr(adapters, "connector_for", spy_connector_for)
    monkeypatch.setattr(adapters, "fetch_via_binding", spy_fetch_via_binding)

    assert refresh.default_connector_factory("world_bank") is sentinel
    assert factory_calls == ["world_bank"]
    assert refresh._do_fetch(sentinel, GDP_USA) is series
    assert fetch_calls == [(sentinel, GDP_USA)]


# --- Retry classification through the binding ------------------------------------


def test_retryable_through_binding_retries_then_succeeds() -> None:
    series = make_series({2020: 1.0, 2021: 2.0}, date(2026, 9, 10))
    connector = RetryOnceConnector(series)
    sleeps: list[float] = []
    outcome = fetch_with_retries(
        lambda: adapters.fetch_via_binding(connector, GDP_USA),
        RetryPolicy(max_attempts=3),
        sleep=sleeps.append,
    )
    assert outcome.attempts == 2
    assert outcome.series is series
    assert len(outcome.retried_errors) == 1
    assert sleeps == [1.0]  # base_delay once; no real waiting
    assert connector.calls == 2


def test_permanent_through_binding_fails_on_first_attempt() -> None:
    connector = FailingConnector(
        ConnectorError("R07 fixture: HTTP 404 from World Bank")
    )
    calls = {"n": 0}
    sleeps: list[float] = []

    def fetch() -> FetchedSeries:
        calls["n"] += 1
        return adapters.fetch_via_binding(connector, GDP_USA)

    with pytest.raises(ConnectorError, match="404") as excinfo:
        fetch_with_retries(fetch, RetryPolicy(max_attempts=3), sleep=sleeps.append)
    assert not isinstance(excinfo.value, RetryableFetchError)
    assert calls["n"] == 1
    assert sleeps == []


# --- DB: retry leaves no duplicates; re-run idempotent (guarded session) ---------


def test_refresh_retry_writes_no_duplicates_and_rerun_is_idempotent(session) -> None:
    ensure_reference_data(session)
    series = make_series({2015: 2.5, 2016: 3.0, 2017: None}, date(2026, 9, 10))
    connector = RetryOnceConnector(series)
    sleeps: list[float] = []
    outcome = refresh_series(
        session, GDP_USA, factory_returning(connector), sleep=sleeps.append
    )
    assert outcome["status"] == "ok"
    assert outcome["attempts"] == 2
    assert outcome["new_periods"] == 3
    assert sleeps == [1.0]
    # The failed first attempt archived nothing: one raw row per point, once.
    assert session.query(RawObservation).count() == 3
    assert session.query(NormalizedObservation).count() == 3

    second = refresh_series(
        session, GDP_USA, factory_returning(connector), sleep=sleeps.append
    )
    assert second["status"] == "ok"
    assert second["attempts"] == 1
    assert second["new_periods"] == 0
    assert second["revised_periods"] == 0
    assert second["unchanged_periods"] == 3
    # Revision-diff idempotency: ZERO new governed rows on the identical re-run.
    assert session.query(NormalizedObservation).count() == 3
    # The raw store is the complete retrieval archive (append-only): the second
    # retrieval DID happen, so it is archived too — raw grows, normalized does not.
    assert session.query(RawObservation).count() == 6
    assert sleeps == [1.0]


# --- DB: pinned-observation provenance trace (guarded session) --------------------


def test_pinned_observation_provenance_traces_end_to_end(session) -> None:
    ensure_reference_data(session)
    series = make_series({2020: 1.5, 2021: None, 2022: 3.0}, date(2026, 9, 10))
    outcome = refresh_series(session, GDP_USA, factory_returning(FakeConnector(series)))
    assert outcome["status"] == "ok"

    pinned = date(2021, 1, 1)
    point = next(p for p in series.points if p.period == pinned)
    assert point.value is None
    assert point.missing_reason == "wb_missing_value"
    assert point.vintage == date(2026, 9, 10)

    # FetchedPoint -> RawObservation: exact payload string preserved (sha256
    # match), source label/code/country and the full retrieval timestamp.
    raw = session.query(RawObservation).filter_by(period=pinned).one()
    assert raw.indicator_id == GDP_USA.indicator_id
    assert raw.country_iso3 == "USA"
    assert raw.value is None
    assert raw.source.system == "world_bank"
    assert raw.source.code == GDP_USA.code
    assert raw.payload["series_id"] == GDP_USA.code
    assert raw.payload["raw_payload"] == series.raw_payload
    assert hashlib.sha256(raw.payload["raw_payload"].encode()).hexdigest() == (
        hashlib.sha256(series.raw_payload.encode()).hexdigest()
    )
    assert raw.payload["vintage"] == point.vintage.isoformat()
    assert raw.payload["missing_reason"] == point.missing_reason
    assert raw.payload["evidence_label"] == series.evidence_label
    assert raw.retrieved_at == series.retrieval_time
    assert raw.retrieved_at.utcoffset() == timedelta(0)

    # RawObservation -> NormalizedObservation: same identity/provenance; the
    # locked S06 semantics record retrieval at DAY granularity (midnight UTC),
    # vintage stays the point's snapshot date (== retrieval day for WB).
    norm = session.query(NormalizedObservation).filter_by(period=pinned).one()
    assert norm.indicator_id == GDP_USA.indicator_id
    assert norm.country_iso3 == "USA"
    assert norm.source_id == raw.source_id
    assert norm.value is None
    assert norm.missing_reason == point.missing_reason
    assert norm.vintage == point.vintage
    assert norm.evidence_label == series.evidence_label
    assert norm.retrieval_time == datetime(2026, 9, 10, 0, 0, tzinfo=UTC)
    assert norm.release_time == datetime(2026, 9, 10, 0, 0, tzinfo=UTC)
    assert norm.retrieval_time.utcoffset() == timedelta(0)
    assert norm.release_time.utcoffset() == timedelta(0)


@pytest.mark.parametrize(
    "change",
    [
        {"points": (FetchedPoint(None, 1.0, None, date(2020, 1, 1)),)},
        {"system": "fred"},
        {"country_iso3": "BRA"},
        {"series_id": "OTHER"},
        {"evidence_label": "mocked"},
        {"retrieval_time": datetime(2026, 9, 10)},
    ],
)
def test_refresh_rejects_untrusted_result_before_archive(monkeypatch, change):
    series = replace(make_series({2020: 1.0}, date(2026, 9, 10)), **change)
    session = Mock()
    archive = Mock(side_effect=AssertionError("invalid series reached raw archive"))
    monkeypatch.setattr("macropulse.ops.refresh.persist_raw_series", archive)
    outcome = refresh_series(session, GDP_USA, factory_returning(FakeConnector(series)))
    assert outcome["status"] == "failed"
    assert outcome["reason"] == "fetch_failed"
    archive.assert_not_called()
    session.commit.assert_not_called()
