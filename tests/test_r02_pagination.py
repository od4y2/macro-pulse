"""R02 · Data Integrity and Pagination — independent adversarial regression (Agent B).

Black-box from the FROZEN R02 interface contract (evidence/R02/contract.md) ONLY;
Agent A's client.py implementation was never read. Every fixture here is SYNTHETIC
and ISOLATED: served exclusively through ``httpx.MockTransport`` (no live service,
no network, no database, no paid/provider call) and never written to any governed
store. Observation-shaped rows carry ``evidence_label="synthetic"``.

The suite pins the completeness guarantee: ``_get_all`` (exercised only through the
four public methods) returns a COMPLETE VERIFIED list or raises ``QueryServiceError``
— never a silent partial (audit A1), never a failure sentinel. Identity tuples,
total-count protocol, collision rejection, dataset-revision reader and the protected
legacy tolerances follow contract §2/§3/§7.

These strict-behavior tests are EXPECTED to be red against the legacy client (the
negatives-first proof of A1); main re-runs the authoritative focused suite after
integration. Assertions are never weakened to force green.
"""

from __future__ import annotations

import httpx
import pytest

from macropulse.views.client import (
    LegacyRevisionUnavailable,
    QueryServiceClient,
    QueryServiceError,
)

# --- synthetic identity-bearing row factories (contract §2) --------------------
#
# Each factory yields a dict whose identity tuple is unique per index ``i`` so a
# clean multi-page read has no accidental collisions. ``**over`` lets a test force
# a SAME-identity / CHANGED-payload duplicate for the collision tests.


def _iso3(i: int) -> str:
    """A synthetic 3-letter code (base-26), distinct for i < 17576."""
    return chr(65 + i // 676 % 26) + chr(65 + i // 26 % 26) + chr(65 + i % 26)


def _country_row(i: int, **over: object) -> dict:
    row = {"iso3": _iso3(i), "name": f"Synthetic Country {i}", "rationale": "synthetic"}
    row.update(over)
    return row


def _indicator_row(i: int, **over: object) -> dict:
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


def _observation_row(i: int, **over: object) -> dict:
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


def _metric_row(i: int, **over: object) -> dict:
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
    "countries": _country_row,
    "indicators": _indicator_row,
    "observations": _observation_row,
    "metrics": _metric_row,
}
# A non-identity field changed while the identity tuple stays identical.
_DUP_OVERRIDE = {
    "countries": {"name": "CHANGED PAYLOAD"},
    "indicators": {"name": "CHANGED PAYLOAD"},
    "observations": {"value": 999.0},
    "metrics": {"value": 999.0},
}
_ROUTES = ["countries", "indicators", "observations", "metrics"]


def _observation_identity(row: dict) -> tuple:
    src = row["source"]
    return (
        row["indicator_id"],
        row["country_iso3"],
        row["period"],
        row["vintage"],
        src["system"],
        src["code"],
        src["role"],
    )


# --- transport helpers ---------------------------------------------------------


def _page(rows: list, total: int) -> httpx.Response:
    response = httpx.Response(200, json=rows)
    response.headers["X-Total-Count"] = str(total)
    return response


def _client(handler, page_size: int = 500) -> QueryServiceClient:
    return QueryServiceClient(
        "http://test", transport=httpx.MockTransport(handler), page_size=page_size
    )


def _read(route: str, client: QueryServiceClient) -> list:
    return {
        "countries": client.countries,
        "indicators": client.indicators,
        "observations": client.observations,
        "metrics": client.metrics,
    }[route]()


def _serve(
    rows: list,
    *,
    total: object = None,
    page_size: int = 500,
    totals: list | None = None,
    omit_total: tuple = (),
    revision: str | None = None,
    revisions: list | None = None,
    payload=None,
    raw=None,
):
    """Return ``(handler, calls)`` slicing ``rows`` by offset/limit.

    ``total`` pins one announced count; ``totals`` gives per-page counts (drift);
    ``omit_total`` drops the header on those page indices; ``revision`` pins a
    constant X-Dataset-Revision, ``revisions`` a per-page value (None = absent);
    ``payload``/``raw`` override the body for malformed-body tests. ``calls``
    records every real handler invocation so fetch counts are observable.
    """
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        offset = int(request.url.params.get("offset", "0"))
        limit = int(request.url.params.get("limit", str(page_size)))
        idx = len(calls)
        calls.append(request)
        page = rows[offset : offset + limit]
        if raw is not None:
            return raw(idx, page, request)
        body = payload(idx, page) if payload is not None else page
        response = httpx.Response(200, json=body)
        if idx not in omit_total:
            if totals is not None:
                announced = totals[idx] if idx < len(totals) else totals[-1]
            elif total is not None:
                announced = total
            else:
                announced = len(rows)
            response.headers["X-Total-Count"] = str(announced)
        if revisions is not None:
            if idx < len(revisions) and revisions[idx] is not None:
                response.headers["X-Dataset-Revision"] = str(revisions[idx])
        elif revision is not None:
            response.headers["X-Dataset-Revision"] = str(revision)
        return response

    return handler, calls


