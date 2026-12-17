"""On-demand AI briefing endpoints (the S16 pipeline behind the service).

``POST /briefing`` generates one country's briefing from that country's
latest-vintage observations: the deterministic S16 pipeline runs first
(facts -> claims -> adjudication), the LLM prose source is tried on top
of the validated claims, and the deterministic template document is the
guaranteed fallback (``briefing/generate.py``). Every attempt appends a
``briefing_runs`` audit row; ``GET /briefing/{run_id}`` reads one back.

The dashboard never touches the database or the LLM directly (S14
invariant) - it is a thin client of these endpoints. The LLM prose
source is injected via ``app.state.llm_source_factory`` (set by
``create_app``); when unset, the generator resolves ``LLM_*`` from the
environment at call time and falls back, honestly, when absent.
"""

from __future__ import annotations

import hashlib
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy.orm import Session, selectinload

from macropulse.api.deps import DbSession
from macropulse.api.routes import (
    _observation_out,
    latest_vintage_condition,
    latest_vintage_subquery,
)
from macropulse.api.schemas import (
    BriefingClaimOut,
    BriefingGenerateOut,
    BriefingGenerateRequest,
    BriefingOut,
    FactRefOut,
)
from macropulse.api.snapshot import begin_snapshot, read_revision
from macropulse.briefing import (
    DETERMINISTIC_MODEL,
    DETERMINISTIC_PROMPT_VERSION,
    HttpLlmSource,
    LLMConfigError,
    LLMSettings,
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
    new_correlation_id,
)
from macropulse.db.models import (
    BriefingRun,
    Country,
    DatasetGeneration,
    Indicator,
    NormalizedObservation,
    SourceCatalogEntry,
)

router = APIRouter(prefix="/briefing", tags=["briefing"])

# Allowlisted external error surface (R03/S2): a stable closed code plus a
# correlation ID ONLY — never an upstream URL, response body, or raw
# exception text. 403 denied principal/policy, 402 quota, 429 concurrency,
# 409 idempotency conflict/pending.
_PAID_ERROR_STATUS: dict[type[PaidBoundaryError], int] = {
    PaidDisabledError: 403,
    PaidPolicyError: 403,
    PaidQuotaError: 402,
    PaidConcurrencyError: 429,
    PaidConflictError: 409,
    PaidPendingError: 409,
}


class _DisabledLlmSource:
    """Deny-by-default prose source (R03/S1): never egresses.

    When the server has not authorized paid generation (no trusted principal
    / policy, or an unconfigured provider), this source forces the honest
    deterministic fallback (warning ``llm_not_configured``) instead of
    letting the generator resolve a real provider from the environment.
    """

    @property
    def model(self) -> str:
        return DETERMINISTIC_MODEL

    @property
    def prompt_version(self) -> str:
        return DETERMINISTIC_PROMPT_VERSION

    def generate(self, prompt: str) -> str:
        raise LLMConfigError("LLM paid generation disabled by server policy")


def _paid_error(exc: PaidBoundaryError, correlation_id: str) -> HTTPException:
    """Map a paid-boundary refusal to an allowlisted HTTP error (S2)."""
    status = _PAID_ERROR_STATUS.get(type(exc), 403)
    return HTTPException(
        status_code=status,
        detail={"error_code": exc.code, "correlation_id": correlation_id},
    )


