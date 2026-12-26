"""U16.7 publication confirmation shared by replay and annual metadata."""

from datetime import UTC, datetime


def _instant(raw: object) -> datetime | None:
    if not isinstance(raw, (str, datetime)):
        return None
    try:
        stamp = datetime.fromisoformat(raw) if isinstance(raw, str) else raw
        # Offset-less service stamps follow the documented UTC convention.
        return (
            stamp.replace(tzinfo=UTC) if stamp.tzinfo is None else stamp.astimezone(UTC)
        )
    except (ValueError, OverflowError):
        return None


def confirmed_publication(row: dict) -> tuple[datetime | None, str | None]:
    """Reject missing evidence and ingestion proxies, even across offsets."""
    release = _instant(row.get("release_time"))
    if release is None:
        return None, "unknown_release_time"
    retrieval = _instant(row.get("retrieval_time"))
    if retrieval is None:
        return None, "unknown_retrieval_time"
    if release == retrieval:
        return None, "retrieval_proxy"
    return release, None