def _bad_json(idx: int, page: list, request: httpx.Request) -> httpx.Response:
    response = httpx.Response(
        200, text="{not valid json", headers={"content-type": "application/json"}
    )
    response.headers["X-Total-Count"] = "1"
    return response


# --- A1 truncation: 100 rows announced 101, next page empty → raise ------------


@pytest.mark.parametrize("route", _ROUTES)
def test_r02_a1_truncation_100_announced_101_raises(route: str) -> None:
    # The audit A1 bug: the legacy loop breaks on the empty page BEFORE consulting
    # the announced total and silently returns a 100-row partial. The contract
    # requires a raise (early empty while offset < expected_total). pytest.raises
    # IS the "no partial list returned" assertion: a returned 100-row list would
    # fail with DID NOT RAISE.
    rows = [_ROW[route](i) for i in range(100)]
    handler, _calls = _serve(rows, total=101, page_size=50)
    client = _client(handler, page_size=50)
    with pytest.raises(QueryServiceError):
        _read(route, client)


# --- total-count protocol violations ------------------------------------------


def test_r02_negative_total_count_raises() -> None:
    handler, _calls = _serve([_country_row(0)], total=-1)
    with pytest.raises(QueryServiceError):
        _client(handler).countries()


def test_r02_changed_total_count_across_pages_drift_raises() -> None:
    # Page one pins expected_total=4; page two announces 3 → count drift → raise.
    rows = [_country_row(i) for i in range(4)]
    handler, _calls = _serve(rows, totals=[4, 3], page_size=2)
    with pytest.raises(QueryServiceError):
        _client(handler, page_size=2).countries()


@pytest.mark.parametrize("route", _ROUTES)
def test_r02_missing_total_on_nonempty_first_page_raises(route: str) -> None:
    # First-party routes FAIL CLOSED: a nonempty first page with no X-Total-Count
    # cannot be verified complete → raise (distinct from the isolated headerless
    # EMPTY legacy case below).
    rows = [_ROW[route](i) for i in range(2)]
    handler, _calls = _serve(rows, page_size=500, omit_total=(0,))
    with pytest.raises(QueryServiceError):
        _read(route, _client(handler))


@pytest.mark.parametrize("bad", ["abc", "12.5", "1 2"])
def test_r02_malformed_total_count_raises(bad: str) -> None:
    # Exactly ONE nonnegative integer must parse; non-numeric / non-integer /
    # multi-value headers are malformed → raise.
    handler, _calls = _serve([_country_row(0)], total=bad)
    with pytest.raises(QueryServiceError):
        _client(handler).countries()


# --- identity collision rejection (whole accumulator discarded) ---------------


@pytest.mark.parametrize("route", _ROUTES)
def test_r02_duplicate_identity_within_page_raises(route: str) -> None:
    base = _ROW[route](0)
    dup = _ROW[route](0, **_DUP_OVERRIDE[route])  # same identity, changed payload
    other = _ROW[route](1)
    handler, _calls = _serve([base, dup, other], total=3, page_size=3)
    with pytest.raises(QueryServiceError):
        _read(route, _client(handler, page_size=3))


@pytest.mark.parametrize("route", _ROUTES)
def test_r02_duplicate_identity_across_pages_discards_accumulator(route: str) -> None:
    # Page one accumulates two clean rows; page two repeats page-one's identity
    # with a CHANGED non-identity value. The collision must raise and discard the
    # WHOLE accumulator (the two already-collected rows are not returned).
    base = _ROW[route](0)
    other = _ROW[route](1)
    dup = _ROW[route](0, **_DUP_OVERRIDE[route])
    handler, _calls = _serve([base, other, dup], total=3, page_size=2)
    with pytest.raises(QueryServiceError):
        _read(route, _client(handler, page_size=2))