def _generate_with_source(
    db: Session,
    country_iso3: str,
    rows: list[dict[str, Any]],
    names: dict[str, str],
    source: Any,
) -> tuple[BriefingGenerateOut, Any]:
    """Run the S16 pipeline with one prose source; return (wire out, outcome).

    A facts-contract violation is 422 (an ambiguous fact is not a fact); LLM
    failures are NOT errors — the deterministic document answers 200 with a
    ``warning`` naming the reason.
    """
    try:
        outcome = generate_briefing(
            db, country_iso3, rows, indicator_names=names, llm_source=source
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    assert outcome.run_id is not None  # record_run defaults to True
    run = _load_run(db, outcome.run_id)
    out = BriefingGenerateOut(
        **_briefing_out(run).model_dump(),
        country_iso3=country_iso3,
        prose=outcome.prose,
        used_llm=outcome.used_llm,
        warning=outcome.warning,
    )
    return out, outcome


def _replay_out(db: Session, reservation: Reservation) -> BriefingGenerateOut:
    """Return the STORED document for an idempotent replay — never re-egress.

    The ledger stores the result prose/run for every terminal reservation
    (including the deterministic document on a no-egress release), so a
    same-key+digest replay answers from storage. If the stored result is
    somehow incomplete, regenerate the deterministic document offline (no
    paid egress) so the endpoint still always answers.
    """
    if reservation.briefing_run_id is not None and reservation.result_prose is not None:
        run = _load_run(db, reservation.briefing_run_id)
        return BriefingGenerateOut(
            **_briefing_out(run).model_dump(),
            country_iso3=reservation.country_iso3,
            prose=reservation.result_prose,
            used_llm=(reservation.result_status == "completed"),
            warning=reservation.result_warning,
        )
    rows, names = latest_observation_rows(db, reservation.country_iso3)
    db.commit()
    out, _ = _generate_with_source(
        db, reservation.country_iso3, rows, names, _DisabledLlmSource()
    )
    return out


def _finalize_outcome(ledger: Ledger, reservation: Reservation, outcome: Any) -> None:
    """Finalize the reservation ONCE based on the generation outcome (S1).

    - used_llm           -> completed (egress succeeded, prose accepted)
    - llm_transport_error-> hold_for_reconcile (unknown timeout; NEVER resend)
    - llm_response_error -> failed (egress answered unusable; conservative cost)
    - banned/fabricated/frame/empty -> fallback (egress succeeded, prose rejected)
    - llm_not_configured / no_validated_statements -> release (NO egress)

    Actual cost uses the conservative bounded worst-case estimate: the prose
    source returns no provider token-usage field, so the reserved bound is
    the honest upper bound on incurred cost (never an under-count).
    """
    warning = outcome.warning or ""
    reason = warning.split(":", 1)[0]
    run_id = outcome.run_id
    cost = reservation.reserved_cost_minor
    if outcome.used_llm:
        ledger.finalize(
            reservation,
            status="completed",
            actual_cost_minor=cost,
            briefing_run_id=run_id,
            result_prose=outcome.prose,
            result_status=outcome.status,
            result_model=outcome.model,
            result_warning=outcome.warning,
        )
    elif reason == "llm_transport_error":
        ledger.hold_for_reconcile(
            reservation, error_code="llm_transport_error", briefing_run_id=run_id
        )
    elif reason == "llm_response_error":
        ledger.finalize(
            reservation,
            status="failed",
            actual_cost_minor=cost,
            briefing_run_id=run_id,
            result_prose=outcome.prose,
            result_status=outcome.status,
            result_model=outcome.model,
            result_warning=outcome.warning,
        )
    elif reason in (
        "banned_phrase",
        "fabricated_number",
        "frame_conflict",
        "empty_llm_prose",
    ):
        ledger.finalize(
            reservation,
            status="fallback",
            actual_cost_minor=cost,
            briefing_run_id=run_id,
            result_prose=outcome.prose,
            result_status=outcome.status,
            result_model=outcome.model,
            result_warning=outcome.warning,
        )
    else:  # llm_not_configured / no_validated_statements: no egress happened
        ledger.release(
            reservation,
            briefing_run_id=run_id,
            result_prose=outcome.prose,
            result_status=outcome.status,
            result_model=outcome.model,
            result_warning=outcome.warning,
        )


def latest_observation_rows(
    db: Session, country_iso3: str
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """One country's latest-vintage observations in the wire shape.

    Rows are serialized through the pinned ``ObservationOut`` schema
    (``model_dump(mode="json")``) - exactly the contract shape
    ``BriefingFacts.from_observations`` consumes - so the briefing is
    built from what the service serves, never from a private read path.
    Also returns ``{indicator_id: name}`` for human-readable claims.
    """
    filters = [NormalizedObservation.country_iso3 == country_iso3]
    latest_sq = latest_vintage_subquery(db, filters)
    query = (
        db.query(NormalizedObservation, SourceCatalogEntry)
        .join(
            SourceCatalogEntry,
            NormalizedObservation.source_id == SourceCatalogEntry.id,
        )
        .filter(*filters)
        .join(latest_sq, latest_vintage_condition(latest_sq))
        .order_by(
            NormalizedObservation.indicator_id,
            NormalizedObservation.period,
            NormalizedObservation.id,
        )
    )
    rows = [_observation_out(obs, src).model_dump(mode="json") for obs, src in query]
    names = dict(db.query(Indicator.indicator_id, Indicator.name).all())
    return rows, names


def _briefing_out(run: BriefingRun) -> BriefingOut:
    """Serialize one run with its claims in insertion order."""
    claims = sorted(run.claims, key=lambda c: c.id)
    return BriefingOut(
        id=run.id,
        created_at=run.created_at,
        model=run.model,
        prompt_version=run.prompt_version,
        status=run.status,
        claims=[
            BriefingClaimOut(
                claim_text=claim.claim_text,
                evidence_refs=[FactRefOut(**ref) for ref in claim.evidence_refs],
                validated=claim.validated,
            )
            for claim in claims
        ],
    )


def _load_run(db: Session, run_id: int) -> BriefingRun:
    run = (
        db.query(BriefingRun)
        .options(selectinload(BriefingRun.claims))
        .filter(BriefingRun.id == run_id)
        .one_or_none()
    )
    if run is None:
        raise HTTPException(status_code=404, detail=f"unknown briefing run: {run_id}")
    return run


@router.post("", response_model=BriefingGenerateOut)
def generate_briefing_endpoint(
    payload: BriefingGenerateRequest,
    db: DbSession,
    request: Request,
) -> BriefingGenerateOut:
    """Generate one country's briefing on demand; always answers.

    Unknown countries are 404 (house convention). A facts-contract
    violation (duplicate observation identity, out-of-vocabulary label)
    surfaces as 422 - an ambiguous fact is not a fact. LLM failures are
    NOT errors: the deterministic document returns with ``status``
    ``"fallback"`` and a ``warning`` naming the reason.

    R03 (S1/S2) paid boundary: an injected ``llm_source_factory`` is the
    OFFLINE test seam (no reservation, no principal, no dedup — the pre-R03
    behavior; protected fakes and R03 mock-transport sources both inject
    here). The REAL paid path (no factory) is deny-by-default: without a
    trusted server principal / approved policy it serves the deterministic
    fallback with NO egress. When authorized, a durable cross-process
    reservation (unique principal+idempotency key, concurrent slots,
    global/per-principal UTC daily caps) is committed BEFORE the one paid
    call and finalized once; an idempotent replay returns the stored
    document without re-egress. The external error surface is allowlisted
    (stable code + correlation ID).
    """
    factory = getattr(request.app.state, "llm_source_factory", None)
    policy_factory = getattr(request.app.state, "paid_policy_factory", None)
    policy = policy_factory() if policy_factory else PaidPolicy.from_env()
    paid = factory is None and policy.is_paid_enabled()
    if paid:
        begin_snapshot(db)
    country = db.get(Country, payload.country_iso3)
    if country is None:
        raise HTTPException(
            status_code=404,
            detail=f"unknown country: {payload.country_iso3}",
        )

    # Only a seeded generation counter is evidence of an installed revision.
    revision = None
    if paid and db.get(DatasetGeneration, 1, populate_existing=True) is not None:
        _, generation, revision = read_revision(db)
        if not revision or generation < 0:
            revision = None
    rows, names = latest_observation_rows(db, payload.country_iso3)
    db.commit()  # end the read transaction BEFORE the (slow) LLM call

    if factory is not None:
        # OFFLINE injected source (test/mock): no paid reservation, no
        # principal requirement, no dedup — exactly the pre-R03 behavior
        # (frozen contract §7.3). The factory is a TEST-ONLY seam (protected
        # fakes and R03 mock-transport HttpLlmSource both inject here);
        # production runs with factory=None and takes the real guarded path.
        out, _ = _generate_with_source(db, payload.country_iso3, rows, names, factory())
        return out

    if not paid or not revision:
        out, _ = _generate_with_source(
            db, payload.country_iso3, rows, names, _DisabledLlmSource()
        )
        return out

    # Resolve the real model policy; an unconfigured provider is an honest
    # disabled fallback (no egress), never a guess at a paid call.
    try:
        settings = LLMSettings.from_env()
    except LLMConfigError:
        out, _ = _generate_with_source(
            db, payload.country_iso3, rows, names, _DisabledLlmSource()
        )
        return out
    model_policy = settings.model
    source = HttpLlmSource(settings, paid_policy=policy)

    # Idempotency key: a request-correlation token, NOT an identity. Server-
    # mint when absent so a keyless paid POST is still a bounded fresh
    # reservation (quota/concurrency still apply); reject an over-long key.
    key = (request.headers.get("X-Idempotency-Key") or "").strip()
    if not key:
        key = new_correlation_id()
    if len(key) > 128:
        raise HTTPException(
            status_code=422, detail="X-Idempotency-Key exceeds 128 characters"
        )

    # Digest binds the full revision. The ledger column holds 32 characters.
    digest = canonical_digest(payload.country_iso3, revision, model_policy)
    evidence_id = (
        revision
        if len(revision) <= 32
        else hashlib.sha256(revision.encode()).hexdigest()[:32]
    )
    correlation_id = new_correlation_id()
    ledger = getattr(request.app.state, "paid_ledger", None)
    if ledger is None:
        ledger = Ledger(request.app.state.session_factory)

    try:
        reservation = ledger.reserve(
            policy,
            principal=policy.principal,
            idempotency_key=key,
            digest=digest,
            country_iso3=payload.country_iso3,
            evidence_version=evidence_id,
            model_policy=model_policy,
            correlation_id=correlation_id,
        )
    except PaidBoundaryError as exc:
        raise _paid_error(exc, correlation_id) from exc

    if reservation.status != "reserved":
        # Idempotent replay of a terminal same-digest reservation: the stored
        # document, NEVER a second paid egress.
        return _replay_out(db, reservation)

    # Fresh reservation committed BEFORE egress: exactly one real paid call.
    try:
        outcome = generate_briefing(
            db,
            payload.country_iso3,
            rows,
            indicator_names=names,
            llm_source=source,
        )
    except ValueError as exc:
        ledger.release(reservation)  # facts violation: no egress happened
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _finalize_outcome(ledger, reservation, outcome)
    assert outcome.run_id is not None
    run = _load_run(db, outcome.run_id)
    return BriefingGenerateOut(
        **_briefing_out(run).model_dump(),
        country_iso3=payload.country_iso3,
        prose=outcome.prose,
        used_llm=outcome.used_llm,
        warning=outcome.warning,
    )


@router.get("/{run_id}", response_model=BriefingOut)
def get_briefing_run(run_id: int, db: DbSession) -> BriefingOut:
    """Read one persisted run: identity, status, and adjudicated claims."""
    return _briefing_out(_load_run(db, run_id))
