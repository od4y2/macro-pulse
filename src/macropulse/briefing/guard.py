"""Durable paid-generation boundary (R03, audit S1/S2).

The briefing LLM call is the only paid egress in the product. This module
enforces, BEFORE any outbound paid call, an authorized bounded reservation
that is durable across processes (PostgreSQL advisory transaction locks +
a unique constraint — never a process-only counter):

- a trusted SERVER principal (server-held configuration read at call time,
  deny by default; never a raw client identity header) and an approved
  model policy;
- a canonical request digest (country, evidence version, model policy);
- one reservation per (principal, idempotency_key): the same key+digest
  replays the stored result (no second paid call), a different digest
  conflicts, an in-flight reservation is pending;
- concurrent slots and global / per-principal UTC daily caps, enforced
  transactionally against the worst-case cost reserved in integer minor
  fractions;
- the reservation transaction is CLOSED before the network call; the row
  is finalized exactly once; an unknown timeout HOLDS the reservation as
  ``pending_reconcile`` for reconciliation (never a blind resend).

The external error surface is allowlisted: a stable closed error code plus
a correlation ID — never an upstream URL, response body, or raw exception
text (S2). The deterministic fallback and read-only history are preserved:
when the paid path is disabled or unconfigured the product still serves the
deterministic document and never touches this ledger on a read path.
"""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from macropulse.db.models import BriefingPaidLedger

# Closed status vocabulary for a reservation row.
LEDGER_STATUSES = (
    "reserved",
    "completed",
    "fallback",
    "failed",
    "pending_reconcile",
    "released",
)
# Terminal statuses: an idempotent replay returns the stored result.
_TERMINAL = ("completed", "fallback", "failed", "released")
# In-flight statuses: an idempotent replay is pending (no second egress).
_INFLIGHT = ("reserved", "pending_reconcile")
# Statuses whose reserved worst-case cost counts against the daily caps
# (released rows never egressed and cost nothing).
_CAP_STATUSES = ("reserved", "completed", "fallback", "failed", "pending_reconcile")
# A 'reserved' row older than this is crash-orphaned: no legitimate request
# outlives the client's 300 s BRIEFING_TIMEOUT, so 900 s is safely beyond any
# live call. reserve() sweeps such rows to 'pending_reconcile' (held, never
# released — they may have billed) so a crashed process cannot permanently
# wedge the concurrent slots. Full reconciliation/recovery is R08's job; this
# is the minimal anti-wedge mitigation (docs/decisions.md R03, C#1).
STALE_RESERVATION_SECONDS = 900


class PaidBoundaryError(RuntimeError):
    """Base for paid-boundary refusals (always a stable closed code)."""

    code = "paid_boundary_error"


class PaidDisabledError(PaidBoundaryError):
    """No trusted server principal / policy disables the paid path."""

    code = "paid_disabled"


class PaidPolicyError(PaidBoundaryError):
    """The resolved model policy is unknown / unapproved."""

    code = "paid_policy_unknown"


class PaidQuotaError(PaidBoundaryError):
    """A global or per-principal UTC daily cap would be exceeded."""

    code = "paid_quota_exceeded"


class PaidConcurrencyError(PaidBoundaryError):
    """The concurrent in-flight reservation slots are full."""

    code = "paid_concurrency_full"


class PaidConflictError(PaidBoundaryError):
    """Same principal+key but a different request digest."""

    code = "paid_idempotency_conflict"


class PaidPendingError(PaidBoundaryError):
    """Same principal+key+digest is still reserved / pending."""

    code = "paid_pending"


def new_correlation_id() -> str:
    """A fresh correlation ID for one paid request / failure (S2)."""
    return uuid.uuid4().hex


