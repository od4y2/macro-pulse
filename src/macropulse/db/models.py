"""ORM models for the MacroPulse database contract (unit S03).

Core entities per docs/Architecture.md section 3: countries, indicators,
source_catalog, release_calendar, raw_observations, normalized_observations,
derived_metrics, metric_versions, data_quality_flags, briefing_runs,
briefing_claims. Additive side-tables: refresh_runs (S17),
vintage_import_batches (U14), briefing_paid_ledger (R03 paid-generation
reservation ledger), dataset_generation (R04 monotonic committed dataset
generation; no S03 observation/provenance column is altered).

Vocabularies are imported from the locked S01 scope (macropulse.scope) and
the S02 catalog (macropulse.catalog) so the schema cannot drift from them.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from macropulse.catalog import (
    FREQUENCIES,
    SEASONAL_ADJUSTMENTS,
    SOURCE_SYSTEMS,
    VERIFICATION_STATUSES,
)
from macropulse.scope import EVIDENCE_LABELS

EVIDENCE_LABEL_ENUM = Enum(
    *sorted(EVIDENCE_LABELS), name="evidence_label", native_enum=True
)


class Base(DeclarativeBase):
    pass


class Country(Base):
    __tablename__ = "countries"

    iso3: Mapped[str] = mapped_column(String(3), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)


class Indicator(Base):
    __tablename__ = "indicators"

    indicator_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    module: Mapped[str] = mapped_column(String(64), nullable=False)
    unit: Mapped[str] = mapped_column(String(64), nullable=False)
    frequency: Mapped[str] = mapped_column(
        Enum(*FREQUENCIES, name="frequency"), nullable=False
    )
    seasonal_adjustment: Mapped[str] = mapped_column(
        Enum(*SEASONAL_ADJUSTMENTS, name="seasonal_adjustment"), nullable=False
    )
    fallback_status: Mapped[str] = mapped_column(String(32), nullable=False)
    comparability_notes: Mapped[str] = mapped_column(Text, nullable=False)
    limitations: Mapped[str] = mapped_column(Text, nullable=False)


class SourceCatalogEntry(Base):
    __tablename__ = "source_catalog"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    system: Mapped[str] = mapped_column(
        Enum(*SOURCE_SYSTEMS, name="source_system"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(128), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)  # primary | fallback
    verified: Mapped[str] = mapped_column(
        Enum(*VERIFICATION_STATUSES, name="verification_status"), nullable=False
    )
    coverage: Mapped[str] = mapped_column(Text, nullable=False)
    indicator_id: Mapped[str] = mapped_column(
        ForeignKey("indicators.indicator_id"), nullable=False
    )
    __table_args__ = (
        UniqueConstraint("system", "code", "role", name="uq_source_system_code_role"),
    )


class ReleaseCalendarEntry(Base):
    __tablename__ = "release_calendar"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    source_system: Mapped[str] = mapped_column(
        Enum(*SOURCE_SYSTEMS, name="source_system"), nullable=False
    )
    country_iso3: Mapped[str] = mapped_column(
        ForeignKey("countries.iso3"), nullable=False
    )
    indicator_id: Mapped[str] = mapped_column(
        ForeignKey("indicators.indicator_id"), nullable=False
    )
    reference_period: Mapped[date] = mapped_column(Date, nullable=False)
    scheduled_release: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    actual_release: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    __table_args__ = (
        UniqueConstraint(
            "source_system",
            "country_iso3",
            "indicator_id",
            "reference_period",
            name="uq_release_unique",
        ),
    )


class RawObservation(Base):
    """As-retrieved payload; never mutated, never shown as normalized data."""

    __tablename__ = "raw_observations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    source_id: Mapped[int] = mapped_column(
        ForeignKey("source_catalog.id"), nullable=False
    )
    country_iso3: Mapped[str] = mapped_column(
        ForeignKey("countries.iso3"), nullable=False
    )
    indicator_id: Mapped[str] = mapped_column(
        ForeignKey("indicators.indicator_id"), nullable=False
    )
    period: Mapped[date] = mapped_column(Date, nullable=False)
    value: Mapped[float | None] = mapped_column(
        Numeric, nullable=True
    )  # NULL = missing
    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)  # raw provider response

    source = relationship("SourceCatalogEntry")


class NormalizedObservation(Base):
    """Governed observation. Must carry every provenance field from the S01
    scope (see tests/test_db_models.py::test_normalized_provenance_fields)."""

    __tablename__ = "normalized_observations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    indicator_id: Mapped[str] = mapped_column(
        ForeignKey("indicators.indicator_id"), nullable=False
    )
    country_iso3: Mapped[str] = mapped_column(
        ForeignKey("countries.iso3"), nullable=False
    )
    period: Mapped[date] = mapped_column(Date, nullable=False)
    value: Mapped[float | None] = mapped_column(
        Numeric, nullable=True
    )  # NULL = missing, never imputed silently
    unit: Mapped[str] = mapped_column(String(64), nullable=False)
    frequency: Mapped[str] = mapped_column(
        Enum(*FREQUENCIES, name="frequency"), nullable=False
    )
    seasonal_adjustment: Mapped[str] = mapped_column(
        Enum(*SEASONAL_ADJUSTMENTS, name="seasonal_adjustment"), nullable=False
    )
    source_id: Mapped[int] = mapped_column(
        ForeignKey("source_catalog.id"), nullable=False
    )
    release_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    retrieval_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    vintage: Mapped[date] = mapped_column(Date, nullable=False)
    evidence_label: Mapped[str] = mapped_column(EVIDENCE_LABEL_ENUM, nullable=False)
    quality_grade: Mapped[str] = mapped_column(
        String(32), nullable=False, default="ungraded"
    )
    missing_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    __table_args__ = (
        UniqueConstraint(
            "indicator_id",
            "country_iso3",
            "period",
            "vintage",
            "source_id",
            name="uq_observation_identity",
        ),
        CheckConstraint(
            "value IS NOT NULL OR missing_reason IS NOT NULL",
            name="ck_missing_requires_reason",
        ),
    )


class DerivedMetric(Base):
    __tablename__ = "derived_metrics"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    metric_key: Mapped[str] = mapped_column(String(64), nullable=False)
    country_iso3: Mapped[str] = mapped_column(
        ForeignKey("countries.iso3"), nullable=False
    )
    period: Mapped[date] = mapped_column(Date, nullable=False)
    value: Mapped[float] = mapped_column(Numeric, nullable=False)
    formula_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    inputs: Mapped[dict] = mapped_column(JSON, nullable=False)  # input observation ids
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    __table_args__ = (
        UniqueConstraint(
            "metric_key", "country_iso3", "period", name="uq_metric_identity"
        ),
    )

    versions = relationship(
        "MetricVersion", back_populates="metric", cascade="all, delete-orphan"
    )


class MetricVersion(Base):
    __tablename__ = "metric_versions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    metric_id: Mapped[int] = mapped_column(
        ForeignKey("derived_metrics.id"), nullable=False
    )
    version: Mapped[int] = mapped_column(String(32), nullable=False)
    definition: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    __table_args__ = (
        UniqueConstraint("metric_id", "version", name="uq_metric_version"),
    )

    metric = relationship("DerivedMetric", back_populates="versions")


class DataQualityFlag(Base):
    __tablename__ = "data_quality_flags"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    normalized_observation_id: Mapped[int] = mapped_column(
        ForeignKey("normalized_observations.id"), nullable=False
    )
    flag_code: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    flagged_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class BriefingRun(Base):
    __tablename__ = "briefing_runs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")

    claims = relationship(
        "BriefingClaim", back_populates="run", cascade="all, delete-orphan"
    )


class BriefingClaim(Base):
    __tablename__ = "briefing_claims"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    briefing_run_id: Mapped[int] = mapped_column(
        ForeignKey("briefing_runs.id"), nullable=False
    )
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_refs: Mapped[list] = mapped_column(
        JSON, nullable=False
    )  # observation/metric ids
    validated: Mapped[bool] = mapped_column(nullable=False, default=False)

    run = relationship("BriefingRun", back_populates="claims")


class RefreshRun(Base):
    """One scheduled-refresh execution (S17).

    The durable operational audit: what ran, when, what it wrote, and what
    failed - including partial runs. ``outcomes`` holds one record per
    series (indicator x country) with counts and, for failures, the closed
    reason vocabulary from ``macropulse.ops.runs``. Append-only semantics:
    a row is inserted as ``running`` and updated in place until
    finished; a ``running`` row at run time means the process died and is
    marked ``interrupted`` by the next run.
    """

    __tablename__ = "refresh_runs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    trigger: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="running")
    series_total: Mapped[int] = mapped_column(nullable=False, default=0)
    series_failed: Mapped[int] = mapped_column(nullable=False, default=0)
    outcomes: Mapped[list] = mapped_column(JSON, nullable=False)  # per-series records
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class VintageImportBatch(Base):
    """One deliberate ALFRED vintage-chain import (U14).

    The immutable provenance record for a historical import run (distinct
    from the scheduled ``refresh_runs`` revision-diff path): what window was
    imported, when, how many vintages/points/rows were fetched, inserted,
    skipped as duplicate identities, raw-archived and release-calendar
    mapped, plus a per-vintage ``manifest`` carrying counts, payload sha256
    and the exact inserted identities used by the recovery-rehearsal
    rollback.

    Closed status vocabulary: ``running`` -> ``succeeded`` | ``failed``. A
    batch is inserted ``running`` and finished in place; once finished its
    counts and manifest are the immutable audit trail (a re-run uses a NEW
    ``batch_key`` and skips existing identities, never mutates this row).
    ``batch_key`` is UNIQUE: one key, one run.
    """

    __tablename__ = "vintage_import_batches"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    batch_key: Mapped[str] = mapped_column(String(120), nullable=False)
    indicator_id: Mapped[str] = mapped_column(String(64), nullable=False)
    country_iso3: Mapped[str] = mapped_column(String(3), nullable=False)
    source_system: Mapped[str] = mapped_column(String(20), nullable=False)
    source_code: Mapped[str] = mapped_column(String(64), nullable=False)
    observation_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    observation_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    vintage_start: Mapped[date] = mapped_column(Date, nullable=False)
    vintage_end: Mapped[date] = mapped_column(Date, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="running")
    n_vintages_fetched: Mapped[int] = mapped_column(nullable=False, default=0)
    n_points_fetched: Mapped[int] = mapped_column(nullable=False, default=0)
    n_rows_inserted: Mapped[int] = mapped_column(nullable=False, default=0)
    n_rows_skipped_duplicate: Mapped[int] = mapped_column(nullable=False, default=0)
    n_raw_archived: Mapped[int] = mapped_column(nullable=False, default=0)
    n_release_calendar_entries: Mapped[int] = mapped_column(nullable=False, default=0)
    manifest: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    __table_args__ = (
        UniqueConstraint("batch_key", name="uq_vintage_import_batch_key"),
    )


class BriefingPaidLedger(Base):
    """Durable paid-generation reservation ledger (R03, audit S1).

    One row per (principal, idempotency_key) authorizing at most one real
    outbound paid LLM call. The reservation is written transactionally
    BEFORE egress (unique key, concurrent slots, global/per-principal UTC
    daily caps, worst-case cost in integer minor fractions), the
    transaction is closed before the network call, and the row is
    finalized exactly once. An unknown timeout holds the row as
    ``pending_reconcile`` for reconciliation — never a blind resend. The
    completed/fallback result document is stored so an idempotent replay
    of the same key+digest returns the existing result without a new paid
    call. This is a cross-process guarantee backed by PostgreSQL (advisory
    transaction locks + the unique constraint), never a process-only
    counter. Additive side-table: no S03 observation/provenance column is
    touched (docs/DatabaseContract.md R03 note).

    Closed status vocabulary: ``reserved`` -> ``completed`` | ``fallback``
    | ``failed`` | ``pending_reconcile`` | ``released``. ``released`` marks
    a reservation whose egress never happened (no validated statements /
    LLM unconfigured); ``pending_reconcile`` marks an unknown-timeout hold.
    """

    __tablename__ = "briefing_paid_ledger"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    principal: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    country_iso3: Mapped[str] = mapped_column(String(3), nullable=False)
    evidence_version: Mapped[str] = mapped_column(String(32), nullable=False)
    model_policy: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="reserved")
    reserved_cost_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    actual_cost_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    input_tokens_bound: Mapped[int] = mapped_column(Integer, nullable=False)
    output_tokens_bound: Mapped[int] = mapped_column(Integer, nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    briefing_run_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("briefing_runs.id"), nullable=True
    )
    result_prose: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    result_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    result_warning: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    utc_day: Mapped[date] = mapped_column(Date, nullable=False)
    reserved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    finalized_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        UniqueConstraint(
            "principal", "idempotency_key", name="uq_paid_ledger_principal_key"
        ),
        Index("ix_paid_ledger_utc_day", "utc_day"),
        Index("ix_paid_ledger_principal_day", "principal", "utc_day"),
        Index("ix_paid_ledger_status", "status"),
    )


class DatasetGeneration(Base):
    """Monotonic committed dataset generation (R04, audit A4/E4).

    Single row (id=1). Statement-level AFTER INSERT/UPDATE/DELETE/TRUNCATE
    triggers on the ten dataset tables (countries, indicators,
    source_catalog, release_calendar, raw_observations,
    normalized_observations, derived_metrics, metric_versions,
    data_quality_flags, vintage_import_batches) bump ``generation`` inside
    the SAME writer transaction, so concurrent writers serialize on this
    row and a committed write is never invisible to a later revision read.
    Operational audit tables (refresh_runs, briefing_runs, briefing_claims,
    briefing_paid_ledger) deliberately do NOT bump it: they change no
    research row. The revision served to clients is
    ``f"{namespace}:{generation}"`` where namespace identifies the database
    instance (PostgreSQL: ``dbname.oid`` from pg_database; a restored copy
    is a new database with a new OID and therefore a new namespace).

    This is drift DETECTION, not permanent history: old generations are not
    retained. Additive side-table: no S03 observation/provenance column is
    altered (docs/DatabaseContract.md R04 note). The function/triggers/seed
    row are installed by migration c3d4e5f6a7b8; create_all test databases
    get the bare table (no seed row) and readers tolerate a missing row as
    generation 0.
    """

    __tablename__ = "dataset_generation"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    generation: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
