"""Shared provenance records and rollback for row-based imports.

A historical import and a snapshot share a row manifest. Union copies use
logical keys in the same batch table and cannot be undone by this routine.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import date
from typing import Literal

import httpx
from pydantic import BaseModel, NonNegativeInt, PositiveInt, ValidationError
from sqlalchemy.exc import SQLAlchemyError

from macropulse.connectors.base import ConnectorError
from macropulse.connectors.persist import PersistError
from macropulse.db.models import (
    NormalizedObservation,
    RawObservation,
    RawResponse,
    ReleaseCalendarEntry,
    SourceCatalogEntry,
    VintageImportBatch,
)
from macropulse.pipeline.normalize import NormalizationError


@dataclass(frozen=True)
class ImportResult:
    """The auditable outcome of one import (or dry run). Counts are sanitized
    provenance; ``per_vintage`` carries the per-vintage manifest records."""

    batch_key: str
    dry_run: bool
    planned_vintages: int
    n_vintages_fetched: int = 0
    n_points_fetched: int = 0
    n_rows_inserted: int = 0
    n_rows_skipped_duplicate: int = 0
    n_raw_archived: int = 0
    n_release_calendar_entries: int = 0
    per_vintage: tuple[dict, ...] = ()
    failed_vintage: date | None = None


def failure_category(exc: BaseException) -> str:
    """Classify a vintage failure into the closed S17 reason vocabulary."""
    if isinstance(exc, ConnectorError) and str(exc).startswith("no_api_key"):
        return "no_api_key"
    if isinstance(exc, (ConnectorError, httpx.TransportError)):
        return "fetch_failed"
    if isinstance(exc, NormalizationError):
        return "normalization_error"
    if isinstance(exc, (PersistError, SQLAlchemyError)):
        return "persist_error"
    return "unknown"


def manifest_row(row: NormalizedObservation) -> dict:
    """Exact per-row provenance recorded for the recovery-rehearsal rollback."""
    return {
        "id": row.id,
        "period": row.period.isoformat(),
        "vintage": row.vintage.isoformat(),
        "value": None if row.value is None else float(row.value),
        "missing_reason": row.missing_reason,
        "release_time": row.release_time.isoformat(),
        "retrieval_time": row.retrieval_time.isoformat(),
    }


class _RollbackEntry(BaseModel, strict=True, extra="forbid"):
    """Row-based manifest shared by vintage chains and snapshot imports."""

    vintage: str
    confirmed_release: str | None
    points: NonNegativeInt
    inserted: NonNegativeInt
    skipped: NonNegativeInt
    raw_rows: NonNegativeInt
    payload_sha256: str
    inserted_rows: list[dict]
    raw_row_ids: list[PositiveInt]
    calendar_entry_ids: list[PositiveInt]

    def verify(
        self, normalized: dict, raw: dict, calendar: dict, responses: dict
    ) -> None:
        """Check a fetch's payload and the identities derived from it."""
        periods = set()
        response = (
            responses[self.response_id] if isinstance(self, _ResponseEntry) else None
        )
        if response and (
            response.sha256 != self.payload_sha256
            or hashlib.sha256(response.body.encode()).hexdigest() != self.payload_sha256
        ):
            raise PersistError("raw response differs from the manifest")
        for raw_id in self.raw_row_ids:
            row = raw[raw_id]
            metadata = (
                row.point_metadata if isinstance(row.point_metadata, dict) else {}
            )
            if response:
                valid = (
                    row.response_id == response.id
                    and row.retrieved_at == response.retrieved_at
                    and "raw_payload" not in metadata
                )
            else:
                payload = metadata.get("raw_payload")
                valid = (
                    row.response_id is None
                    and isinstance(payload, str)
                    and hashlib.sha256(payload.encode()).hexdigest()
                    == self.payload_sha256
                )
            if not valid or metadata.get("vintage") != self.vintage:
                raise PersistError(
                    f"raw observation {row.id} differs from the manifest"
                )
            periods.add(row.period)
        for rec in self.inserted_rows:
            row = normalized[rec["id"]]
            if (
                row.period not in periods
                or row.vintage.isoformat() != self.vintage
                or manifest_row(row) != rec
            ):
                raise PersistError(
                    f"recorded observation {row.id} differs from the manifest"
                )
        for cal_id in self.calendar_entry_ids:
            row = calendar[cal_id]
            if (
                row.reference_period not in periods
                or row.actual_release != row.scheduled_release
                or row.scheduled_release.date().isoformat() != self.confirmed_release
            ):
                raise PersistError(f"calendar entry {row.id} differs from the manifest")


class _ResponseEntry(_RollbackEntry):
    format_version: Literal[2]
    response_id: PositiveInt


