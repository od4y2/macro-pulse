"""R04 · Snapshot and Cache Consistency — independent adversarial regression (Agent B).

Black-box from the FROZEN R04 interface contract (evidence/R04/contract.md) ONLY;
no R04 implementation was read to design these tests. Every served row here is
SYNTHETIC and ISOLATED (``evidence_label="synthetic"`` / rationale "synthetic"):
client tests run exclusively through ``httpx.MockTransport`` or an in-process
ASGI bridge bound to the guarded disposable PostgreSQL fixture — ZERO real
network egress, zero paid requests, zero writes to any pre-existing store.

Real-PG coverage uses the R01 guarded disposable fixture (tests/conftest.py)
and installs the SHIPPED revision mechanism by executing the DDL constants
imported from main's migration module (never a re-implementation). The second
database for the restored-namespace scenario is a second invocation of the
SAME guarded conftest fixture function (same guard, same create/drop path).

Subsets that depend on R04 modules not yet landed (api/snapshot.py,
analysis/vintage.py, the c3d4e5f6a7b8 migration, client/fetch revision
keywords) skip with an explicit "awaiting integration" reason; assertions are
never weakened to force green. Contract ambiguities resolved by the stricter
reading are documented at the relevant tests.
"""

from __future__ import annotations

import functools
import importlib.util
import inspect
import itertools
import json
import threading
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import conftest as shared_conftest
import httpx
import pytest
import streamlit as st
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

from macropulse.api.main import create_app
from macropulse.api.schemas import (
    CountryOut,
    IndicatorOut,
    MetricOut,
    ObservationOut,
)
from macropulse.db.models import (
    Base,
    BriefingClaim,
    BriefingPaidLedger,
    BriefingRun,
    Country,
    DataQualityFlag,
    DerivedMetric,
    Indicator,
    MetricVersion,
    NormalizedObservation,
    RawObservation,
    RefreshRun,
    ReleaseCalendarEntry,
    SourceCatalogEntry,
    VintageImportBatch,
)
from macropulse.ops.db_sentinel import build_sentinel
from macropulse.views import fetch as fetch_mod
from macropulse.views import indexing, pairing
from macropulse.views.client import QueryServiceClient, QueryServiceError

# --- guarded imports of R04 modules (may not exist yet: awaiting integration) --

try:
    from macropulse.views.client import DatasetRevisionConflict
except ImportError:
    DatasetRevisionConflict = None

try:
    from macropulse.api import snapshot as snapshot_mod
except ImportError:
    snapshot_mod = None

try:
    from macropulse.analysis.vintage import VintageConflictError, resolve_latest
except ImportError:
    VintageConflictError = None
    resolve_latest = None

_MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "c3d4e5f6a7b8_r04_dataset_generation.py"
)


