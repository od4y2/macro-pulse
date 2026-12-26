"""Query-service client for the dashboard (unit S14).

A thin typed client over the S13 FastAPI service: one method per endpoint,
transparent pagination (the service caps pages at 500 rows), and explicit
errors - never fabricated rows on failure.
"""

from __future__ import annotations

import os
from contextlib import nullcontext
from datetime import date
from typing import Any
from urllib.parse import urlparse
from uuid import uuid4

import httpx

from macropulse.briefing.llm import LLM_TIMEOUT_MAX

# Must match the service's MAX_LIMIT (src/macropulse/api/routes.py).
DEFAULT_PAGE_SIZE = 500
DEFAULT_BASE_URL = "http://127.0.0.1:8000"
REQUEST_TIMEOUT = 30.0

# Give the service time to return a deterministic fallback even when the
# deployment has selected the longest permitted provider read timeout.
BRIEFING_TIMEOUT = LLM_TIMEOUT_MAX + 60.0

_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def _is_loopback(url: str) -> bool:
    # urlparse().hostname is already lowercase and bracket-free ("::1")
    return (urlparse(url).hostname or "") in _LOOPBACK_HOSTS


class QueryServiceError(RuntimeError):
    """The query service is unreachable or answered with an error."""


class RevisionConflict(QueryServiceError):
    """Restart the whole analysis. A partial batch cannot be used."""


DatasetRevisionConflict = RevisionConflict


class LegacyRevisionUnavailable(QueryServiceError):
    """Only the dedicated revision endpoint answered 404; caller decides eligibility."""


def _valid_revision(value: object) -> bool:
    # Revision pins are single opaque, visible ASCII header tokens.
    return (
        isinstance(value, str)
        and bool(value)
        and value.isascii()
        and value.isprintable()
        and " " not in value
        and "," not in value
    )


def _page_total(path: str, response: httpx.Response) -> int | None:
    raw = response.headers.get("X-Total-Count")
    if raw is None:
        return None
    try:
        if not raw.isdecimal():
            raise ValueError
        return int(raw)
    except ValueError as exc:
        raise QueryServiceError(f"GET {path}: invalid X-Total-Count") from exc


_IDENTITY_FIELDS = {
    "/countries": ("iso3",),
    "/indicators": ("indicator_id",),
    "/metrics": ("metric_key", "country_iso3", "period"),
    "/observations": ("indicator_id", "country_iso3", "period", "vintage"),
}


def _row_identity(path: str, row: object) -> tuple[str, ...]:
    """Wire equivalents of the unique keys used by the query service."""
    if path == "/countries" and isinstance(row, str):
        return (row,)  # also support lists of bare country codes
    if isinstance(row, dict):
        parts = tuple(row.get(field) for field in _IDENTITY_FIELDS[path])
        if path == "/observations":
            # A source id resolves to a unique (system, code, role) triple.
            source = row.get("source")
            if not isinstance(source, dict):
                raise QueryServiceError(f"GET {path}: invalid observation source")
            parts += (source.get("system"), source.get("code"), source.get("role"))
        if all(isinstance(part, str) and part.strip() for part in parts):
            if path in ("/metrics", "/observations"):
                try:
                    date.fromisoformat(row["period"])
                    if path == "/observations":
                        date.fromisoformat(row["vintage"])
                except ValueError as exc:
                    raise QueryServiceError(
                        f"GET {path}: invalid date in identity"
                    ) from exc
            return parts
    raise QueryServiceError(f"GET {path}: invalid row identity")


