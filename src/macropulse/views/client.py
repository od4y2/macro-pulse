"""Query-service client for the dashboard (unit S14).

A thin typed client over the S13 FastAPI service: one method per endpoint,
transparent pagination (the service caps pages at 500 rows), and explicit
errors - never fabricated rows on failure.

R04 (snapshot consistency): list reads can pin an acquired dataset revision
(``X-Dataset-Revision-Pin`` on EVERY page request); a service whose current
revision differs answers HTTP 409 -> ``DatasetRevisionConflict`` (a
``QueryServiceError`` subclass) BEFORE any rows, so a same-total content
swap can never be served as a complete list.
"""

from __future__ import annotations

import os
from datetime import date
from typing import Any
from urllib.parse import urlparse

import httpx

# Must match the service's MAX_LIMIT (src/macropulse/api/routes.py).
DEFAULT_PAGE_SIZE = 500
DEFAULT_BASE_URL = "http://127.0.0.1:8000"
REQUEST_TIMEOUT = 30.0

# Nested timeout budget (plan D11): the service's LLM call fails at its
# LLM_TIMEOUT_SECONDS (default 240 s) and renders the deterministic
# fallback inside the request, so the client must wait longer than that -
# never abort before the fallback. R03 (S1) lowered the LLM override cap to
# 250 s and bounded the connect/write/pool waits, so the server's nominal
# worst-case LLM budget (250 + 10 + 10 + 5 = 275 s) nests under this 300 s
# client timeout with ~25 s margin for persistence and the fallback;
# tests/test_views.py asserts LLM_TIMEOUT_SECONDS < BRIEFING_TIMEOUT.
# On the cloud host this hop is in-process (loopback), so no external
# proxy sits between the dashboard and the service to cut the wait short.
BRIEFING_TIMEOUT = 300.0

_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def _is_loopback(url: str) -> bool:
    # urlparse().hostname is already lowercase and bracket-free ("::1")
    return (urlparse(url).hostname or "") in _LOOPBACK_HOSTS


class QueryServiceError(RuntimeError):
    """The query service is unreachable or answered with an error."""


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


