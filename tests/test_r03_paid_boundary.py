"""R03 paid-boundary adversarial regression tests (Agent B, black-box).

Spec source: evidence/R03/contract.md (frozen) sections 5-9. These tests are
the negatives-first spec the guard/ledger/api implementation must satisfy:
deny-by-default paid policy, durable PostgreSQL reservation (advisory xact
locks + UNIQUE(principal, idempotency_key)), transactional daily caps,
finalize-once, hold-for-reconcile on unknown timeouts, idempotent replay,
and the S2 sanitization boundary (stable error code + correlation ID only).

Safety invariants enforced here:
- ZERO real paid egress: an autouse fixture turns any real httpx transport
  attempt into an AssertionError; every provider call goes through
  httpx.MockTransport and is counted at the transport boundary.
- ZERO real credentials: all keys/URLs are fictional markers; the LLM_* and
  MACROPULSE_PAID_* environment is cleared autouse and re-set per test.
- DB-backed tests use the guarded disposable ``session`` fixture; concurrency
  races open extra sessions on ``session.get_bind()`` (real PostgreSQL).

Fixture conventions: observation fixtures follow the protected
test_api_briefing ``seeded_real`` style - real-labeled TEST FIXTURES (the
facts gate honestly excludes synthetic evidence, so the LLM path needs
validated claims) plus an explicitly ``evidence_label="synthetic"`` row that
is excluded and never stated as observed. All data is fictional, never
observations.

Contract ambiguities resolved (black-box choices, recorded for main):
1. ``finalize(result=...)`` is passed a mapping with keys prose/status/model/
   warning, mirroring the frozen result_* ledger columns; persisted values
   are asserted through the frozen table schema (sqlalchemy text), never a
   hard model-class import.
2. At-quota same-key race losers may surface PaidQuotaError (section 6 check
   order: caps before the unique-key check) OR pending/conflict/replay; the
   pinned invariant is exactly ONE reservation row and ONE egress.
3. Quota/concurrency HTTP status is asserted in {402, 429} - section 7 freezes
   the pair, not the individual mapping.
4. Reservation result fields are verified via the ledger columns and the
   replayed Reservation's id/status, not via unfrozen attribute names.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from macropulse.api.deps import get_session
from macropulse.api.main import create_app
from macropulse.briefing import (
    DETERMINISTIC_MODEL,
    FALLBACK_WARNINGS,
    LLM_PROMPT_VERSION,
    LLM_TIMEOUT_MAX,
    LLM_TIMEOUT_MIN,
    LLM_TIMEOUT_SECONDS,
    HttpLlmSource,
    LLMConfigError,
    LLMResponseError,
    LLMSettings,
    LLMTransportError,
    generate_briefing,
)
from macropulse.briefing.guard import (
    Ledger,
    PaidBoundaryError,
    PaidConcurrencyError,
    PaidConflictError,
    PaidDisabledError,
    PaidPendingError,
    PaidPolicy,
    PaidPolicyError,
    PaidQuotaError,
    Reservation,
    canonical_digest,
)
from macropulse.db.models import Country, NormalizedObservation
from macropulse.ops.logging_setup import log_event, setup_logging
from macropulse.views.briefing_view import briefing_preview
from macropulse.views.client import (
    BRIEFING_TIMEOUT,
    QueryServiceClient,
    QueryServiceError,
)
from macropulse.views.fetch import DATA_VERSION

# --- fictional secret markers (never real credentials) -------------------------

KEY_MARKER = "sk-MARKER-DO-NOT-LEAK"
BEARER_MARKER = "Bearer MARKER-DO-NOT-LEAK"
URL_MARKER = "https://user:MARKER@host.example.test/v1"
MARKERS = (KEY_MARKER, BEARER_MARKER, URL_MARKER)

MODEL = "r03-approved-model"
PRINCIPAL = "r03-server-principal"
CORR_RE = re.compile(r"corr=[0-9a-f]{32}")

# llm-v3 draft shape that survives every prose gate (protected convention).
CLEAN_PROSE_USA = (
    "## Overview\n"
    "Real GDP growth for USA was 2.9 percent_per_year in 2025-01-01, "
    "up from 2.8 in 2024-01-01.\n"
    "\n"
    "## Statements\n"
    "- **Real GDP growth [gdp_real_growth]**: 2.9 percent_per_year in "
    "2025-01-01, up from 2.8 in 2024-01-01 (world_bank NY.GDP.MKTP.KD.ZG)."
)


def _assert_clean(blob: str) -> None:
    """No fictional marker (even partial) may appear in an external surface."""
    assert "MARKER" not in blob
    for marker in MARKERS:
        assert marker not in blob


# --- autouse safety fixtures ----------------------------------------------------


@pytest.fixture(autouse=True)
def _forbid_real_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Any REAL httpx transport attempt fails loudly; MockTransport still works."""

    def _blocked(*args: object, **kwargs: object) -> None:
        raise AssertionError("R03: real network egress is forbidden in tests")

    async def _blocked_async(*args: object, **kwargs: object) -> None:
        raise AssertionError("R03: real network egress is forbidden in tests")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", _blocked)
    monkeypatch.setattr(
        httpx.AsyncHTTPTransport, "handle_async_request", _blocked_async
    )


