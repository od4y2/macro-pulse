"""Complete provider reads. Preserve the exact text of every page in order."""

import json
from collections.abc import Callable

import httpx

from macropulse.connectors.base import ConnectorError, FetchedPoint, http_error

_FORMAT = "macropulse.pages.v1"


def original_pages(payload: str) -> tuple[str, ...]:
    """Unwrap a multi-page archive. A single response stays byte-for-byte intact."""
    doc = json.loads(payload)
    if isinstance(doc, dict) and doc.get("format") == _FORMAT:
        pages = doc.get("pages")
        if (
            not isinstance(pages, list)
            or len(pages) < 2
            or not all(isinstance(p, str) for p in pages)
        ):
            raise ConnectorError("Malformed page archive")
        return tuple(pages)
    return (payload,)


def _number(value) -> int:
    if not str(value).isdecimal():
        raise ConnectorError("Invalid pagination metadata")
    return int(value)


def observations(
    client: httpx.Client,
    url: str,
    params: dict[str, str],
    provider: str,
    code: str,
    parse: Callable[[str, str], list[FetchedPoint]],
) -> tuple[list[FetchedPoint], str]:
    """Fail the entire fetch on drift. Retry policy belongs to the scheduler."""
    pages = []
    points = []
    seen = set()
    expected = None
    query = params.copy()
    for page in range(1, 10001):
        response = client.get(url, params=query)
        if response.status_code != 200:
            raise http_error(response.status_code, provider, code)
        raw = response.text
        chunk = parse(raw, code)
        doc = json.loads(raw)
        meta = doc if provider == "FRED" else doc[0]
        if not isinstance(meta, dict):
            raise ConnectorError(f"{code}: invalid pagination metadata")
        received = len(points) + len(chunk)
        if provider == "FRED":
            offset = _number(meta.get("offset", 0))
            total = _number(meta.get("count", received))
            if offset != len(points) or (
                "count" not in meta and ("offset" in meta or page > 1)
            ):
                raise ConnectorError(f"{code}: inconsistent FRED offset")
            boundary = (total, meta.get("realtime_start"), meta.get("realtime_end"))
            more = received < total
            query["offset"] = str(received)
            for field in ("realtime_start", "realtime_end"):
                if meta.get(field):
                    query.setdefault(field, meta[field])
        else:
            last = _number(meta.get("pages", 1))
            total = _number(meta.get("total", received))
            if (
                _number(meta.get("page", 1)) != page
                or (last < page and (last or total))
                or (last > 1 and "total" not in meta)
            ):
                raise ConnectorError(f"{code}: inconsistent World Bank page")
            boundary = (total, last, meta.get("lastupdated"))
            more = page < last
            query["page"] = str(page + 1)
        if expected is not None and expected != boundary:
            raise ConnectorError(f"{code}: pagination metadata changed")
        expected = boundary
        if (
            received > total
            or (more and (not chunk or received >= total))
            or (not more and received != total)
        ):
            raise ConnectorError(f"{code}: incomplete pagination or inconsistent total")
        for point in chunk:
            key = (point.period, point.vintage)
            if key in seen:
                raise ConnectorError(
                    f"{code}: duplicate observation in provider response"
                )
            seen.add(key)
        pages.append(raw)
        points.extend(chunk)
        if not more:
            return points, raw if page == 1 else json.dumps(
                {"format": _FORMAT, "pages": pages}, separators=(",", ":")
            )
    raise ConnectorError(f"{code}: provider exceeded pagination bound")