class DatasetRevisionConflict(QueryServiceError):
    """HTTP 409: the pinned dataset revision no longer matches the service.

    R04 (A4/E4): raised when a request carrying ``X-Dataset-Revision-Pin``
    reaches a service whose current revision differs (a publication landed
    mid-run). The service answers BEFORE any count/rows query with the
    sanitized conflict JSON (``error_code``, ``pinned_revision``,
    ``current_revision``). A subclass of ``QueryServiceError`` so existing
    ``except QueryServiceError`` callers keep working; the dashboard discards
    the ENTIRE batch and offers an explicit fresh run (never a stale render,
    never an automatic retry loop). A logical error - never retried.
    """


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
        headers: dict[str, str] | None = None,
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
        extra = self._retries if retries is None else retries
        retryable = method.upper() == "GET"
        attempts = (extra + 1) if retryable else 1
        for attempt in range(attempts):
            with httpx.Client(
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
            if path == "/dataset-revision" and response.status_code == 404:
                raise LegacyRevisionUnavailable("Revision endpoint not available")
            if response.status_code != 200:
                message = (
                    f"{method} {path} -> HTTP {response.status_code}: "
                    f"{response.text[:200]}"
                )
                if response.status_code == 409:
                    # R04: the pinned dataset revision conflicts with the
                    # service's current revision. Same stable message shape
                    # (the body is the sanitized conflict JSON, excerpted to
                    # <=200 chars as today); a logical error, never retried.
                    raise DatasetRevisionConflict(message)
                raise QueryServiceError(message)
            return response
        # Unreachable: the loop either returns or raises above.
        raise QueryServiceError(f"query service unreachable at {self._base_url}")

    def _get(self, path: str, params: dict[str, str]) -> Any:
        return self._request("GET", path, params=params).json()

    def _get_all(
        self,
        path: str,
        params: dict[str, str],
        *,
        identity_keys: tuple = (),
        revision: str | None = None,
    ) -> list[dict]:
        """GET every page of a list endpoint: a COMPLETE VERIFIED list or raise.

        R02 (audit A1): the legacy loop broke on an empty page BEFORE consulting
        the announced total, so a stream that announced 101 rows but served 100
        then an empty page silently returned a 100-row partial. Now the total is
        pinned from page one's ``X-Total-Count`` and every page is verified
        against it; any violation raises ``QueryServiceError`` and the whole
        accumulator is discarded (never a partial list, never a failure sentinel
        - ``st.cache_data`` stores no exceptions, so a raising read re-executes).

        Protocol (contract section 3):
        - ``X-Total-Count`` is parsed once from page one (one nonnegative int)
          and required to EQUAL that pin on every later page (drift -> raise).
        - ``offset`` advances by the ACTUAL page length until it equals the
          pinned total exactly; an early empty page, an oversized page, an
          overrun ("more rows"), or a non-list body all raise.
        - Identity collisions (per ``identity_keys``) across ALL pages raise.
        - ``X-Dataset-Revision`` response verification (R02, UNCHANGED): pinned
          from page one if present, and a later change/disappearance (or an
          appearance after an unpinned page one) raises.
        - R04 request pin: when ``revision`` is given, EVERY page request
          (including page one) carries ``X-Dataset-Revision-Pin: <revision>``.
          A service whose current revision differs answers HTTP 409 ->
          ``DatasetRevisionConflict`` BEFORE any count/rows query, so a
          same-total content swap (undetectable by the count alone) is
          rejected and the whole batch discarded. Without a revision the
          wire behavior is exactly the R02 one (old clients never 409).

        Pagination logical errors (and a 409 revision conflict) are NOT
        transport errors: ``_request``'s bounded GET retry (U02) is unchanged
        and never retries them.
        """
        rows: list[dict] = []
        seen: set[tuple] = set()
        offset = 0
        # Pinned from page one's X-Total-Count before it is ever read; 0 is a
        # placeholder the first-page branch always overwrites (or returns []).
        expected_total = 0
        response_revision: str | None = None
        first_page = True
        key_names = ", ".join(
            k if isinstance(k, str) else ".".join(k) for k in identity_keys
        )
        # R04: the request pin travels on EVERY page (including page one).
        if revision is not None and not _valid_revision(revision):
            raise QueryServiceError("Invalid requested dataset revision")
        headers = {"X-Dataset-Revision-Pin": revision} if revision is not None else None
        while True:
            response = self._request(
                "GET",
                path,
                params={
                    **params,
                    "limit": str(self._page_size),
                    "offset": str(offset),
                },
                headers=headers,
            )
            try:
                page = response.json()
            except (ValueError, TypeError) as exc:
                raise QueryServiceError(
                    f"GET {path}: malformed JSON body (could not decode a list)"
                ) from exc
            if not isinstance(page, list):
                raise QueryServiceError(
                    f"GET {path}: malformed body (expected a JSON list)"
                )
            if len(page) > self._page_size:
                raise QueryServiceError(
                    f"GET {path}: oversized page ({len(page)} rows > limit "
                    f"{self._page_size})"
                )

            announced = response.headers.get("X-Total-Count")
            page_revision = response.headers.get("X-Dataset-Revision")
            if revision is not None and page_revision != revision:
                raise DatasetRevisionConflict(
                    f"GET {path}: missing or mismatched dataset revision at offset {offset}"
                )
            if page_revision is not None and not _valid_revision(page_revision):
                raise QueryServiceError(f"GET {path}: invalid dataset revision header")
            # Preserve the historical test transport's unversioned fixture
            # shapes. No real service (even a legacy one) gets this exemption.
            offline_legacy = (
                isinstance(self._transport, httpx.MockTransport)
                and revision is None
                and page_revision is None
            )
            if first_page:
                first_page = False
                if announced is None:
                    if not page and offline_legacy:
                        return []
                    raise QueryServiceError(
                        f"GET {path}: missing X-Total-Count on first page"
                    )
                expected_total = self._parse_total_count(path, announced)
                # Response-revision pin (R02 verification, unchanged): absent
                # on page one -> no response pin (old routes emit none).
                response_revision = page_revision
            else:
                if announced is None:
                    raise QueryServiceError(
                        f"GET {path}: X-Total-Count disappeared at offset "
                        f"{offset} (page one announced {expected_total}); "
                        "count drift"
                    )
                later_total = self._parse_total_count(path, announced)
                if later_total != expected_total:
                    raise QueryServiceError(
                        f"GET {path}: X-Total-Count drift (page one announced "
                        f"{expected_total}, offset {offset} announced "
                        f"{later_total})"
                    )
                if response_revision is None:
                    if page_revision is not None:
                        raise QueryServiceError(
                            f"GET {path}: X-Dataset-Revision appeared at offset "
                            f"{offset} after an unpinned first page "
                            "(revision inconsistency)"
                        )
                elif page_revision is None:
                    raise QueryServiceError(
                        f"GET {path}: X-Dataset-Revision disappeared at offset "
                        f"{offset} (pinned revision lost)"
                    )
                elif page_revision != response_revision:
                    raise QueryServiceError(
                        f"GET {path}: X-Dataset-Revision changed at offset "
                        f"{offset} (dataset revision drift)"
                    )

            if not page:
                if offset < expected_total:
                    # The A1 bug: an empty page before the announced total is
                    # an incomplete retrieval, never a short list.
                    raise QueryServiceError(
                        f"GET {path}: empty page at offset {offset} before the "
                        f"announced total {expected_total} (incomplete retrieval)"
                    )
                # Zero total with an empty first page: a legitimate empty.
                break

            for row in page:
                identity = self._resolve_identity(row, identity_keys)
                if identity is None:
                    if offline_legacy or not identity_keys:
                        continue
                    raise QueryServiceError(f"GET {path}: incomplete row identity")
                for key, value in zip(identity_keys, identity, strict=True):
                    if (
                        not isinstance(value, str)
                        or not value.strip()
                        or value != value.strip()
                    ):
                        raise QueryServiceError(f"GET {path}: invalid identity value")
                    if key in ("iso3", "country_iso3") and len(value) != 3:
                        raise QueryServiceError(f"GET {path}: invalid country identity")
                    if key in ("period", "vintage"):
                        try:
                            if date.fromisoformat(value).isoformat() != value:
                                raise ValueError
                        except ValueError as exc:
                            raise QueryServiceError(
                                f"GET {path}: invalid date identity"
                            ) from exc
                if identity in seen:
                    raise QueryServiceError(
                        f"GET {path}: duplicate identity (collision) on keys "
                        f"[{key_names}]; discarded {len(rows)} accumulated rows"
                    )
                seen.add(identity)
            rows.extend(page)
            offset += len(page)
            if offset > expected_total:
                raise QueryServiceError(
                    f"GET {path}: service returned more rows ({offset}) than "
                    f"announced ({expected_total})"
                )
            if offset == expected_total:
                break
        return rows

    @staticmethod
    def _parse_total_count(path: str, announced: str) -> int:
        """Parse X-Total-Count as exactly one nonnegative integer (section 3.1).

        A malformed (non-integer) or negative value raises; ``int()`` of a huge
        digit string is allowed only if it parses (an unparseable value is
        malformed). The raw header value is never echoed into the message.
        """
        try:
            total = int(announced)
        except (ValueError, TypeError) as exc:
            raise QueryServiceError(
                f"GET {path}: malformed X-Total-Count (expected one nonnegative "
                "integer)"
            ) from exc
        if total < 0:
            raise QueryServiceError(f"GET {path}: negative X-Total-Count ({total})")
        return total

    @staticmethod
    def _resolve_identity(row: Any, identity_keys: tuple) -> tuple | None:
        """Return all requested identity fields or None for an incomplete row."""
        if not identity_keys or not isinstance(row, dict):
            return None
        values: list[Any] = []
        for key in identity_keys:
            if isinstance(key, str):
                if key not in row:
                    return None
                values.append(row[key])
            else:
                node: Any = row
                for part in key:
                    if not isinstance(node, dict) or part not in node:
                        return None
                    node = node[part]
                values.append(node)
        return tuple(values)

    def health(self) -> dict:
        return self._get("/health", {})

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
        return self._get_all(
            "/countries", {}, identity_keys=("iso3",), revision=revision
        )

    def indicators(
        self, module: str | None = None, *, revision: str | None = None
    ) -> list[dict]:
        params = {"module": module} if module else {}
        return self._get_all(
            "/indicators", params, identity_keys=("indicator_id",), revision=revision
        )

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
        return self._get_all(
            "/observations",
            params,
            identity_keys=(
                "indicator_id",
                "country_iso3",
                "period",
                "vintage",
                ("source", "system"),
                ("source", "code"),
                ("source", "role"),
            ),
            revision=revision,
        )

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
        return self._get_all(
            "/metrics",
            params,
            identity_keys=("metric_key", "country_iso3", "period"),
            revision=revision,
        )

    def generate_briefing(
        self, country_iso3: str, *, idempotency_key: str | None = None
    ) -> dict:
        """POST /briefing: one on-demand generation for one country.

        Never cached by the caller's conventions - every call is one real
        generation and one appended ``briefing_runs`` row. The longer
        timeout spans the service-side LLM call; a service-side LLM
        failure still answers 200 with ``status="fallback"``.

        R03 (S1): an explicit ``idempotency_key`` (minted once per deliberate
        UI click) travels as ``X-Idempotency-Key`` so the service deduplicates
        a repeated submit of the SAME intent into one paid reservation. The
        body is unchanged; a paid POST is NEVER retried (retries=0), so a
        transient failure cannot silently bill twice.
        """
        headers = {"X-Idempotency-Key": idempotency_key} if idempotency_key else None
        return self._request(
            "POST",
            "/briefing",
            json={"country_iso3": country_iso3},
            timeout=BRIEFING_TIMEOUT,
            retries=0,  # paid generation: one real call, never retried
            headers=headers,
        ).json()

    def briefing_run(self, run_id: int) -> dict:
        """GET /briefing/{run_id}: the persisted audit record of one run."""
        return self._get(f"/briefing/{run_id}", {})