def _load_migration():
    if not _MIGRATION_PATH.exists():
        return None
    try:
        spec = importlib.util.spec_from_file_location(
            "r04_migration_under_test", _MIGRATION_PATH
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception:  # noqa: BLE001 - any exec failure means "not landed yet"
        return None


_MIGRATION = _load_migration()


def _kw(func, name: str) -> bool:
    try:
        return name in inspect.signature(func).parameters
    except (TypeError, ValueError):
        return False


_CLIENT_REV = all(
    _kw(getattr(QueryServiceClient, m), "revision")
    for m in ("countries", "indicators", "observations", "metrics")
)
_CLIENT_NEW_METHODS = callable(
    getattr(QueryServiceClient, "dataset_revision", None)
) and callable(getattr(QueryServiceClient, "diagnostics", None))
_FETCH_REV = all(
    _kw(getattr(fetch_mod, f), "revision")
    for f in ("fetch_countries", "fetch_indicators", "fetch_observations")
)
_OBS_SCOPE = _kw(fetch_mod.fetch_observations, "source") and _kw(
    fetch_mod.fetch_observations, "as_of"
)


def _need(condition: bool, what: str) -> None:
    if not condition:
        pytest.skip(f"awaiting integration: {what}")


# --- synthetic row factories (client wire shapes, contract §2 / S03) ----------


def _iso3(i: int) -> str:
    return chr(65 + i // 676 % 26) + chr(65 + i // 26 % 26) + chr(65 + i % 26)


def _country(i: int, **over) -> dict:
    row = {"iso3": _iso3(i), "name": f"Synthetic Country {i}", "rationale": "synthetic"}
    row.update(over)
    return row


def _indicator(i: int, **over) -> dict:
    row = {
        "indicator_id": f"ind_{i:04d}",
        "name": f"Synthetic Indicator {i}",
        "module": "macro",
        "unit": "percent_per_year",
        "frequency": "annual",
        "seasonal_adjustment": "varies",
        "fallback_status": "none",
    }
    row.update(over)
    return row


def _obs(i: int, **over) -> dict:
    row = {
        "indicator_id": f"ind_{i:03d}",
        "country_iso3": "USA",
        "period": "2023-01-01",
        "value": float(i),
        "unit": "percent_per_year",
        "frequency": "annual",
        "seasonal_adjustment": "varies",
        "source": {
            "system": "world_bank",
            "code": f"CODE{i:03d}",
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic",
        },
        "release_time": "2024-01-25T13:30:00Z",
        "retrieval_time": "2024-01-25T14:00:00Z",
        "vintage": "2024-01-25",
        "evidence_label": "synthetic",
        "quality_grade": "official",
        "missing_reason": None,
    }
    row.update(over)
    return row


def _metric(i: int, **over) -> dict:
    row = {
        "metric_key": f"metric_{i:04d}",
        "country_iso3": "USA",
        "period": "2023-01-01",
        "value": float(i),
        "formula_ref": "synthetic",
        "version": "v1",
    }
    row.update(over)
    return row


_ROW = {
    "countries": _country,
    "indicators": _indicator,
    "observations": _obs,
    "metrics": _metric,
}
_ROUTES = ["countries", "indicators", "observations", "metrics"]
_LIST_PATHS = ["/countries", "/indicators", "/observations", "/metrics"]
_SHAPE_MODELS = {
    "/countries": CountryOut,
    "/indicators": IndicatorOut,
    "/observations": ObservationOut,
    "/metrics": MetricOut,
}


def _read(route: str, client: QueryServiceClient, **kw) -> list:
    return getattr(client, route)(**kw)


def _client(handler, page_size: int = 2) -> QueryServiceClient:
    return QueryServiceClient(
        "http://test", transport=httpx.MockTransport(handler), page_size=page_size
    )


def _conflict_response(pin: str, current: str, detail_extra: dict | None = None):
    detail = {
        "error_code": "dataset_revision_conflict",
        "pinned_revision": pin,
        "current_revision": current,
    }
    if detail_extra:
        detail.update(detail_extra)
    return httpx.Response(
        409,
        json={"detail": detail},
        headers={"X-Dataset-Revision": current},
    )


class _StubService:
    """Synthetic paginated service with a committable generation swap.

    Generation 1 and 2 hold SAME-COUNT, DIFFERENT-CONTENT row sets: the A4
    swap that X-Total-Count alone cannot detect. ``swap_after_offset`` commits
    the swap when a page at/after that offset is requested (interleaving the
    write BETWEEN pages). ``enforce_pin=False`` models an adversarial service
    that ignores the pin header (the R02 drift check must still reject).
    """

    def __init__(
        self,
        rows_by_gen: dict,
        *,
        page_size: int = 2,
        enforce_pin: bool = True,
        namespace: str = "ns-synthetic",
        swap_after_offset: int | None = None,
    ) -> None:
        self.rows_by_gen = rows_by_gen
        self.generation = 1
        self.page_size = page_size
        self.enforce_pin = enforce_pin
        self.namespace = namespace
        self.swap_after_offset = swap_after_offset
        self.calls: list[httpx.Request] = []

    @property
    def revision(self) -> str:
        return f"{self.namespace}:{self.generation}"

    def commit_swap(self) -> None:
        self.generation = 2

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        path = request.url.path
        if path == "/dataset-revision":
            return httpx.Response(
                200,
                json={
                    "revision": self.revision,
                    "namespace": self.namespace,
                    "generation": self.generation,
                },
            )
        if path == "/diagnostics":
            return httpx.Response(
                200,
                json={
                    "source": "query-service",
                    "revision": self.revision,
                    "sentinel": {
                        "alias": "synthetic",
                        "branch": "",
                        "host_tail": "synthetic",
                        "dbname": "synthetic",
                    },
                },
            )
        offset = int(request.url.params.get("offset", "0"))
        limit = int(request.url.params.get("limit", str(self.page_size)))
        if (
            self.swap_after_offset is not None
            and offset >= self.swap_after_offset
            and self.generation == 1
        ):
            self.commit_swap()
        pin = request.headers.get("X-Dataset-Revision-Pin")
        if pin is not None and pin != self.revision and self.enforce_pin:
            return _conflict_response(pin, self.revision)
        rows = self.rows_by_gen[self.generation]
        response = httpx.Response(200, json=rows[offset : offset + limit])
        response.headers["X-Total-Count"] = str(len(rows))
        response.headers["X-Dataset-Revision"] = self.revision
        return response


def _swap_rows(route: str) -> dict:
    """Same-count (4), different-content generations for one route."""
    gen1 = [_ROW[route](i) for i in range(4)]
    gen2 = [_ROW[route](i, value=99.0 + i) for i in range(4)]
    if route == "countries":
        gen2 = [_country(i, name=f"REPLACED {i}") for i in range(4)]
    elif route == "indicators":
        gen2 = [_indicator(i, name=f"REPLACED {i}") for i in range(4)]
    elif route == "metrics":
        gen2 = [_metric(i, value=99.0 + i) for i in range(4)]
    else:
        gen2 = [_obs(i, value=99.0 + i, vintage="2024-06-15") for i in range(4)]
    return {1: gen1, 2: gen2}


# =============================================================================
# §2 client — revision pin, 409 semantics, drift, convergence (MockTransport)
# =============================================================================


@pytest.mark.parametrize("route", _ROUTES)
def test_r04_pin_header_on_every_page_including_first(route: str) -> None:
    _need(_CLIENT_REV, "client list-method revision keyword (Agent A)")
    rows = [_ROW[route](i) for i in range(5)]
    stub = _StubService({1: rows}, page_size=2)
    result = _read(route, _client(stub.handler), revision=stub.revision)
    assert result == rows
    assert len(stub.calls) == 3  # 2 + 2 + 1
    # EVERY page request — including page one — carries the frozen pin header.
    assert all(
        c.headers.get("X-Dataset-Revision-Pin") == stub.revision for c in stub.calls
    )


@pytest.mark.parametrize("route", _ROUTES)
def test_r04_no_revision_sends_no_pin_header(route: str) -> None:
    # Old-client compatibility at the client layer: no revision argument means
    # no pin header on any request (runs against the pre-R04 client too).
    rows = [_ROW[route](i) for i in range(4)]
    stub = _StubService({1: rows}, page_size=2)
    result = _read(route, _client(stub.handler))
    assert result == rows
    assert all("X-Dataset-Revision-Pin" not in c.headers for c in stub.calls)


def test_r04_same_count_swap_between_pages_pinned_409() -> None:
    _need(_CLIENT_REV, "client list-method revision keyword (Agent A)")
    _need(
        DatasetRevisionConflict is not None, "client.DatasetRevisionConflict (Agent A)"
    )
    rows = _swap_rows("countries")
    stub = _StubService(rows, page_size=2, swap_after_offset=2)
    client = _client(stub.handler)
    # pytest.raises IS the whole-batch-discarded assertion: the two rows already
    # accumulated from page one must never be returned as a partial list.
    with pytest.raises(DatasetRevisionConflict):
        client.countries(revision="ns-synthetic:1")
    assert len(stub.calls) == 2  # page one + the 409 page; no retry, no page 3
    assert stub.rows_by_gen[1] != stub.rows_by_gen[2]
    assert len(stub.rows_by_gen[1]) == len(stub.rows_by_gen[2])  # same count


def test_r04_same_count_swap_between_series_pinned_409() -> None:
    _need(_CLIENT_REV, "client list-method revision keyword (Agent A)")
    _need(
        DatasetRevisionConflict is not None, "client.DatasetRevisionConflict (Agent A)"
    )
    rows = _swap_rows("observations")
    stub = _StubService(rows, page_size=2)
    client = _client(stub.handler)
    series_a = client.observations(
        indicator_id="ind_a", country_iso3="USA", revision="ns-synthetic:1"
    )
    assert series_a == rows[1]  # first series is a pure generation-1 read
    stub.commit_swap()  # a refresh commits BETWEEN series of one export
    before = len(stub.calls)
    with pytest.raises(DatasetRevisionConflict):
        client.observations(
            indicator_id="ind_b", country_iso3="USA", revision="ns-synthetic:1"
        )
    assert len(stub.calls) == before + 1  # 409 on page one, never retried


def test_r04_swap_pin_ignored_r02_drift_still_rejects() -> None:
    # Adversarial service: ignores the pin header and serves generation 2 with
    # a changed X-Dataset-Revision. The UNCHANGED R02 response-revision drift
    # check must still reject the same-count swap.
    _need(_CLIENT_REV, "client list-method revision keyword (Agent A)")
    rows = _swap_rows("countries")
    stub = _StubService(rows, page_size=2, enforce_pin=False, swap_after_offset=2)
    with pytest.raises(QueryServiceError):
        _client(stub.handler).countries(revision="ns-synthetic:1")
    assert len(stub.calls) == 2


def test_r04_swap_without_pin_r02_drift_rejects() -> None:
    # No pin argument at all: the R02 response-revision drift check alone must
    # reject the interleaved same-count swap (green against the R02 client).
    rows = _swap_rows("countries")
    stub = _StubService(rows, page_size=2, swap_after_offset=2)
    with pytest.raises(QueryServiceError):
        _client(stub.handler).countries()
    assert len(stub.calls) == 2


def test_r04_409_on_page_one_never_retried() -> None:
    _need(_CLIENT_REV, "client list-method revision keyword (Agent A)")
    _need(
        DatasetRevisionConflict is not None, "client.DatasetRevisionConflict (Agent A)"
    )
    stub = _StubService(_swap_rows("countries"), page_size=2)
    with pytest.raises(DatasetRevisionConflict):
        _client(stub.handler).countries(revision="ns-synthetic:999")
    assert len(stub.calls) == 1  # a 409 is a logical error: exactly one request


def test_r04_409_mid_read_never_retried() -> None:
    _need(_CLIENT_REV, "client list-method revision keyword (Agent A)")
    _need(
        DatasetRevisionConflict is not None, "client.DatasetRevisionConflict (Agent A)"
    )
    stub = _StubService(_swap_rows("countries"), page_size=2, swap_after_offset=2)
    with pytest.raises(DatasetRevisionConflict):
        _client(stub.handler).countries(revision="ns-synthetic:1")
    assert len(stub.calls) == 2
    # Even a subsequent healthy-looking service state must not be silently
    # re-read inside the failed call: the call count stays frozen.
    stub.commit_swap()
    assert len(stub.calls) == 2


def test_r04_conflict_is_query_service_error_subclass_and_catchable() -> None:
    _need(
        DatasetRevisionConflict is not None, "client.DatasetRevisionConflict (Agent A)"
    )
    _need(_CLIENT_REV, "client list-method revision keyword (Agent A)")
    assert issubclass(DatasetRevisionConflict, QueryServiceError)
    stub = _StubService(_swap_rows("countries"), page_size=2)
    caught = None
    try:
        _client(stub.handler).countries(revision="ns-synthetic:999")
    except QueryServiceError as exc:  # existing callers keep working
        caught = exc
    assert isinstance(caught, DatasetRevisionConflict)


def test_r04_conflict_message_stable_and_bounded() -> None:
    _need(
        DatasetRevisionConflict is not None, "client.DatasetRevisionConflict (Agent A)"
    )
    _need(_CLIENT_REV, "client list-method revision keyword (Agent A)")
    messages = []
    for _ in range(2):
        stub = _StubService(_swap_rows("countries"), page_size=2)
        with pytest.raises(DatasetRevisionConflict) as excinfo:
            _client(stub.handler).countries(revision="ns-synthetic:999")
        messages.append(str(excinfo.value))
    assert messages[0] == messages[1]  # stable message
    assert messages[0]  # non-empty, names the failure
    # A huge conflict body must not be dumped unbounded into the message
    # (excerpt <= 200 chars as today; allow generous prefix margin).
    big = "x" * 5000

    def handler(request: httpx.Request) -> httpx.Response:
        return _conflict_response("ns-synthetic:999", "ns-synthetic:1", {"huge": big})

    with pytest.raises(DatasetRevisionConflict) as excinfo:
        _client(handler).countries(revision="ns-synthetic:999")
    assert len(str(excinfo.value)) < 1000


@pytest.mark.parametrize(
    "kind", ["count_drift", "identity_collision", "early_empty", "oversized"]
)
def test_r04_r02_rules_still_enforced_with_revision_set(kind: str) -> None:
    _need(_CLIENT_REV, "client list-method revision keyword (Agent A)")
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        offset = int(request.url.params.get("offset", "0"))
        limit = int(request.url.params.get("limit", "2"))
        if kind == "count_drift":
            rows = [_country(i) for i in range(4)]
            total = 4 if offset == 0 else 3
        elif kind == "identity_collision":
            rows = [_country(0), _country(0, name="CHANGED"), _country(1)]
            total = 3
        elif kind == "early_empty":
            rows = [_country(i) for i in range(2)]
            total = 5
        else:  # oversized: ignores limit
            rows = [_country(i) for i in range(3)]
            total = 3
            offset, limit = 0, 3
        response = httpx.Response(200, json=rows[offset : offset + limit])
        response.headers["X-Total-Count"] = str(total)
        response.headers["X-Dataset-Revision"] = "ns-synthetic:1"
        return response

    with pytest.raises(QueryServiceError):
        _client(handler).countries(revision="ns-synthetic:1")
    assert calls  # the read really happened
    assert all(
        c.headers.get("X-Dataset-Revision-Pin") == "ns-synthetic:1" for c in calls
    )


def test_r04_dataset_revision_method() -> None:
    _need(_CLIENT_NEW_METHODS, "client.dataset_revision()/diagnostics() (Agent A)")
    stub = _StubService({1: [_country(0)]})
    body = _client(stub.handler).dataset_revision()
    assert body == {
        "revision": "ns-synthetic:1",
        "namespace": "ns-synthetic",
        "generation": 1,
    }
    assert stub.calls[-1].method == "GET"
    assert stub.calls[-1].url.path == "/dataset-revision"


def test_r04_diagnostics_method() -> None:
    _need(_CLIENT_NEW_METHODS, "client.dataset_revision()/diagnostics() (Agent A)")
    stub = _StubService({1: [_country(0)]})
    body = _client(stub.handler).diagnostics()
    assert body["source"] == "query-service"
    assert body["revision"] == "ns-synthetic:1"
    assert isinstance(body["sentinel"], dict)
    assert stub.calls[-1].method == "GET"
    assert stub.calls[-1].url.path == "/diagnostics"


def test_r04_two_clients_fail_loudly_then_converge() -> None:
    _need(_CLIENT_REV, "client list-method revision keyword (Agent A)")
    _need(
        DatasetRevisionConflict is not None, "client.DatasetRevisionConflict (Agent A)"
    )
    _need(_CLIENT_NEW_METHODS, "client.dataset_revision()/diagnostics() (Agent A)")
    rows = _swap_rows("countries")
    stub = _StubService(rows, page_size=2)
    c1, c2 = _client(stub.handler), _client(stub.handler)
    old_rev = stub.revision
    r1 = c1.countries(revision=old_rev)
    r2 = c2.countries(revision=old_rev)
    assert r1 == r2 == rows[1]  # both converge on generation 1
    stub.commit_swap()  # refresh between exports
    for c in (c1, c2):
        with pytest.raises(DatasetRevisionConflict):
            c.countries(revision=old_rev)  # both fail loudly, no partial
    new_rev = c1.dataset_revision()["revision"]
    assert new_rev != old_rev
    r1b = c1.countries(revision=new_rev)
    r2b = c2.countries(revision=new_rev)
    assert r1b == r2b == rows[2]  # both converge on generation 2, no mixing


def test_r04_refresh_mid_export_no_mixed_old_new_rows() -> None:
    _need(_CLIENT_REV, "client list-method revision keyword (Agent A)")
    _need(
        DatasetRevisionConflict is not None, "client.DatasetRevisionConflict (Agent A)"
    )
    rows = _swap_rows("observations")
    stub = _StubService(rows, page_size=2, swap_after_offset=2)
    client = _client(stub.handler)
    collected = []
    aborted = False
    try:
        # One export batch: two series read sequentially under ONE pinned
        # revision; the swap commits inside series one (between pages).
        collected.append(
            client.observations(indicator_id="ind_a", revision="ns-synthetic:1")
        )
        collected.append(
            client.observations(indicator_id="ind_b", revision="ns-synthetic:1")
        )
    except DatasetRevisionConflict:
        aborted = True
    assert aborted  # the batch failed loudly
    # Every successfully returned list is a PURE single-generation read; the
    # failed read returned nothing, so no old/new mixture can reach an export.
    for batch in collected:
        assert batch in (rows[1], rows[2])


# =============================================================================
# §2 selector — analysis.vintage.resolve_latest (synthetic, isolated)
# =============================================================================


def _vrow(**over) -> dict:
    """One synthetic served observation for selector scenarios."""
    row = {
        "indicator_id": "gdp_real_growth",
        "country_iso3": "USA",
        "period": "2023-01-01",
        "value": 2.5,
        "unit": "percent_per_year",
        "frequency": "annual",
        "seasonal_adjustment": "varies",
        "source": {
            "system": "world_bank",
            "code": "NY.GDP.MKTP.KD.ZG",
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic",
        },
        "release_time": "2024-01-25T13:30:00Z",
        "retrieval_time": "2024-01-25T14:00:00Z",
        "vintage": "2024-01-25",
        "evidence_label": "synthetic",
        "quality_grade": "official",
        "missing_reason": None,
    }
    row.update(over)
    return row


_IMF_SOURCE = {
    "system": "imf",
    "code": "IFS.GDP",
    "role": "primary",
    "verified": "confirmed",
    "coverage": "synthetic",
}


@pytest.fixture()
def sel():
    _need(
        resolve_latest is not None and VintageConflictError is not None,
        "macropulse.analysis.vintage (Agent A)",
    )
    return resolve_latest


def _canonical(fn, rows: list) -> tuple:
    try:
        result = fn(rows)
    except Exception as exc:  # noqa: BLE001 - canonicalize ANY error identically
        return ("error", type(exc).__name__, str(exc))
    return (
        "ok",
        tuple(
            sorted(
                (k, json.dumps(v, sort_keys=True, default=str))
                for k, v in result.items()
            )
        ),
    )


def _assert_shuffle_invariant(fn, rows: list) -> None:
    outcomes = {_canonical(fn, list(p)) for p in itertools.permutations(rows)}
    assert len(outcomes) == 1, "input permutation changed the result/error"


def test_r04_exact_duplicates_collapse(sel) -> None:
    row = _vrow()
    older = _vrow(vintage="2023-01-25", value=2.0)
    result = sel([row, dict(row), older])
    assert result == {("USA", "2023-01-01"): row}
    _assert_shuffle_invariant(sel, [row, dict(row), older])


def test_r04_conflicting_equal_vintage_values_raise(sel) -> None:
    # Same source identity, same max vintage, differing value.
    rows = [_vrow(value=2.5), _vrow(value=2.9)]
    with pytest.raises(VintageConflictError, match="conflicting_values"):
        sel(rows)
    _assert_shuffle_invariant(sel, rows)


def test_r04_ambiguous_source_raises(sel) -> None:
    # Two distinct source identities at the max vintage, no explicit filter:
    # NEVER first-wins, NEVER a silent source choice. (Contract ambiguity
    # resolved by the stricter reading: multi-source ambiguity has its own
    # reachable reason; rows identical except source identity are the canonical
    # ambiguous_source case.)
    rows = [_vrow(), _vrow(source=dict(_IMF_SOURCE))]
    with pytest.raises(VintageConflictError, match="ambiguous_source"):
        sel(rows)
    _assert_shuffle_invariant(sel, rows)


def test_r04_multi_source_value_conflict_closed_vocabulary(sel) -> None:
    # Cross case (distinct sources AND differing values): the contract does not
    # freeze which of the two tie reasons wins; it MUST be a VintageConflictError
    # with a closed-vocabulary reason, identical under every permutation.
    rows = [_vrow(value=2.5), _vrow(value=2.9, source=dict(_IMF_SOURCE))]
    with pytest.raises(VintageConflictError) as excinfo:
        sel(rows)
    message = str(excinfo.value)
    assert "conflicting_values" in message or "ambiguous_source" in message
    _assert_shuffle_invariant(sel, rows)


def test_r04_mixed_units_raise_before_max_vintage(sel) -> None:
    # Eligibility BEFORE max vintage: mixed unit strings in one (country,
    # period) group raise even when the vintages differ.
    rows = [_vrow(), _vrow(vintage="2024-06-15", unit="index_2015_100")]
    with pytest.raises(VintageConflictError, match="mixed_units"):
        sel(rows)
    _assert_shuffle_invariant(sel, rows)


@pytest.mark.parametrize("field", ["country_iso3", "period", "vintage"])
@pytest.mark.parametrize("mode", ["missing", "none"])
def test_r04_malformed_rows_named(sel, field: str, mode: str) -> None:
    bad = _vrow()
    if mode == "missing":
        del bad[field]
    else:
        bad[field] = None
    with pytest.raises(VintageConflictError, match="malformed_row"):
        sel([_vrow(country_iso3="ZAF"), bad])


@pytest.mark.parametrize("bad_vintage", ["not-a-date", ""])
def test_r04_unparseable_vintage_deterministic(sel, bad_vintage: str) -> None:
    # Contract ambiguity resolved: §2 rule 2 explicitly preserves ISO-STRING
    # strict-> semantics and rule 5 names only MISSING key fields as
    # malformed_row, so a non-empty unparseable vintage is not a frozen
    # rejection case. The frozen guarantee that still applies to ANY input is
    # rule 4: every permutation yields the identical result or identical error
    # (never an order-dependent silent choice). Missing/None vintage IS pinned
    # as malformed_row in test_r04_malformed_rows_named above.
    rows = [_vrow(vintage=bad_vintage), _vrow(vintage="2024-06-15", value=2.9)]
    _assert_shuffle_invariant(sel, rows)


def test_r04_conflict_error_is_value_error(sel) -> None:
    assert issubclass(VintageConflictError, ValueError)
    with pytest.raises(ValueError, match="conflicting_values"):
        sel([_vrow(value=2.5), _vrow(value=2.9)])


def test_r04_availability_filter_precedes_max_vintage(sel) -> None:
    # ECONOMIC INVARIANT: a newer vintage released AFTER as_of must not win
    # over an older available one; without as_of the newer vintage wins.
    older = _vrow(vintage="2024-01-25", value=2.5)
    newer = _vrow(
        vintage="2024-06-15",
        value=2.9,
        release_time="2024-06-15T13:30:00Z",
        retrieval_time="2024-06-15T14:00:00Z",
    )
    assert sel([older, newer], as_of="2024-03-01") == {("USA", "2023-01-01"): older}
    assert sel([older, newer]) == {("USA", "2023-01-01"): newer}
    _assert_shuffle_invariant(
        functools.partial(sel, as_of="2024-03-01"), [older, newer]
    )


@pytest.mark.parametrize(
    ("release", "newer_wins"),
    [
        ("2024-03-01T23:59:59Z", True),  # end-of-day UTC boundary: included
        ("2024-03-02T00:00:00Z", False),  # next UTC day: excluded
        ("2024-03-01T20:00:00-05:00", False),  # = 2024-03-02T01:00Z
        ("2024-03-01T20:00:00+02:00", True),  # = 2024-03-01T18:00Z
    ],
)
def test_r04_as_of_end_of_day_utc_boundary(sel, release: str, newer_wins: bool) -> None:
    older = _vrow(vintage="2024-01-25", value=2.5)
    newer = _vrow(vintage="2024-03-01", value=2.9, release_time=release)
    winner = newer if newer_wins else older
    assert sel([older, newer], as_of="2024-03-01") == {("USA", "2023-01-01"): winner}


@pytest.mark.parametrize(
    "release",
    [None, "absent", "not-a-date", "25/01/2024", ""],
)
def test_r04_unknown_release_never_retrieval_substituted(sel, release) -> None:
    # The newer row's release_time is missing/unparseable but its
    # retrieval_time IS known and <= as_of. Unknown release is NEVER
    # substituted by retrieval_time: the row is EXCLUDED when as_of is given.
    newer = _vrow(
        vintage="2024-06-15",
        value=2.9,
        retrieval_time="2024-06-15T14:00:00Z",
    )
    if release == "absent":
        del newer["release_time"]
    else:
        newer["release_time"] = release
    older = _vrow(vintage="2024-01-25", value=2.5)
    assert sel([older, newer], as_of="2024-07-01") == {("USA", "2023-01-01"): older}


def test_r04_no_as_of_unknown_release_still_eligible(sel) -> None:
    # Without as_of there is no availability filter: an unknown release does
    # not disqualify the newest vintage.
    newer = _vrow(vintage="2024-06-15", value=2.9, release_time=None)
    older = _vrow(vintage="2024-01-25", value=2.5)
    assert sel([older, newer]) == {("USA", "2023-01-01"): newer}


def test_r04_explicit_source_filter_precedes_max_vintage(sel) -> None:
    wb = _vrow(vintage="2024-01-25", value=2.5)
    imf = _vrow(vintage="2024-06-15", value=2.9, source=dict(_IMF_SOURCE))
    filtered = sel([wb, imf], source=("world_bank", "NY.GDP.MKTP.KD.ZG"))
    assert filtered == {("USA", "2023-01-01"): wb}
    assert sel([wb, imf]) == {("USA", "2023-01-01"): imf}
    assert sel([wb, imf], source=("oecd", "MEI.GDP")) == {}
    # The filter matches system/code; role is not part of the filter tuple.
    wb_fallback = _vrow(
        vintage="2024-06-15",
        value=3.0,
        source={**wb["source"], "role": "fallback"},
    )
    assert sel([wb, wb_fallback], source=("world_bank", "NY.GDP.MKTP.KD.ZG")) == {
        ("USA", "2023-01-01"): wb_fallback
    }


@pytest.mark.parametrize("variant", ["none", "absent"])
def test_r04_unnamed_source_rows(sel, variant: str) -> None:
    unnamed = _vrow(vintage="2024-06-15", value=2.9)
    if variant == "none":
        unnamed["source"] = None
    else:
        del unnamed["source"]
    named = _vrow(vintage="2024-01-25", value=2.5)
    # No explicit filter: unnamed rows participate (newest wins).
    assert sel([named, unnamed]) == {("USA", "2023-01-01"): unnamed}
    # Explicit filter: unnamed rows can never match it.
    assert sel([named, unnamed], source=("world_bank", "NY.GDP.MKTP.KD.ZG")) == {
        ("USA", "2023-01-01"): named
    }


def test_r04_served_record_travels_untouched(sel) -> None:
    row = _vrow(synthetic_extra={"nested": [1, 2, 3]})
    result = sel([row])
    assert result[("USA", "2023-01-01")] == row  # every field preserved
    assert result[("USA", "2023-01-01")]["synthetic_extra"] == {"nested": [1, 2, 3]}


def test_r04_groups_resolve_independently(sel) -> None:
    usa_old = _vrow(vintage="2024-01-25", value=2.5)
    usa_new = _vrow(vintage="2024-06-15", value=2.9)
    zaf = _vrow(country_iso3="ZAF", period="2023-01-01", value=0.7)
    usa_feb = _vrow(period="2023-02-01", value=2.6)
    result = sel([usa_old, usa_new, zaf, usa_feb])
    assert result == {
        ("USA", "2023-01-01"): usa_new,
        ("ZAF", "2023-01-01"): zaf,
        ("USA", "2023-02-01"): usa_feb,
    }
    _assert_shuffle_invariant(sel, [usa_old, usa_new, zaf, usa_feb])


def test_r04_empty_input(sel) -> None:
    assert sel([]) == {}


def test_r04_shuffle_invariant_malformed(sel) -> None:
    bad = _vrow()
    del bad["vintage"]
    _assert_shuffle_invariant(sel, [_vrow(country_iso3="ZAF"), bad, _vrow()])


@pytest.mark.parametrize("module", [pairing, indexing])
def test_r04_pairing_indexing_delegate_to_shared_selector(sel, module) -> None:
    # E4 crosswalk: the private resolvers must behave IDENTICALLY to the shared
    # selector (same result, same error type AND message) — no first-wins.
    rows = [_vrow(), _vrow(vintage="2023-01-25", value=2.0)]
    assert module._resolve_latest(list(rows)) == sel(list(rows))
    conflict_rows = [_vrow(value=2.5), _vrow(value=2.9)]
    with pytest.raises(VintageConflictError) as shared_exc:
        sel(list(conflict_rows))
    with pytest.raises(VintageConflictError) as own_exc:
        module._resolve_latest(list(conflict_rows))
    assert str(own_exc.value) == str(shared_exc.value)


# =============================================================================
# §2 fetch cache — revision/source/as_of key dimensions, scoped clearing
# =============================================================================


@pytest.fixture()
def cache_spy(monkeypatch):
    """Counting MockTransport client installed into the fetch module.

    Same pattern as tests/test_reliability.py (cache_calls): zero egress, one
    synthetic row per list route, constant revision header. Global cache
    clears here are TEST isolation only (the product code must never globally
    clear — that is what the scoped-clear tests below pin).
    """
    state = {"calls": 0, "fail": False, "requests": []}
    rows_by_path = {
        "/countries": [_country(0)],
        "/indicators": [_indicator(0)],
        "/observations": [_obs(0)],
        "/metrics": [_metric(0)],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        state["calls"] += 1
        state["requests"].append(request)
        if state["fail"]:
            raise httpx.ConnectError("down")
        rows = rows_by_path.get(request.url.path, [])
        response = httpx.Response(200, json=rows)
        response.headers["X-Total-Count"] = str(len(rows))
        response.headers["X-Dataset-Revision"] = state.get(
            "response_revision",
            request.headers.get("X-Dataset-Revision-Pin", "ns-synthetic:0"),
        )
        return response

    class MockClient(QueryServiceClient):
        def __init__(self, base_url: str = "http://test", **kw) -> None:
            super().__init__(base_url, transport=httpx.MockTransport(handler), **kw)

    monkeypatch.setattr(fetch_mod, "QueryServiceClient", MockClient)
    st.cache_data.clear()
    yield state
    st.cache_data.clear()


def test_r04_cache_ttl_and_data_version_pins() -> None:
    assert fetch_mod.CACHE_TTL == 60
    assert fetch_mod.DATA_VERSION == "s03-v1"


def test_r04_revision_is_cache_key_dimension(cache_spy) -> None:
    _need(_FETCH_REV, "fetch revision keyword (Agent A)")
    url = "http://test"
    fetch_mod.fetch_countries(url, revision="ns-synthetic:1")
    assert cache_spy["calls"] == 1
    fetch_mod.fetch_countries(url, revision="ns-synthetic:1")
    assert cache_spy["calls"] == 1  # identical revision -> cache hit
    fetch_mod.fetch_countries(url, revision="ns-synthetic:2")
    assert cache_spy["calls"] == 2  # new revision -> new key, real re-read
    fetch_mod.fetch_countries(url, revision="ns-synthetic:1")
    assert cache_spy["calls"] == 2  # the old-revision entry is still alive
    # The revision actually reached the wire as the frozen pin header.
    pinned = [r.headers.get("X-Dataset-Revision-Pin") for r in cache_spy["requests"]]
    assert pinned == ["ns-synthetic:1", "ns-synthetic:2"]


def test_r04_revision_none_is_stable_key_dimension(cache_spy) -> None:
    # Contract ambiguity resolved: the contract freezes revision as an explicit
    # key dimension but does NOT freeze key equality between an omitted default
    # and an explicit None (streamlit hashes supplied kwargs). The frozen
    # guarantees: None is a STABLE key (repeat -> hit) and differs from a set
    # revision.
    _need(_FETCH_REV, "fetch revision keyword (Agent A)")
    url = "http://test"
    fetch_mod.fetch_countries(url, revision=None)
    fetch_mod.fetch_countries(url, revision=None)
    assert cache_spy["calls"] == 1  # explicit None repeats are cache hits
    fetch_mod.fetch_countries(url, revision="ns-synthetic:1")
    assert cache_spy["calls"] == 2  # None vs a set revision: distinct keys
    fetch_mod.fetch_countries(url, revision=None)
    assert cache_spy["calls"] == 2  # the None entry is still alive


def test_r04_as_of_is_key_only_dimension(cache_spy) -> None:
    _need(_OBS_SCOPE, "fetch_observations source/as_of keywords (Agent A)")
    url = "http://test"
    a = fetch_mod.fetch_observations(url, "gdp_real_growth", "USA", as_of="2024-01-01")
    b = fetch_mod.fetch_observations(url, "gdp_real_growth", "USA", as_of="2024-02-01")
    assert cache_spy["calls"] == 2  # as_of separates keys conservatively
    fetch_mod.fetch_observations(url, "gdp_real_growth", "USA", as_of="2024-01-01")
    assert cache_spy["calls"] == 2  # identical as_of -> hit
    assert a == b  # raw served rows do not depend on as_of
    # KEY-ONLY: as_of must never leak into the served request.
    assert all("as_of" not in r.url.params for r in cache_spy["requests"])


def test_r04_source_is_key_only_dimension(cache_spy) -> None:
    _need(_OBS_SCOPE, "fetch_observations source/as_of keywords (Agent A)")
    url = "http://test"
    fetch_mod.fetch_observations(
        url, "gdp_real_growth", "USA", source=("world_bank", "NY.GDP.MKTP.KD.ZG")
    )
    fetch_mod.fetch_observations(
        url, "gdp_real_growth", "USA", source=("imf", "IFS.GDP")
    )
    fetch_mod.fetch_observations(url, "gdp_real_growth", "USA", source=None)
    assert cache_spy["calls"] == 3  # three distinct source keys
    fetch_mod.fetch_observations(
        url, "gdp_real_growth", "USA", source=("imf", "IFS.GDP")
    )
    assert cache_spy["calls"] == 3  # repeat -> hit
    assert all("source" not in r.url.params for r in cache_spy["requests"])


def test_r04_no_cross_key_clear_observations(cache_spy) -> None:
    # Per-function .clear() is the scoped invalidation seam: clearing
    # observations must leave countries/indicators entries intact.
    url = "http://test"
    fetch_mod.fetch_countries(url)
    fetch_mod.fetch_indicators(url)
    fetch_mod.fetch_observations(url, "gdp_real_growth", "USA")
    assert cache_spy["calls"] == 3
    fetch_mod.fetch_observations.clear()
    fetch_mod.fetch_countries(url)
    fetch_mod.fetch_indicators(url)
    assert cache_spy["calls"] == 3  # other functions still cached
    fetch_mod.fetch_observations(url, "gdp_real_growth", "USA")
    assert cache_spy["calls"] == 4  # ONLY observations re-fetched


def test_r04_no_cross_key_clear_countries(cache_spy) -> None:
    url = "http://test"
    fetch_mod.fetch_countries(url)
    fetch_mod.fetch_observations(url, "gdp_real_growth", "USA")
    assert cache_spy["calls"] == 2
    fetch_mod.fetch_countries.clear()
    fetch_mod.fetch_observations(url, "gdp_real_growth", "USA")
    assert cache_spy["calls"] == 2  # observations entry survived
    fetch_mod.fetch_countries(url)
    assert cache_spy["calls"] == 3  # ONLY countries re-fetched


def test_r04_failures_never_cached_with_revision(cache_spy) -> None:
    _need(_FETCH_REV, "fetch revision keyword (Agent A)")
    cache_spy["fail"] = True
    url = "http://test"
    with pytest.raises(QueryServiceError):
        fetch_mod.fetch_countries(url, revision="ns-synthetic:1")
    n1 = cache_spy["calls"]
    with pytest.raises(QueryServiceError):
        fetch_mod.fetch_countries(url, revision="ns-synthetic:1")
    assert cache_spy["calls"] > n1  # re-executed, never a cached failure


def test_r04_vintage_mode_validation_preserved_with_revision(cache_spy) -> None:
    _need(_FETCH_REV, "fetch revision keyword (Agent A)")
    with pytest.raises(ValueError, match="vintage_mode"):
        fetch_mod.fetch_observations(
            "http://test",
            "gdp_real_growth",
            "USA",
            vintage_mode="bogus",
            revision="ns-synthetic:1",
        )
    assert cache_spy["calls"] == 0


# =============================================================================
# §1 real PostgreSQL — shipped trigger mechanism on the guarded disposable DB
# =============================================================================

# The frozen contract §1 dataset table set (10) and operational exclusions (4).
_DATASET_TABLES = frozenset(
    {
        "countries",
        "indicators",
        "source_catalog",
        "release_calendar",
        "raw_observations",
        "normalized_observations",
        "derived_metrics",
        "metric_versions",
        "data_quality_flags",
        "vintage_import_batches",
    }
)
_OPERATIONAL_TABLES = frozenset(
    {"briefing_runs", "briefing_claims", "briefing_paid_ledger", "refresh_runs"}
)

# TRUNCATE ... CASCADE fires the statement-level AFTER TRUNCATE trigger on
# EVERY table in the FK cascade closure (even empty ones). Closure sizes derived
# from the frozen S03/additive FK graph in db/models.py (child -> parent):
#   source_catalog->indicators; release_calendar->countries,indicators;
#   raw_observations->source_catalog,countries,indicators;
#   normalized_observations->indicators,countries,source_catalog;
#   derived_metrics->countries; metric_versions->derived_metrics;
#   data_quality_flags->normalized_observations; vintage_import_batches: none.
_TRUNCATE_CLOSURE = {
    "countries": 7,
    "indicators": 6,
    "source_catalog": 4,
    "release_calendar": 1,
    "raw_observations": 1,
    "normalized_observations": 2,
    "derived_metrics": 2,
    "metric_versions": 1,
    "data_quality_flags": 1,
    "vintage_import_batches": 1,
}

_INSERT_SQL = {
    "countries": (
        "INSERT INTO countries (iso3, name, rationale) "
        "VALUES ('SYN', 'Synthetic X', 'synthetic')"
    ),
    "indicators": (
        "INSERT INTO indicators (indicator_id, name, module, unit, frequency, "
        "seasonal_adjustment, fallback_status, comparability_notes, limitations) "
        "VALUES ('syn_ind', 'Synthetic Ind', 'macro', 'percent_per_year', "
        "'annual', 'varies', 'none', 'synthetic', 'synthetic')"
    ),
    "source_catalog": (
        "INSERT INTO source_catalog (system, code, role, verified, coverage, "
        "indicator_id) VALUES ('fred', 'SYN.X', 'primary', 'confirmed', "
        "'synthetic', 'gdp_real_growth')"
    ),
    "release_calendar": (
        "INSERT INTO release_calendar (source_system, country_iso3, indicator_id, "
        "reference_period, scheduled_release, notes) VALUES ('world_bank', "
        "'USA', 'gdp_real_growth', DATE '2024-01-01', "
        "TIMESTAMPTZ '2024-06-15 13:30:00+00', 'synthetic')"
    ),
    "raw_observations": (
        "INSERT INTO raw_observations (source_id, country_iso3, indicator_id, "
        "period, value, payload) VALUES (:source_id, 'USA', 'gdp_real_growth', "
        "DATE '2024-01-01', 2.5, CAST('{\"synthetic\": true}' AS json))"
    ),
    "normalized_observations": (
        "INSERT INTO normalized_observations (indicator_id, country_iso3, period, "
        "value, unit, frequency, seasonal_adjustment, source_id, release_time, "
        "retrieval_time, vintage, evidence_label, quality_grade) VALUES "
        "('gdp_real_growth', 'USA', DATE '2024-01-01', 2.9, 'percent_per_year', "
        "'annual', 'varies', :source_id, TIMESTAMPTZ '2024-06-15 13:30:00+00', "
        "TIMESTAMPTZ '2024-06-15 14:00:00+00', DATE '2024-06-15', 'synthetic', "
        "'official')"
    ),
    "derived_metrics": (
        "INSERT INTO derived_metrics (metric_key, country_iso3, period, value, "
        "formula_ref, inputs) VALUES ('syn.metric2', 'USA', DATE '2024-01-01', "
        "0.4, 'synthetic', CAST('{}' AS json))"
    ),
    "metric_versions": (
        "INSERT INTO metric_versions (metric_id, version, definition) "
        "VALUES (:metric_id, 'v2', 'synthetic')"
    ),
    "data_quality_flags": (
        "INSERT INTO data_quality_flags (normalized_observation_id, flag_code, "
        "description) VALUES (:norm_id, 'syn2', 'synthetic')"
    ),
    "vintage_import_batches": (
        "INSERT INTO vintage_import_batches (batch_key, indicator_id, country_iso3, "
        "source_system, source_code, vintage_start, vintage_end, started_at, "
        "status, n_vintages_fetched, n_points_fetched, n_rows_inserted, "
        "n_rows_skipped_duplicate, n_raw_archived, n_release_calendar_entries, "
        "manifest) VALUES ('syn-batch-2', 'gdp_real_growth', 'USA', "
        "'world_bank', 'SYN.GDP', DATE '2024-06-15', DATE '2024-06-15', "
        "TIMESTAMPTZ '2024-06-15 14:00:00+00', 'running', 0, 0, 0, 0, 0, 0, "
        "CAST('[]' AS json))"
    ),
}

_WHERE = {
    "countries": "iso3 = 'SYN'",
    "indicators": "indicator_id = 'syn_ind'",
    "source_catalog": "code = 'SYN.X'",
    "release_calendar": "reference_period = DATE '2024-01-01'",
    "raw_observations": "period = DATE '2024-01-01'",
    "normalized_observations": "period = DATE '2024-01-01'",
    "derived_metrics": "metric_key = 'syn.metric2'",
    "metric_versions": "version = 'v2'",
    "data_quality_flags": "flag_code = 'syn2'",
    "vintage_import_batches": "batch_key = 'syn-batch-2'",
}

_UPDATE_SQL = {
    "countries": "UPDATE countries SET name = 'Changed' WHERE " + _WHERE["countries"],
    "indicators": "UPDATE indicators SET name = 'Changed' WHERE "
    + _WHERE["indicators"],
    "source_catalog": "UPDATE source_catalog SET coverage = 'changed' WHERE "
    + _WHERE["source_catalog"],
    "release_calendar": "UPDATE release_calendar SET notes = 'changed' WHERE "
    + _WHERE["release_calendar"],
    "raw_observations": "UPDATE raw_observations SET payload = "
    "CAST('{\"synthetic\": false}' AS json) WHERE " + _WHERE["raw_observations"],
    "normalized_observations": "UPDATE normalized_observations SET "
    "quality_grade = 'revised' WHERE " + _WHERE["normalized_observations"],
    "derived_metrics": "UPDATE derived_metrics SET formula_ref = 'changed' WHERE "
    + _WHERE["derived_metrics"],
    "metric_versions": "UPDATE metric_versions SET definition = 'changed' WHERE "
    + _WHERE["metric_versions"],
    "data_quality_flags": "UPDATE data_quality_flags SET description = 'changed' "
    "WHERE " + _WHERE["data_quality_flags"],
    "vintage_import_batches": "UPDATE vintage_import_batches SET notes = 'changed' "
    "WHERE " + _WHERE["vintage_import_batches"],
}


def _install_ddl(engine, mod) -> None:
    """Execute the SHIPPED migration DDL constants + seed row (contract §1)."""
    with engine.begin() as conn:
        conn.execute(text(mod.BUMP_FUNCTION_SQL))
        for table in mod.TRIGGER_TABLES:
            conn.execute(text(mod.trigger_sql(table)))
        conn.execute(text(mod.SEED_ROW_SQL))


def _generation(engine) -> int:
    with engine.connect() as conn:
        return conn.execute(
            text("SELECT generation FROM dataset_generation WHERE id = 1")
        ).scalar_one()


@pytest.fixture()
def migration_ddl(session):
    _need(
        _MIGRATION is not None,
        "alembic/versions/c3d4e5f6a7b8_r04_dataset_generation.py (main)",
    )
    for const in ("BUMP_FUNCTION_SQL", "TRIGGER_TABLES", "trigger_sql", "SEED_ROW_SQL"):
        _need(hasattr(_MIGRATION, const), f"migration constant {const} (main)")
    _need(
        "dataset_generation" in Base.metadata.tables,
        "models.DatasetGeneration additive table (main)",
    )
    _install_ddl(session.get_bind(), _MIGRATION)
    return _MIGRATION


@pytest.fixture()
def pg_base(session, migration_ddl):
    """Minimal synthetic FK parents + one row per dependent dataset table."""
    session.add(Country(iso3="USA", name="Synthetic USA", rationale="synthetic"))
    session.add(
        Indicator(
            indicator_id="gdp_real_growth",
            name="Synthetic GDP growth",
            module="macro",
            unit="percent_per_year",
            frequency="annual",
            seasonal_adjustment="varies",
            fallback_status="none",
            comparability_notes="synthetic",
            limitations="synthetic",
        )
    )
    session.flush()
    source = SourceCatalogEntry(
        system="world_bank",
        code="SYN.GDP",
        role="primary",
        verified="confirmed",
        coverage="synthetic",
        indicator_id="gdp_real_growth",
    )
    session.add(source)
    session.flush()
    norm = NormalizedObservation(
        indicator_id="gdp_real_growth",
        country_iso3="USA",
        period=date(2023, 1, 1),
        value=Decimal("2.5"),
        unit="percent_per_year",
        frequency="annual",
        seasonal_adjustment="varies",
        source_id=source.id,
        release_time=datetime(2024, 1, 25, 13, 30, tzinfo=UTC),
        retrieval_time=datetime(2024, 1, 25, 14, 0, tzinfo=UTC),
        vintage=date(2024, 1, 25),
        evidence_label="synthetic",
        quality_grade="official",
    )
    session.add(norm)
    session.flush()
    metric = DerivedMetric(
        metric_key="syn.metric",
        country_iso3="USA",
        period=date(2023, 1, 1),
        value=Decimal("0.4"),
        formula_ref="synthetic",
        inputs={"observation_ids": [norm.id]},
    )
    session.add(metric)
    session.flush()
    session.add_all(
        [
            MetricVersion(metric_id=metric.id, version="v1", definition="synthetic"),
            DataQualityFlag(
                normalized_observation_id=norm.id,
                flag_code="syn",
                description="synthetic",
            ),
            ReleaseCalendarEntry(
                source_system="world_bank",
                country_iso3="USA",
                indicator_id="gdp_real_growth",
                reference_period=date(2023, 1, 1),
                scheduled_release=datetime(2024, 1, 25, 13, 30, tzinfo=UTC),
                notes="synthetic",
            ),
            RawObservation(
                source_id=source.id,
                country_iso3="USA",
                indicator_id="gdp_real_growth",
                period=date(2023, 1, 1),
                value=Decimal("2.5"),
                payload={"synthetic": True},
            ),
            VintageImportBatch(
                batch_key="syn-batch",
                indicator_id="gdp_real_growth",
                country_iso3="USA",
                source_system="world_bank",
                source_code="SYN.GDP",
                vintage_start=date(2024, 1, 25),
                vintage_end=date(2024, 1, 25),
                started_at=datetime(2024, 1, 25, 14, 0, tzinfo=UTC),
                manifest=[],
            ),
        ]
    )
    session.commit()
    return SimpleNamespace(source_id=source.id, norm_id=norm.id, metric_id=metric.id)


def _params(base) -> dict:
    return {
        "source_id": base.source_id,
        "norm_id": base.norm_id,
        "metric_id": base.metric_id,
    }


def test_r04_shipped_table_set_and_trigger_coverage(session, migration_ddl) -> None:
    assert isinstance(migration_ddl.TRIGGER_TABLES, tuple)
    assert set(migration_ddl.TRIGGER_TABLES) == _DATASET_TABLES
    # information_schema.triggers OMITS TRUNCATE (non-SQL-standard), so read
    # pg_trigger directly. tgtype is a bitmask: bit0(1)=ROW vs STATEMENT,
    # bit1(2)=BEFORE vs AFTER, bit2(4)=INSERT, bit3(8)=DELETE, bit4(16)=UPDATE,
    # bit5(32)=TRUNCATE. Statement-level AFTER triggers have bits 0 and 1 clear.
    rows = session.execute(
        text(
            "SELECT c.relname, t.tgtype, p.proname "
            "FROM pg_trigger t "
            "JOIN pg_class c ON c.oid = t.tgrelid "
            "JOIN pg_namespace n ON n.oid = c.relnamespace "
            "JOIN pg_proc p ON p.oid = t.tgfoid "
            "WHERE NOT t.tgisinternal AND n.nspname = 'public'"
        )
    ).all()
    installed = set()
    for relname, tgtype, proname in rows:
        assert proname == "bump_dataset_generation"
        assert not (tgtype & 1), "must be statement-level (ROW bit clear)"
        timing = "BEFORE" if tgtype & 2 else "AFTER"
        for bit, op in ((4, "INSERT"), (8, "DELETE"), (16, "UPDATE"), (32, "TRUNCATE")):
            if tgtype & bit:
                installed.add((relname, op, timing))
    expected = {
        (table, op, "AFTER")
        for table in _DATASET_TABLES
        for op in ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    }
    # Exact equality: 10 tables x 4 AFTER statement events, and NOTHING on the
    # operational tables (briefing_runs, briefing_claims, briefing_paid_ledger,
    # refresh_runs) or anywhere else.
    assert installed == expected
    assert not ({r[0] for r in rows} & _OPERATIONAL_TABLES)
    assert (
        session.execute(
            text(
                "SELECT count(*) FROM pg_proc WHERE proname = 'bump_dataset_generation'"
            )
        ).scalar_one()
        == 1
    )


def test_r04_seed_row_single_generation_zero(session, migration_ddl) -> None:
    row = session.execute(
        text("SELECT id, generation, updated_at FROM dataset_generation")
    ).one()
    assert row[0] == 1
    assert row[1] == 0
    assert row[2] is not None
    assert (
        session.execute(text("SELECT count(*) FROM dataset_generation")).scalar_one()
        == 1
    )


@pytest.mark.parametrize("table", sorted(_DATASET_TABLES))
@pytest.mark.parametrize("op", ["INSERT", "UPDATE", "DELETE", "TRUNCATE"])
def test_r04_trigger_bumps_generation_in_writer_txn(
    pg_base, session, table: str, op: str
) -> None:
    engine = session.get_bind()
    params = _params(pg_base)
    if op in ("UPDATE", "DELETE"):
        # Land the target row first (committed), then re-baseline.
        assert session.execute(text(_INSERT_SQL[table]), params).rowcount == 1
        session.commit()
    g0 = _generation(engine)
    if op == "INSERT":
        assert session.execute(text(_INSERT_SQL[table]), params).rowcount == 1
        expected = 1
    elif op == "UPDATE":
        assert session.execute(text(_UPDATE_SQL[table]), params).rowcount == 1
        expected = 1
    elif op == "DELETE":
        assert (
            session.execute(
                text(f"DELETE FROM {table} WHERE {_WHERE[table]}"), params
            ).rowcount
            == 1
        )
        expected = 1
    else:
        session.execute(text(f"TRUNCATE TABLE {table} CASCADE"))
        expected = _TRUNCATE_CLOSURE[table]
    # The bump is visible INSIDE the still-uncommitted writer transaction.
    assert (
        session.execute(
            text("SELECT generation FROM dataset_generation WHERE id = 1")
        ).scalar_one()
        == g0 + expected
    )
    session.commit()
    assert _generation(engine) == g0 + expected
    if op == "TRUNCATE":
        assert session.execute(text(f"SELECT count(*) FROM {table}")).scalar_one() == 0


def test_r04_statement_level_multi_row_insert_bumps_once(pg_base, session) -> None:
    engine = session.get_bind()
    g0 = _generation(engine)
    session.execute(
        text(
            "INSERT INTO countries (iso3, name, rationale) VALUES "
            "('SY1', 'Synthetic 1', 'synthetic'), "
            "('SY2', 'Synthetic 2', 'synthetic')"
        )
    )
    session.commit()
    assert _generation(engine) == g0 + 1  # statement-level, not row-level


@pytest.mark.parametrize(
    ("table", "op"),
    [
        ("countries", "INSERT"),
        ("normalized_observations", "UPDATE"),
        ("metric_versions", "TRUNCATE"),
    ],
)
def test_r04_rolled_back_write_does_not_bump(pg_base, session, table, op) -> None:
    engine = session.get_bind()
    params = _params(pg_base)
    if op == "UPDATE":
        session.execute(text(_INSERT_SQL[table]), params)
        session.commit()
    g0 = _generation(engine)
    if op == "INSERT":
        session.execute(text(_INSERT_SQL[table]), params)
        delta = 1
    elif op == "UPDATE":
        session.execute(text(_UPDATE_SQL[table]), params)
        delta = 1
    else:
        session.execute(text(f"TRUNCATE TABLE {table} CASCADE"))
        delta = _TRUNCATE_CLOSURE[table]
    # Uncommitted bump visible to the writer itself ...
    assert (
        session.execute(
            text("SELECT generation FROM dataset_generation WHERE id = 1")
        ).scalar_one()
        == g0 + delta
    )
    session.rollback()
    # ... but a rolled-back write leaves NO trace for any other transaction.
    assert _generation(engine) == g0
    if op == "INSERT":
        assert (
            session.execute(
                text(f"SELECT count(*) FROM {table} WHERE {_WHERE[table]}")
            ).scalar_one()
            == 0
        )
    if op == "TRUNCATE":
        assert session.execute(text(f"SELECT count(*) FROM {table}")).scalar_one() > 0


def test_r04_concurrent_writers_monotonic_no_lost_increments(pg_base, session) -> None:
    engine = session.get_bind()
    g0 = _generation(engine)
    n = 8
    errors: list[BaseException] = []
    seen: list[int] = []
    lock = threading.Lock()

    def writer(i: int) -> None:
        factory = sessionmaker(bind=engine, autoflush=False)
        s = factory()
        try:
            s.execute(
                text(
                    "INSERT INTO countries (iso3, name, rationale) VALUES "
                    "(:iso3, :name, 'synthetic')"
                ),
                {"iso3": f"W{i:02d}", "name": f"Synthetic writer {i}"},
            )
            s.commit()
            g = s.execute(
                text("SELECT generation FROM dataset_generation WHERE id = 1")
            ).scalar_one()
            with lock:
                seen.append(g)
        except BaseException as exc:  # noqa: BLE001 - report, never swallow
            with lock:
                errors.append(exc)
        finally:
            s.close()

    threads = [threading.Thread(target=writer, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    assert not any(t.is_alive() for t in threads), "writer deadlocked"
    assert not errors, f"writer failures: {errors!r}"
    assert _generation(engine) == g0 + n  # exactly n bumps, none lost
    assert all(g0 < g <= g0 + n for g in seen)
    assert max(seen) == g0 + n  # the last committed writer saw the final value


# --- operational tables must NOT bump -----------------------------------------

_OP_INSERT = {
    "briefing_runs": (
        "INSERT INTO briefing_runs (model, prompt_version, status) "
        "VALUES ('synthetic-model', 'v1', 'completed')"
    ),
    "briefing_claims": (
        "INSERT INTO briefing_claims (briefing_run_id, claim_text, evidence_refs, "
        "validated) VALUES (:run_id, 'synthetic claim 2', CAST('[]' AS json), false)"
    ),
    "briefing_paid_ledger": (
        "INSERT INTO briefing_paid_ledger (principal, idempotency_key, "
        "request_digest, country_iso3, evidence_version, model_policy, status, "
        "reserved_cost_minor, input_tokens_bound, output_tokens_bound, "
        "correlation_id, utc_day) VALUES ('synthetic', 'syn-key-2', "
        "'0000000000000000000000000000000000000000000000000000000000000000', "
        "'USA', 'v1', 'synthetic', 'completed', 0, 100, 100, 'syn-corr-2', "
        "DATE '2024-01-25')"
    ),
    "refresh_runs": (
        'INSERT INTO refresh_runs ("trigger", status, series_total, '
        "series_failed, outcomes) VALUES ('scheduled', 'succeeded', 0, 0, "
        "CAST('[]' AS json))"
    ),
}
_OP_WHERE = {
    "briefing_runs": "model = 'synthetic-model'",
    "briefing_claims": "claim_text = 'synthetic claim 2'",
    "briefing_paid_ledger": "idempotency_key = 'syn-key-2'",
    "refresh_runs": "\"trigger\" = 'scheduled'",
}
_OP_UPDATE = {
    "briefing_runs": "UPDATE briefing_runs SET status = 'failed' WHERE "
    + _OP_WHERE["briefing_runs"],
    "briefing_claims": "UPDATE briefing_claims SET validated = true WHERE "
    + _OP_WHERE["briefing_claims"],
    "briefing_paid_ledger": "UPDATE briefing_paid_ledger SET status = 'released' "
    "WHERE " + _OP_WHERE["briefing_paid_ledger"],
    "refresh_runs": "UPDATE refresh_runs SET status = 'failed' WHERE "
    + _OP_WHERE["refresh_runs"],
}


@pytest.fixture()
def op_base(session, migration_ddl):
    run = BriefingRun(model="synthetic-base", prompt_version="v1", status="completed")
    session.add(run)
    session.flush()
    session.add_all(
        [
            BriefingClaim(
                briefing_run_id=run.id,
                claim_text="synthetic claim",
                evidence_refs=[],
                validated=False,
            ),
            RefreshRun(trigger="manual", status="running", outcomes=[]),
            BriefingPaidLedger(
                principal="synthetic",
                idempotency_key="syn-key",
                request_digest="0" * 64,
                country_iso3="USA",
                evidence_version="v1",
                model_policy="synthetic",
                status="completed",
                reserved_cost_minor=0,
                input_tokens_bound=100,
                output_tokens_bound=100,
                correlation_id="syn-corr",
                utc_day=date(2024, 1, 25),
            ),
        ]
    )
    session.commit()
    return SimpleNamespace(run_id=run.id)


@pytest.mark.parametrize("table", sorted(_OPERATIONAL_TABLES))
@pytest.mark.parametrize("op", ["INSERT", "UPDATE", "DELETE", "TRUNCATE"])
def test_r04_operational_tables_do_not_bump(op_base, session, table, op) -> None:
    engine = session.get_bind()
    params = {"run_id": op_base.run_id}
    if op in ("UPDATE", "DELETE"):
        assert session.execute(text(_OP_INSERT[table]), params).rowcount == 1
        session.commit()
    g0 = _generation(engine)
    if op == "INSERT":
        assert session.execute(text(_OP_INSERT[table]), params).rowcount == 1
    elif op == "UPDATE":
        assert session.execute(text(_OP_UPDATE[table]), params).rowcount == 1
    elif op == "DELETE":
        assert (
            session.execute(
                text(f"DELETE FROM {table} WHERE {_OP_WHERE[table]}"), params
            ).rowcount
            == 1
        )
    else:
        cascade = " CASCADE" if table == "briefing_runs" else ""
        session.execute(text(f"TRUNCATE TABLE {table}{cascade}"))
    # Operational audit writes change no research row: generation is untouched
    # both inside the writer transaction and after commit.
    assert (
        session.execute(
            text("SELECT generation FROM dataset_generation WHERE id = 1")
        ).scalar_one()
        == g0
    )
    session.commit()
    assert _generation(engine) == g0


# --- restored namespace: two guarded disposable databases ----------------------


@pytest.fixture()
def second_session():
    """A SECOND invocation of the SAME guarded conftest ``session`` fixture.

    Drives the existing R01 fixture function (identical guard verification,
    run-scoped create/drop, teardown) a second time so one test can hold two
    separate disposable databases. No provisioning logic is re-implemented.
    """
    gen = shared_conftest.session.__wrapped__()
    try:
        s = next(gen)
    except StopIteration:
        pytest.skip("guarded session fixture yielded no session")
    try:
        yield s
    finally:
        try:
            next(gen)
        except StopIteration:
            pass


def test_r04_restored_namespace_differs_at_equal_generation(
    session, second_session, migration_ddl
) -> None:
    _need(snapshot_mod is not None, "macropulse.api.snapshot (main)")
    engine2 = second_session.get_bind()
    _install_ddl(engine2, migration_ddl)
    # Equal generation (3 committed research writes) in BOTH databases.
    for s in (session, second_session):
        for i in range(3):
            s.execute(
                text(
                    "INSERT INTO countries (iso3, name, rationale) VALUES "
                    "(:iso3, 'Synthetic', 'synthetic')"
                ),
                {"iso3": f"S{i:02d}"},
            )
            s.commit()
    ns1, g1, rev1 = snapshot_mod.read_revision(session)
    ns2, g2, rev2 = snapshot_mod.read_revision(second_session)
    assert g1 == g2 == 3
    db1 = session.execute(text("SELECT current_database()")).scalar_one()
    db2 = second_session.execute(text("SELECT current_database()")).scalar_one()
    assert db1 != db2  # two genuinely separate disposable databases
    oid1 = session.execute(
        text("SELECT oid FROM pg_database WHERE datname = current_database()")
    ).scalar_one()
    oid2 = second_session.execute(
        text("SELECT oid FROM pg_database WHERE datname = current_database()")
    ).scalar_one()
    assert oid1 != oid2  # a restored copy is a NEW database -> new OID
    assert ns1 == f"{db1}.{oid1}"
    assert ns2 == f"{db2}.{oid2}"
    assert ns1 != ns2
    assert rev1 == f"{ns1}:{g1}"
    assert rev2 == f"{ns2}:{g2}"
    assert rev1 != rev2  # equal generation still yields distinct revisions


# =============================================================================
# §1 API surface — TestClient bound to the guarded disposable DB (zero egress)
# =============================================================================


@pytest.fixture()
def api(session, migration_ddl):
    _need(snapshot_mod is not None, "macropulse.api.snapshot (main)")
    engine = session.get_bind()
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    app = create_app(session_factory=factory)
    with TestClient(app) as tc:
        yield tc


def _add_obs(session, base, period: date, value: str, vintage: date) -> None:
    session.add(
        NormalizedObservation(
            indicator_id="gdp_real_growth",
            country_iso3="USA",
            period=period,
            value=Decimal(value),
            unit="percent_per_year",
            frequency="annual",
            seasonal_adjustment="varies",
            source_id=base.source_id,
            release_time=datetime(2024, 1, 25, 13, 30, tzinfo=UTC),
            retrieval_time=datetime(2024, 1, 25, 14, 0, tzinfo=UTC),
            vintage=vintage,
            evidence_label="synthetic",
            quality_grade="official",
        )
    )


@pytest.mark.parametrize("path", _LIST_PATHS)
def test_r04_old_client_no_pin_200_identical_shapes(api, pg_base, path) -> None:
    r = api.get(path)
    assert r.status_code == 200  # no pin header -> never 409
    assert "X-Dataset-Revision" in r.headers  # header on ALL four list endpoints
    assert "X-Total-Count" in r.headers
    body = r.json()
    assert isinstance(body, list) and body
    assert int(r.headers["X-Total-Count"]) == len(body)
    fields = set(_SHAPE_MODELS[path].model_fields)
    for row in body:
        assert set(row) == fields  # S03 wire shape unchanged
    # A matching pin changes NOTHING in the body (old/new clients see the same
    # wire shapes; the extra header is ignorable).
    r2 = api.get(
        path, headers={"X-Dataset-Revision-Pin": r.headers["X-Dataset-Revision"]}
    )
    assert r2.status_code == 200
    assert r2.json() == body
    assert r2.headers["X-Dataset-Revision"] == r.headers["X-Dataset-Revision"]
    assert r2.headers["X-Total-Count"] == r.headers["X-Total-Count"]


@pytest.mark.parametrize("path", _LIST_PATHS)
def test_r04_stale_pin_409_conflict_shape(api, pg_base, session, path) -> None:
    rev0 = api.get("/dataset-revision").json()["revision"]
    session.add(Country(iso3="SYN", name="Synthetic bump", rationale="synthetic"))
    session.commit()  # a committed research write advances the generation
    r = api.get(path, headers={"X-Dataset-Revision-Pin": rev0})
    assert r.status_code == 409
    detail = r.json()["detail"]
    assert set(detail) == {"error_code", "pinned_revision", "current_revision"}
    assert detail["error_code"] == "dataset_revision_conflict"
    assert detail["pinned_revision"] == rev0
    current = api.get("/dataset-revision").json()["revision"]
    assert detail["current_revision"] == current != rev0
    # The 409 itself carries the current revision header.
    assert r.headers["X-Dataset-Revision"] == current


def test_r04_dataset_revision_endpoint_shape(api, pg_base, session) -> None:
    r = api.get("/dataset-revision")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"revision", "namespace", "generation"}
    assert isinstance(body["generation"], int)
    assert body["revision"] == f"{body['namespace']}:{body['generation']}"
    dbname, oid = body["namespace"].rsplit(".", 1)
    assert oid.isdigit()
    assert dbname == session.execute(text("SELECT current_database()")).scalar_one()
    g0 = body["generation"]
    session.add(Country(iso3="SYN", name="Synthetic bump", rationale="synthetic"))
    session.commit()
    after = api.get("/dataset-revision").json()
    assert after["generation"] == g0 + 1
    assert after["namespace"] == body["namespace"]


def test_r04_diagnostics_endpoint_matches_service_sentinel(
    api, pg_base, session
) -> None:
    r = api.get("/diagnostics")
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "query-service"
    assert body["revision"] == api.get("/dataset-revision").json()["revision"]
    engine = session.get_bind()
    assert body["sentinel"] == build_sentinel(engine)  # service's OWN engine
    allowlist = {
        "alias",
        "branch",
        "host_tail",
        "dbname",
        "alembic_head",
        "normalized_observations",
        "preserved_md5",
    }
    assert set(body["sentinel"]) <= allowlist
    assert (
        body["sentinel"]["dbname"]
        == session.execute(text("SELECT current_database()")).scalar_one()
    )
    blob = json.dumps(body)
    password = engine.url.password
    assert not (password and password in blob), "credential leaked in diagnostics"
    assert "password" not in blob.lower()


def test_r04_health_unchanged(api, pg_base) -> None:
    r = api.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "data_mode": "database"}
    assert "X-Dataset-Revision" not in r.headers  # protected endpoint unchanged


# --- 409 BEFORE data: count/rows queries must never run on pin mismatch --------

_DATA_TABLES_SQL = (
    "countries",
    "indicators",
    "source_catalog",
    "release_calendar",
    "raw_observations",
    "normalized_observations",
    "derived_metrics",
    "metric_versions",
    "data_quality_flags",
    "vintage_import_batches",
)


@pytest.mark.parametrize("path", _LIST_PATHS)
def test_r04_409_before_any_count_or_rows_query(api, pg_base, session, path) -> None:
    engine = session.get_bind()
    data_queries: list[str] = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        low = statement.lower().lstrip()
        if low.startswith("select") and any(t in low for t in _DATA_TABLES_SQL):
            data_queries.append(statement)

    event.listen(engine, "before_cursor_execute", capture)
    try:
        rev0 = api.get("/dataset-revision").json()["revision"]
        session.add(Country(iso3="SYN", name="Synthetic bump", rationale="synthetic"))
        session.commit()
        data_queries.clear()  # ignore the setup write path
        r = api.get(path, headers={"X-Dataset-Revision-Pin": rev0})
        assert r.status_code == 409
        assert data_queries == []  # NO count/rows query ran before the 409
        # Control: a matching pin DOES reach the data queries.
        current = api.get("/dataset-revision").json()["revision"]
        r2 = api.get(path, headers={"X-Dataset-Revision-Pin": current})
        assert r2.status_code == 200
        assert data_queries, "control read never queried data"
        # Control: no pin at all also reaches the data queries (old clients).
        data_queries.clear()
        r3 = api.get(path)
        assert r3.status_code == 200
        assert data_queries
    finally:
        event.remove(engine, "before_cursor_execute", capture)


# --- generation + count + rows in ONE repeatable-read transaction -------------


def test_r04_rr_snapshot_count_rows_cannot_tear(api, pg_base, session) -> None:
    engine = session.get_bind()
    _add_obs(session, pg_base, date(2022, 1, 1), "2.2", date(2024, 1, 25))
    _add_obs(session, pg_base, date(2021, 1, 1), "2.1", date(2024, 1, 25))
    session.commit()  # 3 observations total
    rev0 = api.get("/dataset-revision").json()["revision"]
    state = {"fired": False}
    writer: dict = {}

    def pause(conn, cursor, statement, parameters, context, executemany):
        low = statement.lower().lstrip()
        if (
            state["fired"]
            or not low.startswith("select")
            or "normalized_observations" not in low
        ):
            return
        state["fired"] = True  # re-entry is a no-op; removal happens in finally

        def do_write():
            # A SEPARATE engine/connection: an independent writer process
            # analogue committing BETWEEN the reader's count and rows.
            writer_engine = create_engine(engine.url)
            s2 = sessionmaker(bind=writer_engine, autoflush=False)()
            try:
                s2.add(
                    NormalizedObservation(
                        indicator_id="gdp_real_growth",
                        country_iso3="USA",
                        period=date(2024, 1, 1),
                        value=Decimal("9.9"),
                        unit="percent_per_year",
                        frequency="annual",
                        seasonal_adjustment="varies",
                        source_id=pg_base.source_id,
                        release_time=datetime(2024, 6, 15, 13, 30, tzinfo=UTC),
                        retrieval_time=datetime(2024, 6, 15, 14, 0, tzinfo=UTC),
                        vintage=date(2024, 6, 15),
                        evidence_label="synthetic",
                        quality_grade="official",
                    )
                )
                s2.commit()
                writer["ok"] = True
            except BaseException as exc:  # noqa: BLE001
                writer["error"] = repr(exc)
            finally:
                s2.close()
                writer_engine.dispose()

        t = threading.Thread(target=do_write)
        t.start()
        t.join(timeout=30)
        writer["joined"] = not t.is_alive()

    event.listen(engine, "before_cursor_execute", pause)
    try:
        r = api.get("/observations?limit=500")
    finally:
        event.remove(engine, "before_cursor_execute", pause)
    assert state["fired"], "pause hook never triggered (no data SELECT observed)"
    assert writer.get("joined") and writer.get("ok"), f"writer failed: {writer!r}"
    assert r.status_code == 200
    body = r.json()
    # The committed mid-request write is INVISIBLE to this request: count and
    # rows come from ONE snapshot, and the revision was read in that snapshot.
    assert int(r.headers["X-Total-Count"]) == len(body) == 3
    assert all(row["period"] != "2024-01-01" for row in body)
    assert r.headers["X-Dataset-Revision"] == rev0
    # The write really committed mid-request: a FRESH request sees it.
    r2 = api.get("/observations?limit=500")
    assert int(r2.headers["X-Total-Count"]) == len(r2.json()) == 4
    assert r2.headers["X-Dataset-Revision"] != rev0


# --- real-PG client integration: swap between pages, convergence --------------


class _RecordingBridge(httpx.BaseTransport):
    """Sync transport routing into the in-process TestClient (zero egress)."""

    def __init__(self, tc: TestClient, after_first=None) -> None:
        self._tc = tc
        self._after_first = after_first
        self._fired = False
        self.calls: list[tuple[httpx.Request, httpx.Response]] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        response = self._tc.send(request)
        self.calls.append((request, response))
        if (
            not self._fired
            and self._after_first is not None
            and request.url.path == "/observations"
        ):
            self._fired = True
            self._after_first()
        return response


@pytest.fixture()
def real_client(api):
    _need(_CLIENT_REV, "client list-method revision keyword (Agent A)")
    bridge = _RecordingBridge(api)
    client = QueryServiceClient("http://test", transport=bridge, page_size=2)
    return SimpleNamespace(client=client, bridge=bridge)


def _swap_commit(session, pg_base) -> None:
    """Same-count content swap: delete the oldest row, insert a new one."""
    session.execute(
        text(
            "DELETE FROM normalized_observations "
            "WHERE indicator_id = 'gdp_real_growth' AND period = DATE '2021-01-01'"
        )
    )
    _add_obs(session, pg_base, date(2024, 1, 1), "9.9", date(2024, 6, 15))
    session.commit()


def test_r04_real_pg_mid_read_swap_pinned_409(
    api, pg_base, session, real_client
) -> None:
    _need(
        DatasetRevisionConflict is not None, "client.DatasetRevisionConflict (Agent A)"
    )
    _add_obs(session, pg_base, date(2022, 1, 1), "2.2", date(2024, 1, 25))
    _add_obs(session, pg_base, date(2021, 1, 1), "2.1", date(2024, 1, 25))
    session.commit()  # 3 rows -> two pages at page_size 2
    rev0 = api.get("/dataset-revision").json()["revision"]
    real_client.bridge._after_first = lambda: _swap_commit(session, pg_base)
    with pytest.raises(DatasetRevisionConflict):
        real_client.client.observations(
            indicator_id="gdp_real_growth", country_iso3="USA", revision=rev0
        )
    obs_calls = [
        (req, resp)
        for req, resp in real_client.bridge.calls
        if req.url.path == "/observations"
    ]
    assert len(obs_calls) == 2  # page one + the 409 page; never retried
    # The swap kept the count identical (one delete + one insert): page one
    # announced 3 and the post-swap dataset still has 3 rows, so X-Total-Count
    # alone could never catch this. The 409 page carries NO count (rejected
    # BEFORE any count query).
    assert obs_calls[0][1].status_code == 200
    assert obs_calls[0][1].headers["X-Total-Count"] == "3"
    assert obs_calls[1][1].status_code == 409
    assert "X-Total-Count" not in obs_calls[1][1].headers
    assert (
        session.execute(
            text("SELECT count(*) FROM normalized_observations")
        ).scalar_one()
        == 3
    )
    assert all(
        req.headers.get("X-Dataset-Revision-Pin") == rev0 for req, _ in obs_calls
    )


def test_r04_real_pg_two_clients_fail_loudly_then_converge(
    api, pg_base, session, real_client
) -> None:
    _need(
        DatasetRevisionConflict is not None, "client.DatasetRevisionConflict (Agent A)"
    )
    _need(_CLIENT_NEW_METHODS, "client.dataset_revision()/diagnostics() (Agent A)")
    _add_obs(session, pg_base, date(2022, 1, 1), "2.2", date(2024, 1, 25))
    _add_obs(session, pg_base, date(2021, 1, 1), "2.1", date(2024, 1, 25))
    session.commit()
    client1 = real_client.client
    bridge2 = _RecordingBridge(api)
    client2 = QueryServiceClient("http://test", transport=bridge2, page_size=2)
    rev0 = api.get("/dataset-revision").json()["revision"]
    r1 = client1.observations(
        indicator_id="gdp_real_growth", country_iso3="USA", revision=rev0
    )
    r2 = client2.observations(
        indicator_id="gdp_real_growth", country_iso3="USA", revision=rev0
    )
    assert r1 == r2 and len(r1) == 3
    _swap_commit(session, pg_base)  # refresh between exports
    for c in (client1, client2):
        with pytest.raises(DatasetRevisionConflict):
            c.observations(
                indicator_id="gdp_real_growth", country_iso3="USA", revision=rev0
            )
    new_rev = client1.dataset_revision()["revision"]
    assert new_rev != rev0
    r1b = client1.observations(
        indicator_id="gdp_real_growth", country_iso3="USA", revision=new_rev
    )
    r2b = client2.observations(
        indicator_id="gdp_real_growth", country_iso3="USA", revision=new_rev
    )
    assert r1b == r2b  # both converge on the SAME pure new-generation batch
    periods = {row["period"] for row in r1b}
    assert periods == {"2022-01-01", "2023-01-01", "2024-01-01"}
    assert "2021-01-01" not in periods  # no old/new mixture


def test_r04_real_pg_no_pin_drift_still_rejects(
    api, pg_base, session, real_client
) -> None:
    _add_obs(session, pg_base, date(2022, 1, 1), "2.2", date(2024, 1, 25))
    _add_obs(session, pg_base, date(2021, 1, 1), "2.1", date(2024, 1, 25))
    session.commit()
    real_client.bridge._after_first = lambda: _swap_commit(session, pg_base)
    with pytest.raises(QueryServiceError):
        real_client.client.observations(
            indicator_id="gdp_real_growth", country_iso3="USA"
        )
    obs_calls = [
        (req, resp)
        for req, resp in real_client.bridge.calls
        if req.url.path == "/observations"
    ]
    assert len(obs_calls) == 2
    assert all(resp.headers["X-Total-Count"] == "3" for _, resp in obs_calls)
    revs = [resp.headers["X-Dataset-Revision"] for _, resp in obs_calls]
    assert revs[0] != revs[1]  # the drift the R02 check rejected
    assert all("X-Dataset-Revision-Pin" not in req.headers for req, _ in obs_calls)


def test_r051_revision_mismatch_does_not_poison_cache(cache_spy):
    url = "http://test"
    cache_spy["response_revision"] = "ns-synthetic:2"
    with pytest.raises(DatasetRevisionConflict):
        fetch_mod.fetch_countries(url, revision="ns-synthetic:1")
    del cache_spy["response_revision"]
    assert fetch_mod.fetch_countries(url, revision="ns-synthetic:1") == [_country(0)]
    assert cache_spy["calls"] == 2


def test_r051_dashboard_never_downgrades_on_outage_or_lost_capability(monkeypatch):
    from streamlit.testing.v1 import AppTest

    import macropulse.cloud_runtime as runtime
    from macropulse.views import client as client_mod

    calls = []
    status = 503

    def handler(request):
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok", "data_mode": "database"})
        if request.url.path == "/dataset-revision":
            return httpx.Response(
                status, json={"revision": "s:1", "namespace": "s", "generation": 1}
            )
        calls.append(request.headers.get("X-Dataset-Revision-Pin"))
        return httpx.Response(
            200, json=[], headers={"X-Dataset-Revision": "s:1", "X-Total-Count": "0"}
        )

    class Offline(QueryServiceClient):
        def __init__(self, base_url):
            super().__init__(base_url, transport=httpx.MockTransport(handler))

    monkeypatch.setattr(runtime, "boot", lambda: True)
    monkeypatch.setenv("MACROPULSE_API_URL", "http://test-r051")
    monkeypatch.setattr(client_mod, "QueryServiceClient", Offline)
    monkeypatch.setattr(fetch_mod, "QueryServiceClient", Offline)
    st.cache_data.clear()
    try:
        app = AppTest.from_file("../app/dashboard.py", default_timeout=10).run()
        assert not app.exception and app.error and calls == []
        status = 200
        app.button(key="retry-revision").click().run()
        assert not app.exception and calls == ["s:1", "s:1"]
        status = 404
        app.run()
        assert not app.exception and app.button(key="retry-revision")
        assert calls == ["s:1", "s:1"]
    finally:
        st.cache_data.clear()