def _rollback_entries(batch: VintageImportBatch) -> list[_RollbackEntry]:
    """Reject other formats (including union inserted_keys) even for no-op runs."""
    manifest = batch.manifest
    if (
        not isinstance(manifest, list)
        or not manifest
        or not isinstance(manifest[-1], dict)
    ):
        raise PersistError("missing or invalid rollback manifest")

    # Chains finish with a calendar summary, snapshots have one entry, and
    # failed imports retain only committed entries plus a failure record.
    tail = manifest[-1]
    if batch.status == "failed":
        if (
            set(tail) != {"vintage", "status", "category", "detail"}
            or tail["status"] != "failed"
        ):
            raise PersistError("invalid failure record in rollback manifest")
        manifest = manifest[:-1]
    elif batch.status != "succeeded":
        raise PersistError("unknown batch status; refusing rollback")
    elif tail == {"release_calendar_entries": batch.n_release_calendar_entries}:
        manifest = manifest[:-1]
    elif len(manifest) != 1 or batch.n_release_calendar_entries:
        raise PersistError("missing calendar summary in rollback manifest")

    try:
        entries = [
            (
                _ResponseEntry
                if isinstance(item, dict) and "format_version" in item
                else _RollbackEntry
            ).model_validate(item)
            for item in manifest
        ]
    except ValidationError:
        raise PersistError("unsupported or malformed rollback manifest") from None

    for entry in entries:
        if not (
            entry.inserted == len(entry.inserted_rows)
            and entry.points == entry.inserted + entry.skipped
            and entry.points == entry.raw_rows == len(entry.raw_row_ids)
        ):
            raise PersistError("inconsistent rollback manifest entry counts")
    if (
        len(entries) != batch.n_vintages_fetched
        or sum(e.points for e in entries) != batch.n_points_fetched
        or sum(e.inserted for e in entries) != batch.n_rows_inserted
        or sum(e.skipped for e in entries) != batch.n_rows_skipped_duplicate
        or sum(e.raw_rows for e in entries) != batch.n_raw_archived
        or sum(len(e.calendar_entry_ids) for e in entries)
        != batch.n_release_calendar_entries
    ):
        raise PersistError("rollback manifest counts differ from batch totals")
    return entries


def _locked_rows(session, model, ids: list[int], **series) -> dict:
    """Lock only rows of the expected series through verification and deletion."""
    if not ids:
        return {}
    if any(type(i) is not int or i <= 0 for i in ids) or len(set(ids)) != len(ids):
        raise PersistError("invalid or repeated row ID in rollback manifest")
    rows = (
        session.query(model)
        .filter_by(**series)
        .filter(model.id.in_(ids))
        .populate_existing()
        .with_for_update()
        .all()
    )
    if len(rows) != len(ids):
        raise PersistError(
            f"recorded {model.__tablename__} row missing; refusing rollback"
        )
    return {row.id: row for row in rows}


def rollback_import_batch(session, batch_key: str) -> dict:
    """Recovery rehearsal on an isolated copy. Verify the entire batch
    before scheduling any deletion, then commit all deletions together.
    """
    batch = (
        session.query(VintageImportBatch)
        .filter_by(batch_key=batch_key)
        .populate_existing()
        .with_for_update()
        .one_or_none()
    )
    if batch is None:
        raise PersistError(f"batch {batch_key!r} not found; nothing to roll back")
    if batch.status == "running":
        raise PersistError(f"batch {batch_key!r} is still running; refusing rollback")

    entries = _rollback_entries(batch)
    source = (
        session.query(SourceCatalogEntry)
        .filter_by(system=batch.source_system, code=batch.source_code, role="primary")
        .one_or_none()
    )
    series = {"indicator_id": batch.indicator_id, "country_iso3": batch.country_iso3}
    source_id = source.id if source else None
    normalized = _locked_rows(
        session,
        NormalizedObservation,
        [r.get("id") for e in entries for r in e.inserted_rows],
        source_id=source_id,
        **series,
    )
    raw = _locked_rows(
        session,
        RawObservation,
        [i for e in entries for i in e.raw_row_ids],
        source_id=source_id,
        **series,
    )
    calendar = _locked_rows(
        session,
        ReleaseCalendarEntry,
        [i for e in entries for i in e.calendar_entry_ids],
        source_system=batch.source_system,
        **series,
    )
    responses = _locked_rows(
        session,
        RawResponse,
        [e.response_id for e in entries if isinstance(e, _ResponseEntry)],
    )
    for entry in entries:
        entry.verify(normalized, raw, calendar, responses)
    if (
        responses
        and session.query(RawObservation)
        .filter(RawObservation.response_id.in_(responses), ~RawObservation.id.in_(raw))
        .first()
    ):
        raise PersistError("Raw response is referenced outside the batch")

    for table in (normalized, raw, calendar, responses):
        for row in table.values():
            session.delete(row)
    session.delete(batch)
    session.commit()
    return {
        "batch_key": batch_key,
        "status": "rolled_back",
        "n_normalized_deleted": len(normalized),
        "n_raw_deleted": len(raw),
        "n_calendar_deleted": len(calendar),
    }
