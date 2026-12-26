"""FRED connector vertical slice (unit S04).

One traceable path: FRED series/observations endpoint -> parsed points with
provenance -> raw observation store.

Modes:
- **live** (api key present): real HTTP call to api.stlouisfed.org; every
  point is labelled ``real``.
- **no-key** (deterministic): a canned FRED-shaped JSON fixture is run
  through the exact same parser; every point is labelled ``mocked``. Values
  are obviously-round placeholders, never presented as observed data.

Provenance notes (traceability):
- ``vintage`` is the observation's ``realtime_start`` from FRED.
- FRED's plain observations endpoint does not expose first-release
  timestamps, so ``release_time`` is set equal to ``retrieval_time`` and the
  limitation is recorded here and in the S02 catalog limitations. True
  vintage/release history is available via ALFRED realtime queries, which
  ``fetch_series(realtime_start=..., realtime_end=...)`` enables (S07): the
  same endpoint restricted to a realtime window returns the values as they
  were known in that window, so repeated calls build a vintage chain where
  the same period legitimately appears under multiple vintages.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from typing import Any

import httpx

from macropulse.connectors.base import (
    ConnectorError,
    FetchedPoint,
    FetchedSeries,
    http_error,
)
from macropulse.connectors.pages import observations

FRED_BASE_URL = "https://api.stlouisfed.org/fred/series/observations"

# ALFRED / release metadata endpoints (U14). Paths are relative to the FRED
# API root (``.../fred``) derived from ``base_url`` so an injected override
# still applies; the live host stays api.stlouisfed.org.
_VINTAGE_DATES_PATH = "series/vintagedates"
_RELEASE_DATES_PATH = "release/dates"
_SERIES_RELEASE_PATH = "series/release"

# Metadata listings are bounded well above any real series/release history
# (GDPC1 has ~320 vintages over 1947->2026); one page is the whole answer.
_METADATA_LIMIT = 10000

# FRED marks missing observations with a literal "." in the value field.
FRED_MISSING_VALUE = "."

# Default country for FRED series: FRED codes in the S02 catalog are
# US series or mirrors. Non-US mirrors must pass country_iso3 explicitly.
FRED_DEFAULT_COUNTRY = "USA"


def parse_fred_observations(payload: str, series_id: str) -> list[FetchedPoint]:
    """Parse a FRED series/observations JSON payload.

    Raises ConnectorError on structural problems; treats FRED's "." values
    as explicit missingness rather than dropping the point (no hidden
    missingness).
    """
    try:
        doc = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise ConnectorError(f"{series_id}: response is not valid JSON") from exc

    if "error_message" in doc:
        raise ConnectorError(f"{series_id}: FRED error: {doc['error_message']}")

    observations = doc.get("observations")
    if not isinstance(observations, list):
        raise ConnectorError(f"{series_id}: response has no observations list")

    points: list[FetchedPoint] = []
    for obs in observations:
        try:
            period = date.fromisoformat(str(obs["date"]))
            vintage = date.fromisoformat(str(obs["realtime_start"]))
            raw_value = str(obs["value"])
        except (KeyError, ValueError) as exc:
            raise ConnectorError(f"{series_id}: malformed observation {obs!r}") from exc
        if raw_value == FRED_MISSING_VALUE:
            points.append(
                FetchedPoint(
                    period=period,
                    value=None,
                    missing_reason="fred_missing_value",
                    vintage=vintage,
                )
            )
        else:
            try:
                value = float(raw_value)
            except ValueError as exc:
                raise ConnectorError(
                    f"{series_id}: non-numeric value {raw_value!r}"
                ) from exc
            points.append(
                FetchedPoint(
                    period=period, value=value, missing_reason=None, vintage=vintage
                )
            )
    return points


def _parse_iso_date_list(values: Any, code: str, field: str) -> list[date]:
    """Parse a provider date list into deduped, ascending ``date`` objects.

    Structural problems raise ConnectorError naming the code and field but
    NEVER the api key (the key lives only in the request, never in a
    message). An empty list is valid (a release/series may have no dates in
    the requested window).
    """
    if not isinstance(values, list):
        raise ConnectorError(f"{code}: response has no {field} list")
    parsed: set[date] = set()
    for raw in values:
        try:
            parsed.add(date.fromisoformat(str(raw)))
        except (TypeError, ValueError) as exc:
            raise ConnectorError(f"{code}: malformed {field} entry {raw!r}") from exc
    return sorted(parsed)


# Deterministic no-key fixture. FRED-shaped JSON, obviously-round values,
# one explicit missing value. Never labelled "real".
NO_KEY_FIXTURE: dict[str, Any] = {
    "realtime_start": "2025-01-01",
    "realtime_end": "9999-12-31",
    "observations": [
        {"date": "2024-01-01", "realtime_start": "2024-02-02", "value": "4.0"},
        {"date": "2024-02-01", "realtime_start": "2024-03-02", "value": "4.1"},
        {"date": "2024-03-01", "realtime_start": "2024-04-05", "value": "4.2"},
        {"date": "2024-04-01", "realtime_start": "2024-05-03", "value": "."},
        {"date": "2024-05-01", "realtime_start": "2024-06-07", "value": "4.3"},
    ],
}


class FredConnector:
    """Fetches one FRED series at a time.

    ``api_key``: explicit key, else ``FRED_API_KEY`` env var, else None
    (deterministic no-key mode). ``transport`` allows tests to inject an
    httpx.MockTransport for live-mode tests without network access.
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str = FRED_BASE_URL,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        import os

        self._api_key = (
            api_key if api_key is not None else os.environ.get("FRED_API_KEY")
        )
        self._base_url = base_url
        self._transport = transport

    @property
    def live(self) -> bool:
        return self._api_key is not None

    def fetch_series(
        self,
        series_id: str,
        country_iso3: str = FRED_DEFAULT_COUNTRY,
        observation_start: date | None = None,
        observation_end: date | None = None,
        realtime_start: date | None = None,
        realtime_end: date | None = None,
    ) -> FetchedSeries:
        """Fetch one FRED series.

        ``realtime_start``/``realtime_end`` restrict the result to the
        ALFRED realtime window: values as known during that window. Without
        them FRED returns current values (realtime window = today..9999).
        Realtime queries are live-only: the no-key fixture has no vintage
        dimension, so requesting one without a key is an error rather than
        a silent mock.
        """
        if not series_id or not series_id.strip():
            raise ConnectorError("series_id must be non-empty")
        if not self.live and (realtime_start is not None or realtime_end is not None):
            raise ConnectorError(
                f"{series_id}: realtime (ALFRED) queries require a live API key"
            )

        retrieval_time = datetime.now(UTC)
        if self.live:
            params: dict[str, str] = {
                "series_id": series_id,
                "api_key": self._api_key or "",
                "file_type": "json",
            }
            if observation_start is not None:
                params["observation_start"] = observation_start.isoformat()
            if observation_end is not None:
                params["observation_end"] = observation_end.isoformat()
            if realtime_start is not None:
                params["realtime_start"] = realtime_start.isoformat()
            if realtime_end is not None:
                params["realtime_end"] = realtime_end.isoformat()
            # 60s like the WB connector: the httpx default 5s connect
            # timeout fails TLS handshakes on slow routes (found during the
            # first scheduled refresh, 2026-09-10 - recorded as fetch_failed
            # in refresh_runs runs 1-3 before this fix).
            with httpx.Client(transport=self._transport, timeout=60.0) as client:
                points, payload = observations(
                    client,
                    self._base_url,
                    params,
                    "FRED",
                    series_id,
                    parse_fred_observations,
                )
            label = "real"
        else:
            # Deterministic no-key mode: same parser, canned payload.
            payload = json.dumps(NO_KEY_FIXTURE)
            label = "mocked"

            points = parse_fred_observations(payload, series_id)
        if observation_start is not None:
            points = [p for p in points if p.period >= observation_start]
        if observation_end is not None:
            points = [p for p in points if p.period <= observation_end]

        return FetchedSeries(
            system="fred",
            series_id=series_id,
            country_iso3=country_iso3,
            evidence_label=label,
            retrieval_time=retrieval_time,
            points=tuple(points),
            raw_payload=payload,
        )

    # --- ALFRED / release metadata (U14) ----------------------------------
    #
    # Read-only listings that let the historical-import layer map official
    # release dates to ALFRED vintages. Same transport/error/retry/live-only
    # conventions as fetch_series: 60s timeout, injectable transport, the
    # shared http_error helper (RetryableFetchError for 429/5xx), and a
    # no-key refusal BEFORE any request (metadata has no mocked fixture).
    # The api key travels only in the request - never in a message or log.

    def _metadata_url(self, path: str) -> str:
        """Derive a metadata endpoint from the configured observations URL.

        ``base_url`` is ``.../fred/series/observations``; the FRED root is
        everything before the last two path segments (``.../fred``), so an
        injected ``base_url`` override still routes metadata to the same
        host/root.
        """
        root = self._base_url.rsplit("/", 2)[0]
        return f"{root}/{path}"

    def _require_live(self, code: str) -> None:
        """Metadata is live-only: refuse without a key BEFORE any request."""
        if not self.live:
            raise ConnectorError(
                f"no_api_key: {code}: ALFRED/release metadata requires a live API key"
            )

    def _get_metadata_json(self, url: str, params: dict[str, str], code: str) -> dict:
        """One read-only metadata GET -> parsed JSON object.

        Mirrors fetch_series's transport boundary: non-200 -> the shared
        http_error helper; a 200 body carrying ``error_message`` -> a
        ConnectorError; non-JSON / non-object bodies -> ConnectorError. The
        key is in ``params`` only and never echoed into an error message.
        """
        with httpx.Client(transport=self._transport, timeout=60.0) as client:
            response = client.get(url, params=params)
        if response.status_code != 200:
            raise http_error(response.status_code, "FRED", code)
        try:
            doc = json.loads(response.text)
        except json.JSONDecodeError as exc:
            raise ConnectorError(f"{code}: response is not valid JSON") from exc
        if not isinstance(doc, dict):
            raise ConnectorError(f"{code}: response is not a JSON object")
        if "error_message" in doc:
            raise ConnectorError(f"{code}: FRED error: {doc['error_message']}")
        return doc

    def fetch_vintage_dates(
        self,
        series_id: str,
        *,
        realtime_start: date | None = None,
        realtime_end: date | None = None,
    ) -> list[date]:
        """List the ALFRED vintage dates for a series (fred/series/vintagedates).

        ``sort_order=asc``, ``limit=10000``; the optional realtime window
        bounds the listing. Returns deduped, ascending ``date`` objects (an
        empty window is valid). Live-only: no key -> ConnectorError before
        any request. The vintage date is the ALFRED ``realtime_start``
        visibility date a snapshot import pins via ``fetch_series``.
        """
        if not series_id or not series_id.strip():
            raise ConnectorError("series_id must be non-empty")
        self._require_live(series_id)
        params: dict[str, str] = {
            "series_id": series_id,
            "api_key": self._api_key or "",
            "file_type": "json",
            "sort_order": "asc",
            "limit": str(_METADATA_LIMIT),
        }
        if realtime_start is not None:
            params["realtime_start"] = realtime_start.isoformat()
        if realtime_end is not None:
            params["realtime_end"] = realtime_end.isoformat()
        doc = self._get_metadata_json(
            self._metadata_url(_VINTAGE_DATES_PATH), params, series_id
        )
        return _parse_iso_date_list(
            doc.get("vintage_dates"), series_id, "vintage_dates"
        )

    def fetch_release_dates(
        self,
        release_id: int,
        *,
        realtime_start: date | None = None,
        realtime_end: date | None = None,
    ) -> list[date]:
        """List a release's official publication dates (fred/release/dates).

        Same conventions as ``fetch_vintage_dates`` (asc, limit=10000,
        optional realtime window, live-only, deduped ascending dates). Each
        provider entry is ``{"release_id": ..., "date": "YYYY-MM-DD"}``; the
        date is the official calendar publication DATE (date precision only
        - the provider publishes dates, not timestamps).
        """
        if (
            not isinstance(release_id, int)
            or isinstance(release_id, bool)
            or release_id <= 0
        ):
            raise ConnectorError("release_id must be a positive integer")
        code = f"release:{release_id}"
        self._require_live(code)
        params: dict[str, str] = {
            "release_id": str(release_id),
            "api_key": self._api_key or "",
            "file_type": "json",
            "sort_order": "asc",
            "limit": str(_METADATA_LIMIT),
        }
        if realtime_start is not None:
            params["realtime_start"] = realtime_start.isoformat()
        if realtime_end is not None:
            params["realtime_end"] = realtime_end.isoformat()
        doc = self._get_metadata_json(
            self._metadata_url(_RELEASE_DATES_PATH), params, code
        )
        entries = doc.get("release_dates")
        if not isinstance(entries, list):
            raise ConnectorError(f"{code}: response has no release_dates list")
        dates: list[Any] = []
        for entry in entries:
            if not isinstance(entry, dict) or "date" not in entry:
                raise ConnectorError(f"{code}: malformed release_dates entry {entry!r}")
            dates.append(entry["date"])
        return _parse_iso_date_list(dates, code, "release_dates")

    def fetch_series_release(self, series_id: str) -> dict:
        """Identify the release a series belongs to (fred/series/release).

        Returns ``{"release_id": int, "name": str, "press_release": bool,
        "link": str | None}`` for the FIRST release (ascending release_id).
        No releases -> ConnectorError("no_release_evidence: ..."). Live-only.
        This is the authoritative series->release membership statement the
        import layer uses to pick the official calendar (release 53 for
        GDPC1).
        """
        if not series_id or not series_id.strip():
            raise ConnectorError("series_id must be non-empty")
        self._require_live(series_id)
        params: dict[str, str] = {
            "series_id": series_id,
            "api_key": self._api_key or "",
            "file_type": "json",
            "sort_order": "asc",
        }
        doc = self._get_metadata_json(
            self._metadata_url(_SERIES_RELEASE_PATH), params, series_id
        )
        releases = doc.get("releases")
        if not isinstance(releases, list):
            raise ConnectorError(f"{series_id}: response has no releases list")
        if not releases:
            raise ConnectorError(
                f"no_release_evidence: {series_id} maps to no FRED release"
            )
        first = releases[0]
        try:
            return {
                "release_id": int(first["id"]),
                "name": str(first["name"]),
                "press_release": bool(first["press_release"]),
                "link": first.get("link") or None,
            }
        except (KeyError, TypeError, ValueError) as exc:
            raise ConnectorError(
                f"{series_id}: malformed release entry {first!r}"
            ) from exc