# --- malformed body ------------------------------------------------------------


@pytest.mark.parametrize("kind", ["dict", "scalar", "decode"])
def test_r02_malformed_body_raises(kind: str) -> None:
    rows = [_country_row(0)]
    if kind == "dict":
        handler, _calls = _serve(rows, total=1, payload=lambda i, p: {"detail": "nope"})
    elif kind == "scalar":
        handler, _calls = _serve(rows, total=1, payload=lambda i, p: 42)
    else:
        handler, _calls = _serve(rows, total=1, raw=_bad_json)
    with pytest.raises(QueryServiceError):
        _client(handler).countries()


# --- overflow / oversized / nonprogress ---------------------------------------


def test_r02_overrun_more_rows_than_announced_raises() -> None:
    rows = [_country_row(i) for i in range(3)]
    handler, _calls = _serve(rows, total=2, page_size=500)
    with pytest.raises(QueryServiceError, match="more rows"):
        _client(handler).countries()


def test_r02_oversized_page_larger_than_page_size_raises() -> None:
    # Handler ignores limit and serves 3 rows while page_size=2 (total=3, so this
    # is the oversized-page violation, not a more-rows overflow).
    def handler(request: httpx.Request) -> httpx.Response:
        return _page([_country_row(i) for i in range(3)], 3)

    with pytest.raises(QueryServiceError):
        _client(handler, page_size=2).countries()


def test_r02_early_empty_before_total_nonprogress_raises() -> None:
    # Compact A1 shape: announce 5, serve only 2, then an empty page while
    # offset(2) < expected_total(5) → raise, never a short list.
    rows = [_country_row(i) for i in range(2)]
    handler, _calls = _serve(rows, total=5, page_size=2)
    with pytest.raises(QueryServiceError):
        _client(handler, page_size=2).countries()


# --- success shapes: exact multiple / short continuation / empty --------------


def test_r02_exact_multiple_no_extra_fetch_beyond_total() -> None:
    # total 1000, page_size 500 → exactly 2 full pages and NO extra empty fetch
    # beyond the total. The handler call count proves the loop stops at the total
    # (the legacy break-on-empty loop would make a third, empty request).
    rows = [_country_row(i) for i in range(1000)]
    handler, calls = _serve(rows, total=1000, page_size=500)
    result = _client(handler, page_size=500).countries()
    assert len(result) == 1000
    assert result == rows
    assert len(calls) == 2


def test_r02_short_continuation_last_page_shorter_succeeds() -> None:
    # total 5, page_size 2 → pages of 2, 2, 1; the short last page completes the
    # read exactly at the total with no extra fetch.
    rows = [_country_row(i) for i in range(5)]
    handler, calls = _serve(rows, total=5, page_size=2)
    result = _client(handler, page_size=2).countries()
    assert result == rows
    assert len(result) == 5
    assert len(calls) == 3


@pytest.mark.parametrize("route", _ROUTES)
def test_r02_empty_dataset_total_zero_succeeds(route: str) -> None:
    # A legitimate empty (total 0, empty first page, header present) returns []
    # and is distinct from a failed retrieval (which raises).
    handler, calls = _serve([], total=0, page_size=500)
    result = _read(route, _client(handler))
    assert result == []
    assert len(calls) == 1


# --- X-Dataset-Revision reader (reserved for R04; reader only in R02) ----------


def test_r02_revision_pinned_and_consistent_succeeds() -> None:
    rows = [_country_row(i) for i in range(4)]
    handler, _calls = _serve(rows, total=4, page_size=2, revision="rev-1")
    result = _client(handler, page_size=2).countries()
    assert result == rows


def test_r02_revision_change_on_later_page_raises() -> None:
    rows = [_country_row(i) for i in range(4)]
    handler, _calls = _serve(rows, total=4, page_size=2, revisions=["rev-1", "rev-2"])
    with pytest.raises(QueryServiceError):
        _client(handler, page_size=2).countries()


def test_r02_revision_disappearance_on_later_page_raises() -> None:
    rows = [_country_row(i) for i in range(4)]
    handler, _calls = _serve(rows, total=4, page_size=2, revisions=["rev-1", None])
    with pytest.raises(QueryServiceError):
        _client(handler, page_size=2).countries()