def canonical_digest(
    country_iso3: str, evidence_version: str, model_policy: str
) -> str:
    """sha256 hex of the canonical request identity (sorted-key JSON)."""
    payload = json.dumps(
        {
            "country_iso3": country_iso3,
            "evidence_version": evidence_version,
            "model_policy": model_policy,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _lock_key(namespace: str) -> int:
    """A stable signed 64-bit advisory-lock key from a namespace string."""
    digest = hashlib.sha256(namespace.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big", signed=True)


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        return 0  # invalid configuration must never increase a budget
    return max(0, value)


@dataclass(frozen=True)
class BillingContract:
    """Trusted deployment binding for a single reviewed chat endpoint.

    The counter must bound the entire request (including message framing).
    Only token-only tariffs with a hard cap including reasoning qualify.
    Never construct this from request data or assume a generic tokenizer.
    """

    base_url: str
    model: str
    input_price_per_mtok_minor: int
    output_price_per_mtok_minor: int
    output_field: str
    count_input: Callable[[dict], int]


@dataclass(frozen=True)
class PaidPolicy:
    """Server-held paid-generation policy, resolved at call time.

    Deny by default: ``enabled`` is False and ``principal`` is None unless
    the server explicitly configures them. The provider credential stays
    server-only (the LLM_API_KEY SecretStr in llm.py); this policy never
    carries it. ``approved_policies`` is the closed allowlist of model
    policies; an empty allowlist means every resolved policy is UNKNOWN and
    rejected (deny by default).
    """

    enabled: bool = False
    principal: str | None = None
    max_concurrent: int = 2
    daily_cap_minor: int = 100000
    principal_daily_cap_minor: int = 50000
    input_bound_tokens: int = 20000
    output_bound_tokens: int = 4000
    input_price_per_mtok_minor: int = 3000
    output_price_per_mtok_minor: int = 15000
    approved_policies: tuple[str, ...] = ()
    billing: BillingContract | None = None

    @classmethod
    def from_env(cls) -> PaidPolicy:
        enabled = os.environ.get("MACROPULSE_PAID_ENABLED", "").strip().lower() in (
            "1",
            "true",
            "yes",
        )
        principal = os.environ.get("MACROPULSE_PAID_PRINCIPAL", "").strip() or None
        approved = tuple(
            p.strip()
            for p in os.environ.get("MACROPULSE_PAID_APPROVED_POLICIES", "").split(",")
            if p.strip()
        )
        return cls(
            enabled=enabled,
            principal=principal,
            max_concurrent=_env_int("MACROPULSE_PAID_MAX_CONCURRENT", 2),
            daily_cap_minor=_env_int("MACROPULSE_PAID_DAILY_CAP_MINOR", 100000),
            principal_daily_cap_minor=_env_int(
                "MACROPULSE_PAID_PRINCIPAL_DAILY_CAP_MINOR", 50000
            ),
            input_bound_tokens=_env_int("MACROPULSE_PAID_INPUT_BOUND_TOKENS", 20000),
            output_bound_tokens=_env_int("MACROPULSE_PAID_OUTPUT_BOUND_TOKENS", 4000),
            input_price_per_mtok_minor=_env_int(
                "MACROPULSE_PAID_INPUT_PRICE_PER_MTOK_MINOR", 3000
            ),
            output_price_per_mtok_minor=_env_int(
                "MACROPULSE_PAID_OUTPUT_PRICE_PER_MTOK_MINOR", 15000
            ),
            approved_policies=approved,
        )

    def is_paid_enabled(self) -> bool:
        return self.enabled and self.principal is not None

    def worst_case_cost_minor(self) -> int:
        """Worst-case cost in integer minor fractions (bounded tokens).

        Integer ceiling per term — ceil(a/b) = (a + b - 1)//b — so no float
        drift can under-reserve the budget (C#7).
        """
        if any(
            type(n) is not int or n <= 0
            for n in (
                self.input_bound_tokens,
                self.output_bound_tokens,
                self.input_price_per_mtok_minor,
                self.output_price_per_mtok_minor,
            )
        ):
            raise PaidPolicyError("invalid pricing or token limit")
        input_cost = (
            self.input_bound_tokens * self.input_price_per_mtok_minor + 999_999
        ) // 1_000_000
        output_cost = (
            self.output_bound_tokens * self.output_price_per_mtok_minor + 999_999
        ) // 1_000_000
        return input_cost + output_cost


@dataclass(frozen=True)
class Reservation:
    """A durable reservation row snapshot (the idempotency record)."""

    id: int
    principal: str
    idempotency_key: str
    request_digest: str
    status: str
    reserved_cost_minor: int
    actual_cost_minor: int | None
    correlation_id: str
    country_iso3: str
    evidence_version: str
    model_policy: str
    briefing_run_id: int | None = None
    result_prose: str | None = None
    result_status: str | None = None
    result_model: str | None = None
    result_warning: str | None = None
    error_code: str | None = None

    @classmethod
    def from_row(cls, row: BriefingPaidLedger) -> Reservation:
        return cls(
            id=row.id,
            principal=row.principal,
            idempotency_key=row.idempotency_key,
            request_digest=row.request_digest,
            status=row.status,
            reserved_cost_minor=row.reserved_cost_minor,
            actual_cost_minor=row.actual_cost_minor,
            correlation_id=row.correlation_id,
            country_iso3=row.country_iso3,
            evidence_version=row.evidence_version,
            model_policy=row.model_policy,
            briefing_run_id=row.briefing_run_id,
            result_prose=row.result_prose,
            result_status=row.result_status,
            result_model=row.result_model,
            result_warning=row.result_warning,
            error_code=row.error_code,
        )

    @property
    def digest(self) -> str:
        """Alias for ``request_digest`` (the contract §6 reservation field)."""
        return self.request_digest


class Ledger:
    """The durable reservation ledger bound to a session factory.

    Every operation opens its OWN session from the factory and closes it,
    so the reservation transaction is independent of the request session
    and is committed BEFORE the network call. Cross-process serialization
    uses PostgreSQL transaction-level advisory locks (a global UTC-day lock
    and a per-principal UTC-day lock, acquired in a fixed order) plus the
    UNIQUE(principal, idempotency_key) constraint.
    """

    def __init__(self, session_factory: sessionmaker | callable) -> None:
        self._session_factory = session_factory

    def _session(self) -> Session:
        return self._session_factory()

    def lookup(self, principal: str, idempotency_key: str) -> Reservation | None:
        session = self._session()
        try:
            row = (
                session.query(BriefingPaidLedger)
                .filter(
                    BriefingPaidLedger.principal == principal,
                    BriefingPaidLedger.idempotency_key == idempotency_key,
                )
                .one_or_none()
            )
            return Reservation.from_row(row) if row is not None else None
        finally:
            session.close()

    def reserve(
        self,
        policy: PaidPolicy,
        *,
        principal: str,
        idempotency_key: str,
        digest: str,
        country_iso3: str,
        evidence_version: str,
        model_policy: str,
        correlation_id: str,
    ) -> Reservation:
        """Atomically reserve worst-case budget BEFORE egress; commit/close.

        Raises a closed ``PaidBoundaryError`` subclass on denial. An existing
        terminal same-digest row is returned for idempotent replay (no new
        reservation, no egress). The transaction commits before the caller
        makes the network call.
        """
        if not policy.is_paid_enabled():
            raise PaidDisabledError(
                "paid path disabled: no trusted server principal/policy"
            )
        if model_policy not in policy.approved_policies:
            raise PaidPolicyError("unknown or unapproved model policy")

        worst_case = policy.worst_case_cost_minor()
        today = datetime.now(UTC).date()
        global_key = _lock_key(f"paid:global:{today.isoformat()}")
        principal_key = _lock_key(f"paid:principal:{principal}:{today.isoformat()}")

        session = self._session()
        try:
            # Fixed lock order (global then principal) avoids deadlock; the
            # xact locks serialize the check-then-insert critical section
            # across processes until this transaction commits.
            session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": global_key})
            session.execute(
                text("SELECT pg_advisory_xact_lock(:k)"), {"k": principal_key}
            )

            # Anti-wedge sweep (C#1): a crash-orphaned 'reserved' row older
            # than the stale threshold becomes 'pending_reconcile' (held,
            # never released — it may have billed) so it stops consuming a
            # concurrent slot. Idempotent; runs under the global day lock.
            stale_cutoff = datetime.now(UTC) - timedelta(
                seconds=STALE_RESERVATION_SECONDS
            )
            session.query(BriefingPaidLedger).filter(
                BriefingPaidLedger.status == "reserved",
                BriefingPaidLedger.reserved_at < stale_cutoff,
            ).update(
                {"status": "pending_reconcile", "error_code": "paid_stale_reconcile"},
                synchronize_session=False,
            )

            existing = (
                session.query(BriefingPaidLedger)
                .filter(
                    BriefingPaidLedger.principal == principal,
                    BriefingPaidLedger.idempotency_key == idempotency_key,
                )
                .one_or_none()
            )
            if existing is not None:
                if existing.request_digest != digest:
                    raise PaidConflictError(
                        "idempotency key reused with a different request"
                    )
                if existing.status in _INFLIGHT:
                    raise PaidPendingError("reservation already in flight for this key")
                # Terminal same-digest: idempotent replay of the stored result.
                return Reservation.from_row(existing)

            # Concurrent in-flight slots.
            slots = (
                session.query(BriefingPaidLedger)
                .filter(BriefingPaidLedger.status == "reserved")
                .count()
            )
            if slots >= policy.max_concurrent:
                raise PaidConcurrencyError("concurrent paid reservation slots are full")

            # Global UTC-day cap (worst-case committed spend).
            global_spend = (
                session.query(BriefingPaidLedger)
                .filter(
                    BriefingPaidLedger.utc_day == today,
                    BriefingPaidLedger.status.in_(_CAP_STATUSES),
                )
                .with_entities(BriefingPaidLedger.reserved_cost_minor)
                .all()
            )
            global_total = sum(r[0] for r in global_spend)
            if global_total + worst_case > policy.daily_cap_minor:
                raise PaidQuotaError("global UTC daily paid cap would be exceeded")

            # Per-principal UTC-day cap.
            principal_spend = (
                session.query(BriefingPaidLedger)
                .filter(
                    BriefingPaidLedger.principal == principal,
                    BriefingPaidLedger.utc_day == today,
                    BriefingPaidLedger.status.in_(_CAP_STATUSES),
                )
                .with_entities(BriefingPaidLedger.reserved_cost_minor)
                .all()
            )
            principal_total = sum(r[0] for r in principal_spend)
            if principal_total + worst_case > policy.principal_daily_cap_minor:
                raise PaidQuotaError(
                    "per-principal UTC daily paid cap would be exceeded"
                )

            row = BriefingPaidLedger(
                principal=principal,
                idempotency_key=idempotency_key,
                request_digest=digest,
                country_iso3=country_iso3,
                evidence_version=evidence_version,
                model_policy=model_policy,
                status="reserved",
                reserved_cost_minor=worst_case,
                actual_cost_minor=None,
                input_tokens_bound=policy.input_bound_tokens,
                output_tokens_bound=policy.output_bound_tokens,
                correlation_id=correlation_id,
                utc_day=today,
            )
            session.add(row)
            session.commit()  # CLOSE the reservation transaction BEFORE network
            return Reservation.from_row(row)
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def _transition(
        self,
        reservation: Reservation,
        *,
        status: str,
        actual_cost_minor: int | None,
        briefing_run_id: int | None,
        result_prose: str | None,
        result_status: str | None,
        result_model: str | None,
        result_warning: str | None,
        error_code: str | None,
        finalize: bool,
    ) -> Reservation:
        """Transition a 'reserved' row exactly once; a second call is a no-op."""
        session = self._session()
        try:
            # Row-level lock makes the read-check-write atomic across
            # processes (finalize-once, C#7). ONLY a 'reserved' row
            # transitions: a terminal row never mutates again, and a
            # 'pending_reconcile' hold deliberately no-ops here so an unknown
            # timeout is never blindly completed/resend. Reconciliation of a
            # held row is a separate, deliberate R08 recovery path.
            row = (
                session.query(BriefingPaidLedger)
                .filter(BriefingPaidLedger.id == reservation.id)
                .with_for_update()
                .one_or_none()
            )
            if row is None:
                raise PaidBoundaryError(f"unknown reservation: {reservation.id}")
            if row.status != "reserved":
                # Finalize-once: already terminal or held — do not mutate.
                return Reservation.from_row(row)
            row.status = status
            row.actual_cost_minor = actual_cost_minor
            if briefing_run_id is not None:
                row.briefing_run_id = briefing_run_id
            if result_prose is not None:
                row.result_prose = result_prose
            if result_status is not None:
                row.result_status = result_status
            if result_model is not None:
                row.result_model = result_model
            if result_warning is not None:
                row.result_warning = result_warning
            if error_code is not None:
                row.error_code = error_code
            if finalize:
                row.finalized_at = datetime.now(UTC)
            session.commit()
            return Reservation.from_row(row)
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def finalize(
        self,
        reservation: Reservation,
        *,
        status: str,
        actual_cost_minor: int,
        briefing_run_id: int | None = None,
        result: dict | Reservation | None = None,
        result_prose: str | None = None,
        result_status: str | None = None,
        result_model: str | None = None,
        result_warning: str | None = None,
        error_code: str | None = None,
    ) -> Reservation:
        """Finalize a reservation ONCE after egress (completed/fallback/failed).

        The stored result document may be passed as a ``result`` bundle (a
        mapping with prose/status/model/warning keys, or a ``Reservation``)
        or as the explicit ``result_*`` kwargs; explicit kwargs win. Either
        call style stores the same replay document.
        """
        if status not in ("completed", "fallback", "failed"):
            raise PaidBoundaryError(f"invalid finalize status: {status}")
        if result is not None:
            if isinstance(result, Reservation):
                bundle = {
                    "prose": result.result_prose,
                    "status": result.result_status,
                    "model": result.result_model,
                    "warning": result.result_warning,
                }
            else:
                bundle = result
            if result_prose is None:
                result_prose = bundle.get("prose")
            if result_status is None:
                result_status = bundle.get("status")
            if result_model is None:
                result_model = bundle.get("model")
            if result_warning is None:
                result_warning = bundle.get("warning")
        return self._transition(
            reservation,
            status=status,
            actual_cost_minor=actual_cost_minor,
            briefing_run_id=briefing_run_id,
            result_prose=result_prose,
            result_status=result_status,
            result_model=result_model,
            result_warning=result_warning,
            error_code=error_code,
            finalize=True,
        )

    def release(
        self,
        reservation: Reservation,
        *,
        briefing_run_id: int | None = None,
        result_prose: str | None = None,
        result_status: str | None = None,
        result_model: str | None = None,
        result_warning: str | None = None,
    ) -> Reservation:
        """Release a reservation whose egress never happened (zero cost).

        The deterministic document is still stored so an idempotent replay
        returns prose even though no paid egress occurred (C#3).
        """
        return self._transition(
            reservation,
            status="released",
            actual_cost_minor=0,
            briefing_run_id=briefing_run_id,
            result_prose=result_prose,
            result_status=result_status,
            result_model=result_model,
            result_warning=result_warning,
            error_code=None,
            finalize=True,
        )

    def hold_for_reconcile(
        self,
        reservation: Reservation,
        *,
        error_code: str,
        briefing_run_id: int | None = None,
    ) -> Reservation:
        """Hold an unknown-timeout reservation for reconciliation (no resend)."""
        return self._transition(
            reservation,
            status="pending_reconcile",
            actual_cost_minor=None,
            briefing_run_id=briefing_run_id,
            result_prose=None,
            result_status=None,
            result_model=None,
            result_warning=None,
            error_code=error_code,
            finalize=False,
        )


__all__ = [
    "LEDGER_STATUSES",
    "STALE_RESERVATION_SECONDS",
    "Ledger",
    "PaidBoundaryError",
    "PaidConcurrencyError",
    "PaidConflictError",
    "PaidDisabledError",
    "PaidPendingError",
    "PaidPolicy",
    "PaidPolicyError",
    "PaidQuotaError",
    "Reservation",
    "canonical_digest",
    "new_correlation_id",
]