@pytest.fixture(autouse=True)
def _isolate_server_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Clear LLM_* / MACROPULSE_PAID_* so real config is never read."""
    for name in (
        "LLM_PROVIDER",
        "LLM_BASE_URL",
        "LLM_MODEL",
        "LLM_API_KEY",
        "LLM_EXTRA_BODY",
        "LLM_TIMEOUT_SECONDS",
        "MACROPULSE_PAID_ENABLED",
        "MACROPULSE_PAID_PRINCIPAL",
        "MACROPULSE_PAID_MAX_CONCURRENT",
        "MACROPULSE_PAID_DAILY_CAP_MINOR",
        "MACROPULSE_PAID_PRINCIPAL_DAILY_CAP_MINOR",
        "MACROPULSE_PAID_APPROVED_POLICIES",
    ):
        monkeypatch.delenv(name, raising=False)


# --- helpers ---------------------------------------------------------------------


def _settings(monkeypatch: pytest.MonkeyPatch) -> LLMSettings:
    """A complete fictional LLM_* environment, resolved at call time."""
    monkeypatch.setenv("LLM_PROVIDER", "openai-compatible")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.example.test/v1")
    monkeypatch.setenv("LLM_MODEL", MODEL)
    monkeypatch.setenv("LLM_API_KEY", KEY_MARKER)
    return LLMSettings.from_env()


def _paid_env(monkeypatch: pytest.MonkeyPatch, **overrides: str | None) -> None:
    """Server paid policy env (fictional); None values delete the variable."""
    values: dict[str, str | None] = {
        "MACROPULSE_PAID_ENABLED": "true",
        "MACROPULSE_PAID_PRINCIPAL": PRINCIPAL,
        "MACROPULSE_PAID_MAX_CONCURRENT": "4",
        "MACROPULSE_PAID_DAILY_CAP_MINOR": "1000000",
        "MACROPULSE_PAID_PRINCIPAL_DAILY_CAP_MINOR": "1000000",
        "MACROPULSE_PAID_APPROVED_POLICIES": MODEL,
    }
    values.update(overrides)
    for name, value in values.items():
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    # Fictional LLM config: even an (forbidden) real source resolution never
    # reads developer credentials; the autouse guard blocks any real send.
    monkeypatch.setenv("LLM_PROVIDER", "openai-compatible")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.example.test/v1")
    monkeypatch.setenv("LLM_MODEL", MODEL)
    monkeypatch.setenv("LLM_API_KEY", KEY_MARKER)


def _policy(**overrides: object) -> PaidPolicy:
    """Small deterministic budget: worst_case_cost_minor() == 4."""
    base: dict[str, object] = {
        "enabled": True,
        "principal": PRINCIPAL,
        "max_concurrent": 4,
        "daily_cap_minor": 1000,
        "principal_daily_cap_minor": 1000,
        "input_bound_tokens": 1000,
        "output_bound_tokens": 500,
        "input_price_per_mtok_minor": 2000,
        "output_price_per_mtok_minor": 4000,
        "approved_policies": (MODEL,),
    }
    base.update(overrides)
    return PaidPolicy(**base)  # type: ignore[arg-type]


def _new_factory(session):
    return sessionmaker(
        bind=session.get_bind(), autoflush=False, expire_on_commit=False
    )


def _ledger(session) -> Ledger:
    return Ledger(_new_factory(session))


def _reserve(
    ledger: Ledger,
    policy: PaidPolicy,
    *,
    key: str,
    digest: str | None = None,
    principal: str | None = None,
    model: str = MODEL,
    evidence: str = DATA_VERSION,
    country: str = "USA",
) -> Reservation:
    return ledger.reserve(
        policy,
        principal=policy.principal if principal is None else principal,
        idempotency_key=key,
        digest=(
            canonical_digest(country, evidence, model) if digest is None else digest
        ),
        country_iso3=country,
        evidence_version=evidence
        if len(evidence) <= 32
        else hashlib.sha256(evidence.encode()).hexdigest()[:32],
        model_policy=model,
        correlation_id=uuid.uuid4().hex,
    )


def _row(session, principal: str, key: str):
    """One ledger row through the FROZEN table schema (no model-class import)."""
    return (
        session.execute(
            text(
                "SELECT status, request_digest, reserved_cost_minor,"
                " actual_cost_minor, result_prose, result_status, result_model,"
                " result_warning, error_code, correlation_id, utc_day,"
                " briefing_run_id, country_iso3, evidence_version, model_policy"
                " FROM briefing_paid_ledger"
                " WHERE principal = :p AND idempotency_key = :k"
            ),
            {"p": principal, "k": key},
        )
        .mappings()
        .one_or_none()
    )


def _count(session, table: str = "briefing_paid_ledger") -> int:
    return session.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()


def _ok_body(content: str) -> dict:
    return {"choices": [{"message": {"role": "assistant", "content": content}}]}


def _echo_handler(captured: list[httpx.Request], *, mode: str):
    """MockTransport handler: counts outbound and echoes fictional markers."""

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        if mode == "http_500":
            return httpx.Response(
                500,
                text=f"upstream echo {KEY_MARKER} {BEARER_MARKER} {URL_MARKER}",
            )
        if mode == "malformed_json":
            return httpx.Response(200, text=f"not json {KEY_MARKER} {URL_MARKER}")
        if mode == "auth_echo":
            return httpx.Response(
                401,
                text=f"denied {request.headers['Authorization']} {URL_MARKER}",
            )
        if mode == "transport":
            raise httpx.ConnectError(
                f"connect to {URL_MARKER} failed: {KEY_MARKER}", request=request
            )
        if mode == "read_timeout":
            raise httpx.ReadTimeout(f"read timed out {KEY_MARKER}", request=request)
        if mode == "lost_response":
            raise httpx.RemoteProtocolError(
                f"peer closed {BEARER_MARKER}", request=request
            )
        return httpx.Response(200, json=_ok_body(CLEAN_PROSE_USA))

    return handler


def _source(monkeypatch, captured, *, mode: str) -> HttpLlmSource:
    return HttpLlmSource(
        _settings(monkeypatch),
        transport=httpx.MockTransport(_echo_handler(captured, mode=mode)),
    )


class FakeSource:
    """Offline stand-in LlmSource (protected test_api_briefing pattern)."""

    def __init__(self, prose: str = CLEAN_PROSE_USA) -> None:
        self._prose = prose
        self.calls = 0

    @property
    def model(self) -> str:
        return "fake-llm"

    @property
    def prompt_version(self) -> str:
        return LLM_PROMPT_VERSION

    def generate(self, prompt: str) -> str:
        self.calls += 1
        return self._prose


def _wire_obs(**overrides: object) -> dict:
    """One observation in the pinned ObservationOut wire shape (USA)."""
    base: dict[str, object] = {
        "indicator_id": "gdp_real_growth",
        "country_iso3": "USA",
        "period": "2025-01-01",
        "value": 2.9,
        "unit": "percent_per_year",
        "frequency": "annual",
        "seasonal_adjustment": "varies",
        "source": {
            "system": "world_bank",
            "code": "NY.GDP.MKTP.KD.ZG",
            "role": "primary",
            "verified": "confirmed",
            "coverage": "test",
        },
        "release_time": "2026-01-25T13:30:00Z",
        "retrieval_time": "2026-01-25T14:00:00Z",
        "vintage": "2026-01-25",
        "evidence_label": "real",
        "quality_grade": "official",
        "missing_reason": None,
    }
    base.update(overrides)
    return base


def _obs(**kwargs: object) -> NormalizedObservation:
    """One real-labeled USA fixture observation (protected seeded_real style)."""
    defaults: dict[str, object] = {
        "indicator_id": "gdp_real_growth",
        "country_iso3": "USA",
        "period": date(2025, 1, 1),
        "value": Decimal("2.9"),
        "unit": "percent_per_year",
        "frequency": "annual",
        "seasonal_adjustment": "varies",
        "release_time": datetime(2026, 1, 25, 13, 30, tzinfo=UTC),
        "retrieval_time": datetime(2026, 1, 25, 14, 0, tzinfo=UTC),
        "vintage": date(2026, 1, 25),
        "evidence_label": "real",
        "quality_grade": "official",
        "missing_reason": None,
    }
    defaults.update(kwargs)
    return NormalizedObservation(**defaults)  # type: ignore[arg-type]


@pytest.fixture()
def briefing_rows(session, seeded):
    """USA with two real fixture vintages + one synthetic row (excluded).

    Also ZAF with no observations (the honest empty scope). Mirrors the
    protected test_api_briefing.seeded_real fixture.
    """
    from macropulse.db.models import DatasetGeneration

    session.add(DatasetGeneration(id=1, generation=7))
    session.add(Country(iso3="ZAF", name="South Africa", rationale="test"))
    rows = [
        _obs(
            period=date(2024, 1, 1),
            value=Decimal("2.8"),
            release_time=datetime(2025, 1, 26, 13, 30, tzinfo=UTC),
            retrieval_time=datetime(2025, 1, 26, 14, 0, tzinfo=UTC),
            vintage=date(2025, 1, 26),
        ),
        _obs(),
        _obs(
            period=date(2023, 1, 1),
            value=Decimal("1.9"),
            release_time=datetime(2024, 1, 25, 13, 30, tzinfo=UTC),
            retrieval_time=datetime(2024, 1, 25, 14, 0, tzinfo=UTC),
            vintage=date(2024, 1, 25),
            evidence_label="synthetic",  # excluded, never stated as observed
        ),
    ]
    for row in rows:
        row.source_id = seeded.id
        session.add(row)
    session.commit()


def _client(session, source_factory=None) -> TestClient:
    app = create_app(
        session_factory=_new_factory(session),
        llm_source_factory=source_factory,
    )

    def _override():
        yield session  # conftest owns closing the shared test session

    app.dependency_overrides[get_session] = _override
    return TestClient(app)


def _race(session, monkeypatch, policy: PaidPolicy, *, key: str, finalize: bool):
    """N workers race the SAME principal+key+digest on real PostgreSQL.

    Each worker builds its OWN Ledger/sessionmaker on the shared engine
    (separate connections -> real advisory xact locks + UNIQUE constraint).
    A worker that obtains a NEW 'reserved' row simulates exactly one
    authorized egress through a counting MockTransport.
    """
    engine = session.get_bind()
    barrier = threading.Barrier(5, timeout=30)
    captured: list[httpx.Request] = []
    source = _source(monkeypatch, captured, mode="ok")
    digest = canonical_digest("USA", DATA_VERSION, MODEL)

    def worker(_i: int):
        barrier.wait()
        ledger = Ledger(
            sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
        )
        try:
            res = ledger.reserve(
                policy,
                principal=PRINCIPAL,
                idempotency_key=key,
                digest=digest,
                country_iso3="USA",
                evidence_version=DATA_VERSION,
                model_policy=MODEL,
                correlation_id=uuid.uuid4().hex,
            )
        except PaidBoundaryError as exc:
            return ("error", exc, None)
        if res.status == "reserved":
            source.generate("the prompt")  # the ONE authorized egress
            if finalize:
                ledger.finalize(
                    res,
                    status="completed",
                    actual_cost_minor=policy.worst_case_cost_minor(),
                    result={
                        "prose": "race prose",
                        "status": "completed",
                        "model": MODEL,
                        "warning": None,
                    },
                )
            return ("new", None, res)
        return ("replay", None, res)

    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(worker, range(5)))
    return results, captured


# --- policy + digest primitives (no DB) -------------------------------------------


def test_paid_policy_from_env_deny_by_default() -> None:
    policy = PaidPolicy.from_env()
    assert policy.enabled is False
    assert policy.principal is None
    assert policy.is_paid_enabled() is False
    assert policy.max_concurrent == 2
    assert policy.daily_cap_minor == 100000
    assert policy.principal_daily_cap_minor == 50000
    assert policy.input_bound_tokens == 20000
    assert policy.output_bound_tokens == 4000
    assert policy.input_price_per_mtok_minor == 3000
    assert policy.output_price_per_mtok_minor == 15000
    assert len(policy.approved_policies) == 0  # unknown policies reject
    assert policy.worst_case_cost_minor() == 120


def test_paid_policy_from_env_resolves_at_call_time(monkeypatch) -> None:
    monkeypatch.setenv("MACROPULSE_PAID_ENABLED", "true")
    monkeypatch.setenv("MACROPULSE_PAID_PRINCIPAL", PRINCIPAL)
    monkeypatch.setenv("MACROPULSE_PAID_MAX_CONCURRENT", "3")
    monkeypatch.setenv("MACROPULSE_PAID_DAILY_CAP_MINOR", "7")
    monkeypatch.setenv("MACROPULSE_PAID_PRINCIPAL_DAILY_CAP_MINOR", "9")
    monkeypatch.setenv("MACROPULSE_PAID_APPROVED_POLICIES", "m1,m2")
    policy = PaidPolicy.from_env()
    assert policy.is_paid_enabled() is True
    assert policy.principal == PRINCIPAL
    assert policy.max_concurrent == 3
    assert policy.daily_cap_minor == 7
    assert policy.principal_daily_cap_minor == 9
    assert "m1" in policy.approved_policies
    assert "m2" in policy.approved_policies
    # enabled but no trusted principal -> still disabled (deny by default)
    monkeypatch.delenv("MACROPULSE_PAID_PRINCIPAL")
    assert PaidPolicy.from_env().is_paid_enabled() is False
    monkeypatch.setenv("MACROPULSE_PAID_PRINCIPAL", PRINCIPAL)
    monkeypatch.setenv("MACROPULSE_PAID_ENABLED", "false")
    assert PaidPolicy.from_env().is_paid_enabled() is False


def test_worst_case_cost_minor_is_integer_ceiling() -> None:
    policy = _policy(
        input_bound_tokens=1500,
        output_bound_tokens=1000,
        input_price_per_mtok_minor=1000,
        output_price_per_mtok_minor=1000,
    )
    cost = policy.worst_case_cost_minor()
    assert cost == 3  # ceil(1.5 + 1.0), integer minor fractions
    assert isinstance(cost, int)
    assert _policy().worst_case_cost_minor() == 4


def test_canonical_digest_stable_and_field_sensitive() -> None:
    digest = canonical_digest("USA", DATA_VERSION, MODEL)
    assert digest == canonical_digest("USA", DATA_VERSION, MODEL)
    assert re.fullmatch(r"[0-9a-f]{64}", digest)  # sha256 hex
    assert digest != canonical_digest("BRA", DATA_VERSION, MODEL)
    assert digest != canonical_digest("USA", "r03-other-evidence", MODEL)
    assert digest != canonical_digest("USA", DATA_VERSION, "r03-other-model")


def test_paid_error_hierarchy_is_closed() -> None:
    assert issubclass(PaidBoundaryError, RuntimeError)
    for cls in (
        PaidDisabledError,
        PaidPolicyError,
        PaidQuotaError,
        PaidConcurrencyError,
        PaidConflictError,
        PaidPendingError,
    ):
        assert issubclass(cls, PaidBoundaryError)


# --- durable ledger: reservation boundaries ---------------------------------------


def test_reserve_inserts_durable_reservation(session) -> None:
    policy = _policy()
    ledger = _ledger(session)
    corr = uuid.uuid4().hex
    res = ledger.reserve(
        policy,
        principal=PRINCIPAL,
        idempotency_key="r03-key-1",
        digest=canonical_digest("USA", DATA_VERSION, MODEL),
        country_iso3="USA",
        evidence_version=DATA_VERSION,
        model_policy=MODEL,
        correlation_id=corr,
    )
    assert isinstance(res, Reservation)
    assert res.status == "reserved"
    assert res.principal == PRINCIPAL
    assert res.idempotency_key == "r03-key-1"
    assert res.correlation_id == corr
    assert res.reserved_cost_minor == policy.worst_case_cost_minor() == 4
    row = _row(session, PRINCIPAL, "r03-key-1")
    assert row is not None
    assert row["status"] == "reserved"
    assert row["reserved_cost_minor"] == 4
    assert row["actual_cost_minor"] is None
    assert row["request_digest"] == res.digest
    assert row["country_iso3"] == "USA"
    assert row["evidence_version"] == DATA_VERSION
    assert row["model_policy"] == MODEL
    assert row["utc_day"] == datetime.now(UTC).date()
    assert ledger.lookup(PRINCIPAL, "r03-key-1") is not None
    assert ledger.lookup(PRINCIPAL, "r03-missing") is None


def test_unknown_model_policy_rejected_zero_egress(session) -> None:
    ledger = _ledger(session)
    with pytest.raises(PaidPolicyError):
        _reserve(ledger, _policy(), key="r03-unknown", model="r03-unapproved")
    assert _count(session) == 0
    assert ledger.lookup(PRINCIPAL, "r03-unknown") is None
    # The default empty approval list rejects ANY resolved model policy.
    with pytest.raises(PaidPolicyError):
        _reserve(ledger, _policy(approved_policies=()), key="r03-unknown-2")
    assert _count(session) == 0
    # Zero egress: no source exists here and the autouse guard blocks any
    # real transport attempt process-wide.


def test_disabled_policy_rejected_no_reservation(session) -> None:
    ledger = _ledger(session)
    with pytest.raises(PaidDisabledError):
        _reserve(ledger, _policy(enabled=False), key="r03-off")
    with pytest.raises(PaidDisabledError):
        _reserve(ledger, _policy(principal=None), key="r03-no-principal")
    assert _count(session) == 0


def test_distinct_keys_at_global_daily_cap_no_overspend(session) -> None:
    policy = _policy(daily_cap_minor=8, principal_daily_cap_minor=1000)
    ledger = _ledger(session)
    r1 = _reserve(ledger, policy, key="r03-cap-1")
    r2 = _reserve(ledger, policy, key="r03-cap-2")  # sum == cap: allowed (<=)
    assert r1.status == r2.status == "reserved"
    with pytest.raises(PaidQuotaError):
        _reserve(ledger, policy, key="r03-cap-3")
    assert _count(session) == 2
    assert ledger.lookup(PRINCIPAL, "r03-cap-3") is None
    # 'released' drops out of the day sum: budget freed, never over-spent.
    ledger.release(r1)
    r3 = _reserve(ledger, policy, key="r03-cap-3")
    assert r3.status == "reserved"
    assert _count(session) == 3
    with pytest.raises(PaidQuotaError):
        _reserve(ledger, policy, key="r03-cap-4")


def test_per_principal_cap_bites_before_global_cap(session) -> None:
    ledger = _ledger(session)
    p1 = _policy(principal="r03-p1", principal_daily_cap_minor=4, daily_cap_minor=1000)
    p2 = _policy(principal="r03-p2", principal_daily_cap_minor=4, daily_cap_minor=1000)
    _reserve(ledger, p1, key="r03-p1-k1")
    with pytest.raises(PaidQuotaError):
        _reserve(ledger, p1, key="r03-p1-k2")
    # A different principal still has global headroom: its own cap applies.
    res = _reserve(ledger, p2, key="r03-p2-k1")
    assert res.status == "reserved"
    assert _count(session) == 2


def test_global_cap_bites_across_principals(session) -> None:
    ledger = _ledger(session)
    policies = [
        _policy(
            principal=f"r03-p{i}",
            principal_daily_cap_minor=8,
            daily_cap_minor=8,
        )
        for i in (1, 2, 3)
    ]
    _reserve(ledger, policies[0], key="r03-g-k1")
    _reserve(ledger, policies[1], key="r03-g-k2")
    with pytest.raises(PaidQuotaError):
        _reserve(ledger, policies[2], key="r03-g-k3")
    assert _count(session) == 2


def test_concurrent_slots_full_raises_concurrency_error(session) -> None:
    policy = _policy(max_concurrent=2)
    led1, led2, led3 = _ledger(session), _ledger(session), _ledger(session)
    r1 = _reserve(led1, policy, key="r03-slot-1")
    _reserve(led2, policy, key="r03-slot-2")  # held across connections
    with pytest.raises(PaidConcurrencyError):
        _reserve(led3, policy, key="r03-slot-3")
    assert led3.lookup(PRINCIPAL, "r03-slot-3") is None
    assert _count(session) == 2
    led1.release(r1)  # a freed slot admits the next reservation
    r3 = _reserve(led3, policy, key="r03-slot-3")
    assert r3.status == "reserved"


@pytest.mark.parametrize(
    "variant",
    [
        {"country": "BRA"},
        {"evidence": "r03-other-evidence"},
        {"model": "r03-other-approved"},
    ],
    ids=["country", "evidence", "model"],
)
def test_digest_mismatch_same_key_raises_conflict(session, variant) -> None:
    policy = _policy(approved_policies=(MODEL, "r03-other-approved"))
    ledger = _ledger(session)
    _reserve(ledger, policy, key="r03-conflict")
    with pytest.raises(PaidConflictError):
        _reserve(ledger, policy, key="r03-conflict", **variant)
    assert _count(session) == 1
    row = _row(session, PRINCIPAL, "r03-conflict")
    assert row["request_digest"] == canonical_digest("USA", DATA_VERSION, MODEL)


def test_same_key_same_digest_reserved_raises_pending(session) -> None:
    ledger = _ledger(session)
    policy = _policy()
    _reserve(ledger, policy, key="r03-pending")
    with pytest.raises(PaidPendingError):
        _reserve(ledger, policy, key="r03-pending")
    assert _count(session) == 1
    assert _row(session, PRINCIPAL, "r03-pending")["status"] == "reserved"


def test_idempotent_replay_completed_returns_stored_no_second_egress(
    session, monkeypatch
) -> None:
    captured: list[httpx.Request] = []
    _source(monkeypatch, captured, mode="ok")  # exists; must NEVER be called
    ledger = _ledger(session)
    policy = _policy()
    res = _reserve(ledger, policy, key="r03-replay")
    ledger.finalize(
        res,
        status="completed",
        actual_cost_minor=2,
        result={
            "prose": "stored prose",
            "status": "completed",
            "model": MODEL,
            "warning": None,
        },
    )
    again = _reserve(ledger, policy, key="r03-replay")
    assert isinstance(again, Reservation)
    assert again.id == res.id  # the SAME row, not a second reservation
    assert again.status == "completed"
    assert _count(session) == 1
    row = _row(session, PRINCIPAL, "r03-replay")
    assert row["result_prose"] == "stored prose"
    assert row["actual_cost_minor"] == 2
    # Fallback rows replay too (cost incurred, prose stored).
    res2 = _reserve(ledger, policy, key="r03-replay-fb")
    ledger.finalize(
        res2,
        status="fallback",
        actual_cost_minor=4,
        result={
            "prose": "fallback prose",
            "status": "fallback",
            "model": DETERMINISTIC_MODEL,
            "warning": "banned_phrase:detail",
        },
    )
    again2 = _reserve(ledger, policy, key="r03-replay-fb")
    assert again2.id == res2.id
    assert again2.status == "fallback"
    assert captured == []  # ZERO egress on either replay


def test_finalize_once_second_call_is_noop(session) -> None:
    ledger = _ledger(session)
    policy = _policy()
    res = _reserve(ledger, policy, key="r03-once")
    ledger.finalize(
        res,
        status="completed",
        actual_cost_minor=2,
        result={
            "prose": "first",
            "status": "completed",
            "model": MODEL,
            "warning": None,
        },
    )
    ledger.finalize(
        res,
        status="failed",
        actual_cost_minor=999,
        result={
            "prose": "second",
            "status": "failed",
            "model": MODEL,
            "warning": "llm_response_error:x",
        },
        error_code="llm_response_error",
    )
    row = _row(session, PRINCIPAL, "r03-once")
    assert row["status"] == "completed"
    assert row["actual_cost_minor"] == 2
    assert row["result_prose"] == "first"
    assert row["error_code"] is None
    # Only a 'reserved' row transitions: a released row never finalizes.
    res2 = _reserve(ledger, policy, key="r03-once-rel")
    ledger.release(res2)
    ledger.finalize(res2, status="completed", actual_cost_minor=5)
    row2 = _row(session, PRINCIPAL, "r03-once-rel")
    assert row2["status"] == "released"
    assert row2["actual_cost_minor"] == 0


def test_release_marks_released_zero_cost(session) -> None:
    ledger = _ledger(session)
    res = _reserve(ledger, _policy(), key="r03-rel")
    ledger.release(res)
    row = _row(session, PRINCIPAL, "r03-rel")
    assert row["status"] == "released"
    assert row["actual_cost_minor"] == 0


@pytest.mark.parametrize("mode", ["read_timeout", "lost_response"])
def test_read_timeout_holds_for_reconcile_no_release_no_resend(
    session, monkeypatch, mode
) -> None:
    captured: list[httpx.Request] = []
    source = _source(monkeypatch, captured, mode=mode)
    policy = _policy(principal_daily_cap_minor=4)  # exactly ONE worst-case fits
    ledger = _ledger(session)
    res = _reserve(ledger, policy, key="r03-timeout")
    with pytest.raises(LLMTransportError) as excinfo:
        source.generate("the prompt")
    _assert_clean(str(excinfo.value))
    assert CORR_RE.search(str(excinfo.value))
    ledger.hold_for_reconcile(res, error_code="llm_transport_error")
    row = _row(session, PRINCIPAL, "r03-timeout")
    assert row["status"] == "pending_reconcile"
    assert row["error_code"] == "llm_transport_error"
    assert row["reserved_cost_minor"] == 4
    # The reservation is NOT released: same key still pending, budget held.
    with pytest.raises(PaidPendingError):
        _reserve(ledger, policy, key="r03-timeout")
    with pytest.raises(PaidQuotaError):
        _reserve(ledger, policy, key="r03-timeout-other")
    assert len(captured) == 1  # no blind resend
    # A held row never transitions via finalize (only 'reserved' does).
    ledger.finalize(res, status="completed", actual_cost_minor=0)
    assert _row(session, PRINCIPAL, "r03-timeout")["status"] == "pending_reconcile"


def test_reserved_and_pending_rows_survive_restart(session) -> None:
    policy = _policy(principal_daily_cap_minor=4)
    factory1 = _new_factory(session)
    led1 = Ledger(factory1)
    res = _reserve(led1, policy, key="r03-restart")
    del led1, factory1  # the "process" is gone; only PostgreSQL remembers
    factory2 = _new_factory(session)
    led2 = Ledger(factory2)
    assert led2.lookup(PRINCIPAL, "r03-restart") is not None
    with pytest.raises(PaidPendingError):
        _reserve(led2, policy, key="r03-restart")
    with pytest.raises(PaidQuotaError):  # durable budget accounting survives
        _reserve(led2, policy, key="r03-restart-other")
    led2.hold_for_reconcile(res, error_code="llm_transport_error")
    assert _row(session, PRINCIPAL, "r03-restart")["status"] == "pending_reconcile"
    factory3 = _new_factory(session)
    led3 = Ledger(factory3)
    assert led3.lookup(PRINCIPAL, "r03-restart") is not None
    with pytest.raises(PaidPendingError):
        _reserve(led3, policy, key="r03-restart")
    led3.finalize(res, status="completed", actual_cost_minor=0)  # no-op
    assert _row(session, PRINCIPAL, "r03-restart")["status"] == "pending_reconcile"
    # A fresh raw session sees the durable row (not process memory).
    with factory2() as raw:
        status = raw.execute(
            text(
                "SELECT status FROM briefing_paid_ledger"
                " WHERE idempotency_key = 'r03-restart'"
            )
        ).scalar_one()
    assert status == "pending_reconcile"
    # Zero egress across the whole restart: no source was ever called.


def test_concurrent_same_key_at_quota_exactly_one_reservation_and_egress(
    session, monkeypatch
) -> None:
    policy = _policy(principal_daily_cap_minor=4, daily_cap_minor=4)
    results, captured = _race(
        session, monkeypatch, policy, key="r03-race-quota", finalize=True
    )
    news = [r for r in results if r[0] == "new"]
    assert len(news) == 1  # exactly ONE new reservation won the race
    winner = news[0][2]
    for kind, exc, res in results:
        if kind == "error":
            # Section 6 check order puts caps before the unique-key check;
            # pending/conflict/replay are the other admissible outcomes.
            assert isinstance(
                exc, (PaidPendingError, PaidQuotaError, PaidConflictError)
            )
        elif kind == "replay":
            assert res.id == winner.id
            assert res.status in {"completed", "fallback"}
    assert _count(session) == 1
    assert len(captured) == 1  # exactly ONE authorized egress
    row = _row(session, PRINCIPAL, "r03-race-quota")
    assert row["status"] == "completed"
    assert row["result_prose"] == "race prose"


def test_concurrent_same_key_generous_caps_one_row_pending(
    session, monkeypatch
) -> None:
    policy = _policy()  # generous caps/slots: only the unique key contends
    results, captured = _race(
        session, monkeypatch, policy, key="r03-race-pending", finalize=False
    )
    news = [r for r in results if r[0] == "new"]
    assert len(news) == 1
    for kind, exc, _res in results:
        if kind != "new":
            assert kind == "error"
            assert isinstance(exc, PaidPendingError)
    assert _count(session) == 1
    assert _row(session, PRINCIPAL, "r03-race-pending")["status"] == "reserved"
    assert len(captured) == 1
    # After the winner finalizes, the same key replays the stored result.
    ledger = _ledger(session)
    ledger.finalize(
        news[0][2],
        status="completed",
        actual_cost_minor=4,
        result={
            "prose": "race prose",
            "status": "completed",
            "model": MODEL,
            "warning": None,
        },
    )
    again = _reserve(ledger, policy, key="r03-race-pending")
    assert again.id == news[0][2].id
    assert again.status == "completed"
    assert len(captured) == 1  # replay never re-sends


# --- API surface -------------------------------------------------------------------


def test_api_denied_principal_falls_back_zero_egress(
    session, briefing_rows, monkeypatch
) -> None:
    scenarios = (
        {"MACROPULSE_PAID_ENABLED": "true", "MACROPULSE_PAID_PRINCIPAL": None},
        {"MACROPULSE_PAID_ENABLED": "false"},
        {"MACROPULSE_PAID_ENABLED": None, "MACROPULSE_PAID_PRINCIPAL": None},
    )
    for overrides in scenarios:
        _paid_env(monkeypatch, **overrides)
        client = _client(session)  # no injected factory -> the REAL paid path
        response = client.post(
            "/briefing",
            json={"country_iso3": "USA"},
            headers={"X-Idempotency-Key": "r03-denied"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "fallback"
        assert body["used_llm"] is False
        assert body["warning"].startswith("llm_not_configured:")
        _assert_clean(response.text)
        assert _count(session) == 0  # disabled -> NO reservation, NO egress


def test_api_conflict_returns_409_allowlisted(
    session, briefing_rows, monkeypatch
) -> None:
    _paid_env(monkeypatch)
    ledger = _ledger(session)
    _reserve(
        ledger,
        _policy(),
        key="r03-api-conflict",
        digest=canonical_digest("USA", "r03-stale-evidence", MODEL),
        evidence="r03-stale-evidence",
    )
    client = _client(session)
    response = client.post(
        "/briefing",
        json={"country_iso3": "USA"},
        headers={"X-Idempotency-Key": "r03-api-conflict"},
    )
    assert response.status_code == 409
    _assert_clean(response.text)
    assert "llm.example.test" not in response.text
    assert "https://" not in response.text  # no upstream URL in the detail
    assert _count(session) == 1  # no second row, no egress


def test_api_pending_returns_409_allowlisted(
    session, briefing_rows, monkeypatch
) -> None:
    _paid_env(monkeypatch)
    ledger = _ledger(session)
    from macropulse.api.snapshot import read_revision

    revision = read_revision(session)[2]
    session.commit()
    _reserve(
        ledger, _policy(), key="r03-api-pending", evidence=revision
    )  # same digest, reserved
    client = _client(session)
    response = client.post(
        "/briefing",
        json={"country_iso3": "USA"},
        headers={"X-Idempotency-Key": "r03-api-pending"},
    )
    assert response.status_code == 409
    _assert_clean(response.text)
    assert "https://" not in response.text
    assert _count(session) == 1


def test_api_replay_returns_stored_result_no_second_egress(
    session, briefing_rows, monkeypatch
) -> None:
    # One OFFLINE generation creates the stored run (no paid reservation).
    fake = FakeSource()
    offline = _client(session, lambda: fake)
    posted = offline.post("/briefing", json={"country_iso3": "USA"}).json()
    assert posted["status"] == "completed"
    runs_before = _count(session, "briefing_runs")
    ledger = _ledger(session)
    from macropulse.api.snapshot import read_revision

    revision = read_revision(session)[2]
    session.commit()
    res = _reserve(
        ledger,
        _policy(),
        key="r03-api-replay",
        evidence=revision,
        digest=canonical_digest("USA", revision, MODEL),
    )
    ledger.finalize(
        res,
        status="completed",
        actual_cost_minor=4,
        briefing_run_id=posted["id"],
        result={
            "prose": posted["prose"],
            "status": "completed",
            "model": posted["model"],
            "warning": None,
        },
    )
    _paid_env(monkeypatch)
    paid = _client(session)  # real paid path; replay must short-circuit
    response = paid.post(
        "/briefing",
        json={"country_iso3": "USA"},
        headers={"X-Idempotency-Key": "r03-api-replay"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["prose"] == posted["prose"]  # the STORED result, verbatim
    assert body["id"] == posted["id"]
    assert body["status"] == "completed"
    assert body["model"] == posted["model"]
    assert _count(session, "briefing_runs") == runs_before  # no new generation
    assert _count(session) == 1  # no new reservation
    assert fake.calls == 1
    # Zero egress: the autouse guard fails any real send attempt loudly.


def test_api_quota_exhausted_returns_402_or_429_no_egress(
    session, briefing_rows, monkeypatch
) -> None:
    _paid_env(monkeypatch, MACROPULSE_PAID_DAILY_CAP_MINOR="0")
    client = _client(session)
    response = client.post(
        "/briefing",
        json={"country_iso3": "USA"},
        headers={"X-Idempotency-Key": "r03-api-quota"},
    )
    assert response.status_code in {402, 429}  # the frozen stable-code pair
    _assert_clean(response.text)
    assert "https://" not in response.text
    assert _count(session) == 0  # rejected BEFORE any insert or egress


def test_api_history_get_without_generation_zero_post(session, briefing_rows) -> None:
    fake = FakeSource()
    client = _client(session, lambda: fake)
    posted = client.post("/briefing", json={"country_iso3": "USA"}).json()
    assert fake.calls == 1
    for _ in range(3):
        got = client.get(f"/briefing/{posted['id']}")
        assert got.status_code == 200
        assert got.json()["id"] == posted["id"]
        assert "prose" not in got.json()
    assert client.get("/briefing/999999").status_code == 404
    assert fake.calls == 1  # history reads NEVER generate
    assert _count(session) == 0  # the offline path never reserves
    # Read paths never query the ledger: even WITHOUT the table they answer.
    session.execute(text("DROP TABLE briefing_paid_ledger"))
    session.commit()
    assert client.get(f"/briefing/{posted['id']}").status_code == 200
    assert client.post("/briefing", json={"country_iso3": "USA"}).status_code == 200
    assert fake.calls == 2
    # The UI read path: a pure preview plus a GET-only client - zero POST.
    preview = briefing_preview(posted, "USA")
    assert preview is not None
    assert preview["run_id"] == posted["id"]
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"id": 7, "status": "fallback"})

    ui = QueryServiceClient("http://test", transport=httpx.MockTransport(handler))
    assert ui.briefing_run(7) == {"id": 7, "status": "fallback"}
    assert [r.method for r in seen] == ["GET"]


def test_api_marker_echo_sanitized_response_and_ui_fields(
    session, briefing_rows, monkeypatch
) -> None:
    captured: list[httpx.Request] = []
    source = _source(monkeypatch, captured, mode="http_500")
    client = _client(session, lambda: source)
    response = client.post("/briefing", json={"country_iso3": "USA"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "fallback"
    assert body["used_llm"] is False
    assert body["model"] == DETERMINISTIC_MODEL
    assert body["warning"].startswith("llm_response_error:")
    assert body["warning"].split(":")[0] in FALLBACK_WARNINGS
    assert CORR_RE.search(body["warning"])  # stable code + corr ID present
    _assert_clean(response.text)
    assert "llm.example.test" not in response.text
    assert len(captured) == 1
    preview = briefing_preview(body, "USA")
    assert preview is not None
    _assert_clean(json.dumps(preview))  # UI fields carry no marker
    _assert_clean(json.dumps(body))
    assert "2.9" in body["prose"]  # the deterministic fallback still serves


def test_marker_echo_ledger_result_warning_clean(
    session, monkeypatch, tmp_path
) -> None:
    captured: list[httpx.Request] = []
    source = _source(monkeypatch, captured, mode="malformed_json")
    rows = [
        _wire_obs(period="2024-01-01", value=2.8),
        _wire_obs(),
        _wire_obs(period="2023-01-01", value=1.9, evidence_label="synthetic"),
    ]
    outcome = generate_briefing(session, "USA", rows, llm_source=source)
    assert outcome.status == "fallback"
    assert outcome.warning.startswith("llm_response_error:")
    assert CORR_RE.search(outcome.warning)
    _assert_clean(outcome.warning)
    _assert_clean(outcome.prose)
    policy = _policy()
    ledger = _ledger(session)
    res = _reserve(ledger, policy, key="r03-ledger-marker")
    ledger.finalize(
        res,
        status="failed",
        actual_cost_minor=policy.worst_case_cost_minor(),
        briefing_run_id=outcome.run_id,
        result={
            "prose": outcome.prose,
            "status": outcome.status,
            "model": outcome.model,
            "warning": outcome.warning,
        },
        error_code="llm_response_error",
    )
    row = _row(session, PRINCIPAL, "r03-ledger-marker")
    assert row["status"] == "failed"
    assert row["error_code"] == "llm_response_error"
    assert row["briefing_run_id"] == outcome.run_id
    _assert_clean(row["result_warning"])  # persisted warning: zero markers
    assert CORR_RE.search(row["result_warning"])
    _assert_clean(row["result_prose"])
    assert len(captured) == 1
    # The ops log of the same failure stays clean end to end.
    log_file = tmp_path / "ops.jsonl"
    logger = setup_logging(log_file)
    log_event(logger, "warning", "series_retry", attempt=1, warning=outcome.warning)
    logged = log_file.read_text()
    _assert_clean(logged)
    assert CORR_RE.search(logged)


# --- source-level sanitization + transport budget ---------------------------------


@pytest.mark.parametrize(
    "mode", ["http_500", "malformed_json", "auth_echo", "transport"]
)
def test_provider_echo_markers_sanitized_at_source(monkeypatch, mode) -> None:
    captured: list[httpx.Request] = []
    source = _source(monkeypatch, captured, mode=mode)
    expected = LLMTransportError if mode == "transport" else LLMResponseError
    with pytest.raises(expected) as excinfo:
        source.generate("the prompt")
    message = str(excinfo.value)
    _assert_clean(message)
    assert "llm.example.test" not in message
    assert CORR_RE.search(message)  # corr=<32-hex> minted per failure
    phrase = {
        "http_500": "HTTP 500",
        "malformed_json": "malformed JSON",
        "auth_echo": "HTTP 401",
        "transport": "unreachable",
    }[mode]
    assert phrase in message
    assert len(captured) == 1
    for arg in excinfo.value.args:
        if isinstance(arg, str):
            _assert_clean(arg)


def test_one_simulated_authorized_send_zero_real_sends(
    session, briefing_rows, monkeypatch
) -> None:
    captured: list[httpx.Request] = []
    source = _source(monkeypatch, captured, mode="ok")
    prose = source.generate("the prompt")
    assert prose == CLEAN_PROSE_USA
    assert len(captured) == 1
    request = captured[0]
    assert request.method == "POST"
    assert request.url.path == "/v1/chat/completions"
    assert request.headers["Authorization"] == f"Bearer {KEY_MARKER}"
    assert request.url.host == "llm.example.test"  # fictional, never real
    # Through the endpoint: one POST -> exactly one more simulated send.
    client = _client(session, lambda: source)
    response = client.post("/briefing", json={"country_iso3": "USA"})
    assert response.status_code == 200
    assert response.json()["status"] == "completed"
    assert response.json()["used_llm"] is True
    assert len(captured) == 2  # the simulated count, nothing else
    # The autouse guard turns ANY real transport attempt into a failure.


def test_secretstr_preserved_key_never_in_exception_log_response(
    session, briefing_rows, monkeypatch, tmp_path
) -> None:
    settings = _settings(monkeypatch)
    assert isinstance(settings.api_key, SecretStr)
    assert settings.api_key.get_secret_value() == KEY_MARKER
    _assert_clean(repr(settings))
    _assert_clean(str(settings))
    captured: list[httpx.Request] = []
    source = _source(monkeypatch, captured, mode="auth_echo")
    with pytest.raises(LLMResponseError) as excinfo:
        source.generate("the prompt")
    _assert_clean(str(excinfo.value))  # the echoed key never survives
    log_file = tmp_path / "ops.jsonl"
    logger = setup_logging(log_file)
    log_event(logger, "warning", "series_retry", attempt=1, error=excinfo.value)
    _assert_clean(log_file.read_text())
    client = _client(session, lambda: source)
    response = client.post("/briefing", json={"country_iso3": "USA"})
    assert response.status_code == 200
    _assert_clean(response.text)
    warning = response.json()["warning"]
    assert warning.startswith("llm_response_error:")
    assert CORR_RE.search(warning)


def test_llm_timeout_budget_bounded_below_client(monkeypatch) -> None:
    assert LLM_TIMEOUT_MIN == 1.0
    assert LLM_TIMEOUT_MAX == 250.0  # R03 amendment: 600/270 s paths rejected
    assert LLM_TIMEOUT_SECONDS == 240.0
    assert LLM_TIMEOUT_MAX < BRIEFING_TIMEOUT
    assert BRIEFING_TIMEOUT - LLM_TIMEOUT_MAX >= 30.0  # read-window margin
    # Amended nominal worst case: 250+10+10+5 = 275 s < client 300 s (25 s).
    assert LLM_TIMEOUT_MAX + 10.0 + 10.0 + 5.0 <= BRIEFING_TIMEOUT - 25.0
    captured: list[httpx.Request] = []
    source = _source(monkeypatch, captured, mode="ok")
    source.generate("the prompt")
    timeout = captured[0].extensions["timeout"]
    assert timeout["read"] == LLM_TIMEOUT_SECONDS
    assert timeout["connect"] == 10.0
    assert timeout["write"] == 10.0
    assert timeout["pool"] == 5.0
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "600")
    with pytest.raises(LLMConfigError, match="out of range"):
        LLMSettings.from_env()
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "270")
    with pytest.raises(LLMConfigError, match="out of range"):
        LLMSettings.from_env()


# --- ops log redaction (S2 defense in depth) --------------------------------------


def test_ops_log_redacts_secret_values(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("LLM_API_KEY", KEY_MARKER)
    log_file = tmp_path / "ops.jsonl"
    logger = setup_logging(log_file)
    log_event(
        logger,
        "warning",
        "series_retry",
        attempt=1,
        api_key=KEY_MARKER,
        auth=BEARER_MARKER,
        endpoint=URL_MARKER,
        assignment="password=MARKER-VALUE",
        token_assign="token=MARKER-VALUE",
        secret_assign="secret=MARKER-VALUE",
        benign="boom",
        run_id=7,
        trigger="manual",
    )
    raw = log_file.read_text()
    _assert_clean(raw)
    entry = json.loads(raw.splitlines()[0])
    for field in (
        "api_key",
        "auth",
        "endpoint",
        "assignment",
        "token_assign",
        "secret_assign",
    ):
        assert entry[field] == "[REDACTED]"
    # Benign short strings/numbers and the ts/level/event keys survive.
    assert entry["benign"] == "boom"
    assert entry["run_id"] == 7
    assert entry["trigger"] == "manual"
    assert entry["level"] == "warning"
    assert entry["event"] == "series_retry"
    assert set(entry) >= {"ts", "level", "event"}


def test_ops_log_truncates_overlong_values(tmp_path) -> None:
    log_file = tmp_path / "ops.jsonl"
    logger = setup_logging(log_file)
    log_event(logger, "info", "series_finished", detail="x" * 2500, exact="y" * 2000)
    entry = json.loads(log_file.read_text().splitlines()[0])
    assert len(entry["detail"]) <= 2003
    assert entry["detail"].endswith("...")
    assert entry["exact"] == "y" * 2000  # 2000 is not over-long


# --- dashboard client: one click, one key, no retry -------------------------------


def test_client_idempotency_key_header_and_no_retry() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"id": 1, "status": "completed"})

    client = QueryServiceClient("http://test", transport=httpx.MockTransport(handler))
    client.generate_briefing("USA", idempotency_key="r03-click-key")
    assert seen[0].headers["X-Idempotency-Key"] == "r03-click-key"
    assert json.loads(seen[0].content) == {"country_iso3": "USA"}
    assert seen[0].extensions["timeout"]["read"] == BRIEFING_TIMEOUT
    client.generate_briefing("USA")  # protected call shape still works
    assert "x-idempotency-key" not in seen[1].headers
    # A failed paid POST is NEVER retried: exactly one attempt.
    attempts: list[httpx.Request] = []

    def failing(request: httpx.Request) -> httpx.Response:
        attempts.append(request)
        raise httpx.ConnectError("connection refused", request=request)

    failing_client = QueryServiceClient(
        "http://test", transport=httpx.MockTransport(failing)
    )
    with pytest.raises(QueryServiceError):
        failing_client.generate_briefing("USA", idempotency_key="r03-click-key")
    assert len(attempts) == 1


def _metered_policy(counter, **kwargs):
    from macropulse.briefing.guard import BillingContract

    return _policy(
        billing=BillingContract(
            "https://llm.example.test/v1",
            MODEL,
            2000,
            4000,
            "max_completion_tokens",
            counter,
        ),
        **kwargs,
    )


def test_paid_counts_final_payload_and_caps_completion(monkeypatch):
    sent = []
    counted = []

    def count(body):
        counted.append(body)
        return 1000

    policy = _metered_policy(count)
    source = HttpLlmSource(
        _settings(monkeypatch),
        paid_policy=policy,
        transport=httpx.MockTransport(_echo_handler(sent, mode="ok")),
    )
    source.generate("test")
    payload = json.loads(sent[0].content)
    assert counted == [payload]
    assert len(payload["messages"]) == 2
    assert payload["max_completion_tokens"] == policy.output_bound_tokens
    assert policy.worst_case_cost_minor() == 4


@pytest.mark.parametrize(
    "reason",
    ["no_contract", "oversize", "price", "override", "counter", "endpoint", "zero"],
)
def test_unbounded_request_stops_before_transport(monkeypatch, reason):
    sent = []
    settings = _settings(monkeypatch)

    def count(body):
        if reason == "counter":
            raise ValueError("unavailable")
        return 1001 if reason == "oversize" else 10

    policy = _metered_policy(
        count,
        input_price_per_mtok_minor=1 if reason == "price" else 2000,
        output_bound_tokens=0 if reason == "zero" else 500,
    )
    if reason == "override":
        settings.extra_body["max_tokens"] = 99999
    if reason == "endpoint":
        settings.base_url = "https://other.example.test/v1"
    source = HttpLlmSource(
        settings,
        paid_policy=_policy() if reason == "no_contract" else policy,
        transport=httpx.MockTransport(_echo_handler(sent, mode="ok")),
    )
    with pytest.raises(LLMConfigError):
        source.generate("test")
    assert not sent


def test_changed_evidence_conflicts_without_second_send(
    session, briefing_rows, monkeypatch
):
    import macropulse.api.briefing as route
    from macropulse.db.models import DatasetGeneration

    _paid_env(monkeypatch)
    client = TestClient(create_app(session_factory=_new_factory(session)))
    sent = []
    client.app.state.paid_policy_factory = lambda: _metered_policy(lambda body: 40)

    def source(settings, *, paid_policy):
        return HttpLlmSource(
            settings,
            paid_policy=paid_policy,
            transport=httpx.MockTransport(_echo_handler(sent, mode="ok")),
        )

    monkeypatch.setattr(route, "HttpLlmSource", source)

    def post():
        return client.post(
            "/briefing",
            json={"country_iso3": "USA"},
            headers={"X-Idempotency-Key": "snapshot-test"},
        )

    first = post()
    assert first.status_code == 200 and len(sent) == 1
    assert post().json()["id"] == first.json()["id"]
    generation = session.get(DatasetGeneration, 1)
    generation.generation += 1
    session.commit()
    assert post().status_code == 409
    session.delete(generation)
    session.commit()
    assert post().json()["used_llm"] is False
    assert len(sent) == 1