def test_r02_revision_absent_page_one_appears_later_raises() -> None:
    # No pin on page one (R02 routes emit none); a later appearance is an
    # inconsistency and must be rejected.
    rows = [_country_row(i) for i in range(4)]
    handler, _calls = _serve(rows, total=4, page_size=2, revisions=[None, "rev-1"])
    with pytest.raises(QueryServiceError):
        _client(handler, page_size=2).countries()


def test_r02_revision_absent_throughout_succeeds_no_pin() -> None:
    rows = [_country_row(i) for i in range(4)]
    handler, _calls = _serve(rows, total=4, page_size=2, revisions=[None, None])
    result = _client(handler, page_size=2).countries()
    assert result == rows


# --- failure followed by healthy retry (real fetch count observable) ----------


def test_r02_failed_read_then_healthy_retry_succeeds_counts_fetches() -> None:
    # First read truncates (announce 3, serve 2 then empty) → raise. A fresh read
    # against a now-healthy service must succeed; counting handler invocations
    # proves the failed read did not poison/cached-sentinel the later good read.
    state = {"fail": True}
    calls: list[httpx.Request] = []
    good = [_country_row(i) for i in range(3)]
    bad = good[:2]

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        offset = int(request.url.params.get("offset", "0"))
        limit = int(request.url.params.get("limit", "2"))
        rows = bad if state["fail"] else good
        return _page(rows[offset : offset + limit], 3)

    client = _client(handler, page_size=2)
    with pytest.raises(QueryServiceError):
        client.countries()
    failed_calls = len(calls)
    assert failed_calls == 2  # page one (2 rows) + empty page two → early empty

    state["fail"] = False
    result = client.countries()
    assert result == good
    assert len(calls) == failed_calls + 2  # two REAL fetches on the healthy retry


# --- row count vs independently enumerated fixture keys -----------------------


def test_r02_observation_row_count_matches_enumerated_keys() -> None:
    # Build the expected identity key set MYSELF from the fixture construction,
    # then assert the paginated result carries exactly those keys (no loss/dup).
    fixture = [_observation_row(i) for i in range(7)]
    expected_keys = {_observation_identity(r) for r in fixture}
    assert len(expected_keys) == 7  # identities are distinct by construction
    handler, calls = _serve(fixture, total=7, page_size=3)
    result = _client(handler, page_size=3).observations()
    actual_keys = {_observation_identity(r) for r in result}
    assert len(result) == 7
    assert actual_keys == expected_keys
    assert len(calls) == 3  # 3 + 3 + 1, no extra fetch


# --- economic correctness: nulls + source identities survive every page -------


def test_r02_multipage_observations_preserve_nulls_and_source_identities() -> None:
    # value=None + missing_reason, nested source.system/code/role, vintage and
    # period (ISO strings) must survive EVERY page unchanged; nulls are never
    # zero-filled. Nulls land on all three pages (indices 1, 3, 5).
    fixture = [
        _observation_row(0, period="2023-01-01", value=1.5, vintage="2024-01-25"),
        _observation_row(
            1,
            period="2023-02-01",
            value=None,
            missing_reason="wb_missing_value",
            vintage="2024-01-25",
        ),
        _observation_row(
            2,
            period="2023-03-01",
            value=2.5,
            vintage="2024-06-15",
            source={
                "system": "imf",
                "code": "IFS.GDP",
                "role": "primary",
                "verified": "confirmed",
                "coverage": "synthetic",
            },
        ),
        _observation_row(
            3,
            period="2023-04-01",
            value=None,
            missing_reason="series_gap",
            vintage="2024-06-15",
            source={
                "system": "imf",
                "code": "IFS.GDP",
                "role": "secondary",
                "verified": "confirmed",
                "coverage": "synthetic",
            },
        ),
        _observation_row(
            4,
            period="2023-05-01",
            value=3.5,
            vintage="2024-09-01",
            source={
                "system": "oecd",
                "code": "MEI.GDP",
                "role": "primary",
                "verified": "confirmed",
                "coverage": "synthetic",
            },
        ),
        _observation_row(
            5,
            period="2023-06-01",
            value=None,
            missing_reason="not_observed_at_period",
            vintage="2024-09-01",
            source={
                "system": "oecd",
                "code": "MEI.GDP",
                "role": "primary",
                "verified": "confirmed",
                "coverage": "synthetic",
            },
        ),
    ]
    handler, calls = _serve(fixture, total=6, page_size=2)
    result = _client(handler, page_size=2).observations()
    assert result == fixture  # full deep equality across every page
    assert [r["value"] for r in result] == [1.5, None, 2.5, None, 3.5, None]
    assert [r["missing_reason"] for r in result] == [
        None,
        "wb_missing_value",
        None,
        "series_gap",
        None,
        "not_observed_at_period",
    ]
    assert all(r["evidence_label"] == "synthetic" for r in result)
    assert len(calls) == 3