class QueryServiceClient:
    """Fetch typed responses from the MacroPulse query service.

    ``base_url`` defaults to the local service and can be redirected via
    the ``MACROPULSE_API_URL`` environment variable (see ``from_env``);
    ``transport`` lets tests inject an ``httpx.MockTransport``.
    """

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        transport: httpx.BaseTransport | None = None,
        timeout: float = REQUEST_TIMEOUT,
        page_size: int = DEFAULT_PAGE_SIZE,
        retries: int = 1,
        revision: str | None = None,
    ) -> None:
        if not 1 <= page_size <= 500:
            raise ValueError("page_size must be within the service's [1, 500] limit")
        if retries < 0:
            raise ValueError("retries must be >= 0 (a bounded count, never a loop)")
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._page_size = page_size
        self._transport = transport
        # U02: a HARD cap on extra attempts for transient transport failures
        # on idempotent GETs only. 1 = one bounded retry (two attempts total).
        # Non-200 answers and logical errors are surfaced immediately; a paid
        # POST is never retried. There is no backoff loop.
        self._retries = retries
        self.revision = revision

    @property
    def base_url(self) -> str:
        return self._base_url

    @property
    def legacy_allowed(self) -> bool:
        """Explicit deployment opt-in or an injected offline legacy service."""
        return os.environ.get("MACROPULSE_ALLOW_LEGACY_API") == "1" or isinstance(
            self._transport, httpx.MockTransport
        )

    @classmethod
    def from_env(cls, **kwargs: Any) -> QueryServiceClient:
        return cls(os.environ.get("MACROPULSE_API_URL", DEFAULT_BASE_URL), **kwargs)

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, str] | None = None,
        json: dict[str, Any] | None = None,
        timeout: float | None = None,
        retries: int | None = None,
        read_client: httpx.Client | None = None,
    ) -> httpx.Response:
        """One request; transport failures and non-200s become QueryServiceError.

        U02 bounded retry: a transient TRANSPORT failure (connection reset,
        connect/read timeout - ``httpx.TransportError``) on an idempotent GET
        is retried up to ``retries`` extra times (default ``self._retries``),
        a HARD cap with no backoff loop. A non-200 answer or a logical error
        is surfaced immediately (the service's error body is informative); a
        non-GET (the paid ``POST /briefing``) is NEVER retried.
        """
        # Loopback calls must never be routed through a proxy: with
        # trust_env, httpx picks up OS-level proxy settings (on macOS the
        # system-wide proxy, e.g. a local Clash-style listener), which
        # answers loopback destinations with HTTP 502 - the query service
        # never sees the request. Non-loopback base URLs keep the default
        # environment-driven behavior.
        pin = self.revision if path in _IDENTITY_FIELDS or path == "/briefing" else None
        headers = {"X-Dataset-Revision-Pin": pin} if pin else {}
        if pin is not None and not _valid_revision(pin):
            raise QueryServiceError("Invalid revision pin")
        if path == "/briefing" and method == "POST":
            headers["Idempotency-Key"] = str(uuid4())
        extra = self._retries if retries is None else retries
        retryable = method.upper() == "GET"
        attempts = (extra + 1) if retryable else 1
        for attempt in range(attempts):
            with nullcontext(read_client) if read_client is not None else httpx.Client(
                transport=self._transport,
                timeout=self._timeout if timeout is None else timeout,
                trust_env=not _is_loopback(self._base_url),
            ) as client:
                try:
                    response = client.request(
                        method,
                        f"{self._base_url}{path}",
                        params=params,
                        json=json,
                        headers=headers,
                    )
                except httpx.TransportError as exc:
                    # Transient transport failure: retry only a GET, only
                    # while attempts remain; otherwise surface it.
                    if retryable and attempt + 1 < attempts:
                        continue
                    raise QueryServiceError(
                        f"query service unreachable at {self._base_url}: {exc}"
                    ) from exc
                except httpx.HTTPError as exc:
                    # Non-transport HTTP error (e.g. an invalid URL): not a
                    # transient blip, never retried.
                    raise QueryServiceError(
                        f"query service unreachable at {self._base_url}: {exc}"
                    ) from exc
            current = response.headers.get("X-Dataset-Revision")
            if current is not None and not _valid_revision(current):
                raise QueryServiceError("Invalid dataset revision header")
            if (response.status_code == 409 and current) or (
                pin and response.status_code == 200 and pin != current
            ):
                raise RevisionConflict(
                    "Dataset changed during read. Refresh to restart this analysis."
                )
            if path == "/dataset-revision" and response.status_code == 404:
                raise LegacyRevisionUnavailable("Revision endpoint not available")
            if response.status_code != 200:
                raise QueryServiceError(
                    f"{method} {path} -> HTTP {response.status_code}: "
                    f"{response.text[:200]}"
                )
            return response
        # Unreachable: the loop either returns or raises above.
        raise QueryServiceError(f"query service unreachable at {self._base_url}")

    def _get(self, path: str, params: dict[str, str]) -> Any:
        return self._request("GET", path, params=params).json()

    def _get_all(
        self, path: str, params: dict[str, str], revision: str | None = None
    ) -> list[dict]:
        """Read all pages or fail before a partial result reaches the cache."""
        if revision is not None:
            if not _valid_revision(revision):
                raise QueryServiceError("Invalid revision pin")
            self.revision = revision
        initial_pin = self.revision
        try:
            return self._read_pages(path, params)
        except RevisionConflict:
            if initial_pin:
                raise
            self.revision = None
            rows = self._read_pages(path, params)
            if not self.revision:
                raise RevisionConflict("Lost revision while restarting the read")
            return rows

    def _read_pages(self, path, params):
        # A single local panel may span dozens of pages. Keep one connection
        # for that read only. The pin, totals and row checks still run per page.
        if self._transport is None and _is_loopback(self._base_url):
            with httpx.Client(timeout=self._timeout, trust_env=False) as client:
                return self._collect_pages(path, params, client)
        return self._collect_pages(path, params, None)

    def _collect_pages(self, path, params, client):
        rows: list[dict] = []
        seen: set[tuple[str, ...]] = set()
        total = None
        while True:
            response = self._request(
                "GET",
                path,
                params={
                    **params,
                    "limit": str(self._page_size),
                    "offset": str(len(rows)),
                },
                read_client=client,
            )
            revision = response.headers.get("X-Dataset-Revision")
            if rows and revision != self.revision:
                raise RevisionConflict("Inconsistent dataset revision across pages.")
            self.revision = revision
            announced = _page_total(path, response)
            if rows and announced != total:
                raise QueryServiceError(
                    f"GET {path}: X-Total-Count changed during read"
                )
            total = announced
            try:
                page = response.json()
            except ValueError as exc:
                raise QueryServiceError(f"GET {path}: invalid JSON page") from exc
            if not isinstance(page, list):
                raise QueryServiceError(f"GET {path}: expected a list")
            if announced is None and (
                revision is not None
                or not self.legacy_allowed
                or (page and os.getenv("MACROPULSE_ALLOW_LEGACY_API") != "1")
            ):
                raise QueryServiceError(f"GET {path}: missing X-Total-Count")
            received = len(rows) + len(page)
            if total is not None and received > total:
                raise QueryServiceError(
                    f"GET {path}: service returned more rows ({received}) than "
                    f"announced ({total})"
                )
            if len(page) > self._page_size:
                raise QueryServiceError(f"GET {path}: page exceeds requested limit")
            for row in page:
                identity = _row_identity(path, row)
                if identity in seen:
                    raise QueryServiceError(f"GET {path}: duplicate row identity")
                seen.add(identity)
            rows.extend(page)
            if total is None:
                # Compatibility with servers that never send a count.
                if len(page) < self._page_size:
                    return rows
            elif received == total:
                return rows
            elif not page:
                raise QueryServiceError(
                    f"GET {path}: empty page after {received} of {total} rows"
                )

    def health(self) -> dict:
        response = self._request("GET", "/health")
        self.revision = response.headers.get("X-Dataset-Revision")
        return response.json()

    def dataset_revision(self) -> dict:
        """GET /dataset-revision: the service's current dataset revision.

        R04: acquired once per dashboard run BEFORE the first fetch and
        threaded into every list read as the request pin. Plain dict
        ``{"revision", "namespace", "generation"}`` (schemas.py unchanged).
        """
        response = self._request("GET", "/dataset-revision", params={})
        try:
            body = response.json()
        except ValueError as exc:
            raise QueryServiceError("Malformed dataset revision response") from exc
        if isinstance(body, dict):
            revision = body.get("revision")
            namespace = body.get("namespace")
            generation = body.get("generation")
            if (
                _valid_revision(revision)
                and isinstance(namespace, str)
                and namespace
                and type(generation) is int
                and generation >= 0
                and revision == f"{namespace}:{generation}"
                and response.headers.get("X-Dataset-Revision", revision) == revision
            ):
                return body
        raise QueryServiceError("Invalid dataset revision response")

    def diagnostics(self) -> dict:
        """GET /diagnostics: the service's OWN sanitized identity + sentinel.

        R04: the dashboard renders this instead of building any UI engine.
        No client-supplied URL/engine/target - the service exposes only its
        own bound, allowlisted identity (the unchanged ops/db_sentinel
        contract); the sentinel may be omitted with a ``note`` when the
        service cannot resolve its engine.
        """
        return self._get("/diagnostics", {})

    def countries(self, *, revision: str | None = None) -> list[dict]:
        return self._get_all("/countries", {}, revision)

    def indicators(
        self, module: str | None = None, *, revision: str | None = None
    ) -> list[dict]:
        params = {"module": module} if module else {}
        return self._get_all("/indicators", params, revision)

    def observations(
        self,
        indicator_id: str | None = None,
        country_iso3: str | None = None,
        period_start: str | None = None,
        period_end: str | None = None,
        vintage: str | None = None,
        evidence_label: str | None = None,
        quality_grade: str | None = None,
        missing: bool | None = None,
        latest_vintage: bool = False,
        *,
        revision: str | None = None,
    ) -> list[dict]:
        params: dict[str, str] = {}
        if indicator_id is not None:
            params["indicator_id"] = indicator_id
        if country_iso3 is not None:
            params["country_iso3"] = country_iso3
        if period_start is not None:
            params["period_start"] = period_start
        if period_end is not None:
            params["period_end"] = period_end
        if vintage is not None:
            params["vintage"] = vintage
        if evidence_label is not None:
            params["evidence_label"] = evidence_label
        if quality_grade is not None:
            params["quality_grade"] = quality_grade
        if missing is not None:
            params["missing"] = str(missing).lower()
        if latest_vintage:
            params["latest_vintage"] = "true"
        return self._get_all("/observations", params, revision)

    def metrics(
        self,
        metric_key: str | None = None,
        country_iso3: str | None = None,
        period_start: str | None = None,
        period_end: str | None = None,
        *,
        revision: str | None = None,
    ) -> list[dict]:
        params: dict[str, str] = {}
        if metric_key is not None:
            params["metric_key"] = metric_key
        if country_iso3 is not None:
            params["country_iso3"] = country_iso3
        if period_start is not None:
            params["period_start"] = period_start
        if period_end is not None:
            params["period_end"] = period_end
        return self._get_all("/metrics", params, revision)

    def generate_briefing(self, country_iso3: str) -> dict:
        """POST /briefing: one on-demand generation for one country.

        Never cached by the caller's conventions - every call is one real
        generation and one appended ``briefing_runs`` row. The longer
        timeout spans the service-side LLM call; a service-side LLM
        failure still answers 200 with ``status="fallback"``.
        """
        return self._request(
            "POST",
            "/briefing",
            json={"country_iso3": country_iso3},
            timeout=BRIEFING_TIMEOUT,
            retries=0,  # paid generation: one real call, never retried
        ).json()

    def briefing_run(self, run_id: int) -> dict:
        """GET /briefing/{run_id}: the persisted audit record of one run."""
        return self._get(f"/briefing/{run_id}", {})
