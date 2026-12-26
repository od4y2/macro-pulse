"""ORM models for the MacroPulse database contract (unit S03).

Core entities per docs/Architecture.md section 3: countries, indicators,
source_catalog, release_calendar, raw_observations, normalized_observations,
derived_metrics, metric_versions, data_quality_flags, briefing_runs,
briefing_claims.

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
    Numeric,
    String,
    Text,
    UniqueConstraint,
    event,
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


class RawResponse(Base):
    """One immutable provider response per retrieval, including page boundaries."""

    __tablename__ = "raw_responses"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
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
    point_metadata: Mapped[dict] = mapped_column("payload", JSON, nullable=False)
    response_id: Mapped[int | None] = mapped_column(
        ForeignKey("raw_responses.id"), index=True
    )
    response: Mapped[RawResponse | None] = relationship(lazy="selectin")

    @property
    def payload(self) -> dict:
        """Legacy callers see the original payload through either storage format."""
        if self.response_id is None:
            return self.point_metadata
        if self.response is None or self.retrieved_at != self.response.retrieved_at:
            raise ValueError("Invalid raw response reference")
        return {**self.point_metadata, "raw_payload": self.response.body}

    @payload.setter
    def payload(self, metadata: dict) -> None:
        self.point_metadata = metadata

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
    published: Mapped[bool] = mapped_column(server_default="true", nullable=False)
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


class MetricPublication(Base):
    """Append-only changes to a published point, independent of current row IDs."""

    __tablename__ = "metric_publications"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    metric_key: Mapped[str] = mapped_column(String(64), nullable=False)
    country_iso3: Mapped[str] = mapped_column(String(3), nullable=False)
    period: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MetricVersion(Base):
    __tablename__ = "metric_versions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    metric_id: Mapped[int] = mapped_column(
        ForeignKey("derived_metrics.id"), nullable=False
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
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


class GenerationReservation(Base):
    """Offline, fixed-cost model reservations. No credentials or provider bodies."""

    __tablename__ = "generation_reservations"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    principal: Mapped[str] = mapped_column(String(128))
    request_key: Mapped[str] = mapped_column(String(128))
    digest: Mapped[str] = mapped_column(String(64))
    state: Mapped[str] = mapped_column(String(16))
    units: Mapped[int] = mapped_column()
    result: Mapped[dict | None] = mapped_column(JSON)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    __table_args__ = (
        UniqueConstraint("principal", "request_key", name="uq_generation_request"),
        CheckConstraint(
            "units >= 0 AND state IN ('reserved','unknown','completed','released','charged')",
            name="ck_generation_state",
        ),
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


class RefreshLease(Base):
    """Monotonic fencing token for the cross-transaction refresh writer."""

    __tablename__ = "refresh_lease"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    epoch: Mapped[int] = mapped_column(BigInteger, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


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


class DatasetGeneration(Base):
    __tablename__ = "dataset_generation"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    generation: Mapped[int] = mapped_column(BigInteger, nullable=False)
    namespace: Mapped[str] = mapped_column(String(36), nullable=False)


@event.listens_for(Base.metadata, "after_create")
def _install_revision(_metadata, connection, **kwargs):
    if (
        connection.dialect.name == "postgresql"
        and DatasetGeneration.__table__ in kwargs["tables"]
    ):
        from macropulse.db.revision import install_v1

        install_v1(connection.execute)