# --- protected-behavior compatibility (must stay green) -----------------------


def test_r02_protected_string_rows_paginate_to_total() -> None:
    # Best-effort tolerance (§3.3): non-dict rows accumulate, not collision-checked.
    served = ["a", "b", "c"]

    def handler(request: httpx.Request) -> httpx.Response:
        offset = int(request.url.params.get("offset", "0"))
        limit = int(request.url.params.get("limit", "2"))
        assert limit == 2
        return _page(served[offset : offset + limit], 3)

    assert _client(handler, page_size=2).countries() == ["a", "b", "c"]


def test_r02_protected_headerless_empty_first_page_returns_empty() -> None:
    # Isolated unverified legacy case: EMPTY first page, no header → [].
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[])

    assert _client(handler).countries() == []


def test_r02_protected_dicts_without_identity_overflow_more_rows() -> None:
    # Dicts lacking identity keys overflow → "more rows" (NOT a malformed-row error).
    def handler(request: httpx.Request) -> httpx.Response:
        return _page([{"a": 1}, {"b": 2}, {"c": 3}], 2)

    with pytest.raises(QueryServiceError, match="more rows"):
        _client(handler).countries()


@pytest.mark.parametrize("revision", [None, "", "B", "A,B"])
def test_r051_strict_pin_on_empty_first_page(revision):
    handler, calls = _serve([], total=0, page_size=2, revision=revision)
    with pytest.raises(QueryServiceError):
        _client(handler).countries(revision="A")
    assert len(calls) == 1


@pytest.mark.parametrize(
    "route,row",
    [
        ("countries", 17),
        ("indicators", {"indicator_id": []}),
        ("metrics", _metric_row(0, period="invalid")),
        ("observations", _observation_row(0, source={"system": "fred", "code": "a"})),
        ("countries", {}),
    ],
)
def test_r051_incomplete_identity(route, row):
    handler, _ = _serve([row], total=1, page_size=2, revision="A")
    with pytest.raises(QueryServiceError, match="identity"):
        getattr(_client(handler), route)(revision="A")


def test_r051_empty_dataset_requires_count():
    handler, _ = _serve([], total=0, page_size=2, revision="A", omit_total={0})
    with pytest.raises(QueryServiceError):
        _client(handler).countries(revision="A")
    handler, _ = _serve([], total=0, page_size=2, revision="A")
    assert _client(handler).countries(revision="A") == []


@pytest.mark.parametrize(
    "failure",
    [
        "timeout",
        503,
        {},
        [],
        {"revision": ""},
        {"namespace": "n", "generation": 1, "revision": "n:2"},
    ],
)
def test_r051_revision_recovery(failure):
    healthy = False

    def handler(request):
        if healthy:
            return httpx.Response(
                200, json={"namespace": "n", "generation": 1, "revision": "n:1"}
            )
        if failure == "timeout":
            raise httpx.ReadTimeout("offline")
        if failure == 503:
            return httpx.Response(503)
        return httpx.Response(200, json=failure)

    client = _client(handler)
    with pytest.raises(QueryServiceError) as err:
        client.dataset_revision()
    assert not isinstance(err.value, LegacyRevisionUnavailable)
    healthy = True
    assert client.dataset_revision()["revision"] == "n:1"


def test_r051_legacy_route_is_distinct(monkeypatch):
    monkeypatch.delenv("MACROPULSE_ALLOW_LEGACY_API", raising=False)
    assert not QueryServiceClient().legacy_allowed
    client = _client(lambda request: httpx.Response(404))
    assert client.legacy_allowed
    with pytest.raises(LegacyRevisionUnavailable):
        client.dataset_revision()
