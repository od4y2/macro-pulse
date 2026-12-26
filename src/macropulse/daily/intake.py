"""One bounded GET-only pass. Sources fail independently."""

from __future__ import annotations

import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from os import environ
from urllib.parse import urlsplit
from xml.etree.ElementTree import ParseError

import httpx

from . import china, cross, ledger, sources

NAMES = {"nbs": "国家统计局", **sources.SOURCES, **cross.SOURCES}
if environ.get("MACROPULSE_DAILY_BOE") != "1":
    NAMES.pop("boe")
for source in ("ndrc", "usdebt"):
    if environ.get("MACROPULSE_DAILY_" + source.upper(), "1") != "1":
        NAMES.pop(source)
HOSTS = {
    "www.stats.gov.cn",
    "www.ndrc.gov.cn",
    "home.treasury.gov",
    "www.federalreserve.gov",
    "www.ecb.europa.eu",
    "www.boj.or.jp",
    "www.bankofengland.co.uk",
    "www.bis.org",
    "markets.newyorkfed.org",
    "api.bls.gov",
}
MAX_BYTES = 2_000_000


def fetch(url: str) -> bytes:
    """Don't follow redirects, attach credentials or act on untrusted page text."""
    u = urlsplit(url)
    if u.scheme != "https" or u.netloc not in HOSTS or "\\" in url:
        raise ValueError("unapproved endpoint")
    for attempt in range(2):
        try:
            start = time.monotonic()
            with httpx.stream(
                "GET",
                url,
                headers={
                    "User-Agent": "MacroPulse/0.1.9 (local economic research, daily)"
                },
                timeout=10,
                follow_redirects=False,
            ) as r:
                if r.status_code in (502, 503, 504) and not attempt:
                    time.sleep(1)
                    continue
                r.raise_for_status()
                body = bytearray()
                for chunk in r.iter_bytes(chunk_size=32768):
                    if (
                        len(body) + len(chunk) > MAX_BYTES
                        or time.monotonic() - start > 20
                    ):
                        raise ValueError("limit")
                    body.extend(chunk)
                if not body or b"<!ENTITY" in body.upper():
                    raise ValueError("unexpected response")
                return bytes(body)
        except httpx.TransportError as e:
            if attempt:
                raise OSError("request failed") from e
            time.sleep(1)
        except httpx.HTTPError as e:
            raise OSError("response unavailable") from e
    raise OSError("unavailable")


def one(key, get, cutoff):
    info = {"key": key, "name": NAMES[key], "status": "正常", "count": 0, "detail": ""}
    requests = 0

    def limited(url):
        nonlocal requests
        if requests >= 9:
            raise OSError("request limit")
        if requests and get is fetch:
            time.sleep(0.45)
        requests += 1
        return get(url)

    try:
        if key == "nbs":
            rows, notes = china.collect(limited, cutoff)
        elif key in cross.SOURCES:
            rows, notes = cross.collect(key, limited, cutoff), []
        else:
            rows, notes = sources.collect(key, limited, cutoff), []
        by_id = {}
        excluded = Counter()
        for row in rows:
            if row["source"] != key or row["kind"] not in (
                "library",
                "major",
                "signal",
            ):
                raise ValueError("source mismatch")
            date.fromisoformat(row["day"])
            reason = ledger.exclusion(row, cutoff)
            if reason:
                excluded[reason] += 1
                continue
            if row["id"] in by_id and by_id[row["id"]] != row:
                raise ValueError("unresolved conflicting entries")
            by_id[row["id"]] = row
        if excluded:
            info["excluded"] = dict(excluded)
        if not by_id:
            raise ValueError("no usable entries")
        rows = [
            dict(row, source_role=ledger.source_role(row)) for row in by_id.values()
        ]
        notes = list(
            dict.fromkeys([*notes, *(r["warning"] for r in rows if r.get("warning"))])
        )
        newest = max(row["day"] for row in rows)
        days = (cutoff.astimezone(china.SH).date() - date.fromisoformat(newest)).days
        if days > {
            "nyfed": 6,
            "fx": 6,
            "ust": 6,
            "bls": 55,
            "nbs": 16,
            "boe": 90,
            "usdebt": 110,
            "ndrc": 30,
        }.get(key, 21):
            info["status"] = "滞后"
        elif notes:
            info["status"] = "部分"
        label = "最新观察期末" if key in ("bls", "nyfed", "fx", "ust") else "最近资料"
        info.update(count=len(rows), detail=" · ".join([f"{label} {newest}", *notes]))
    except (
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        OverflowError,
        ParseError,
        OSError,
        httpx.HTTPError,
    ) as exc:
        # Only non-sensitive categories. Exception text can include a URL.
        cause = exc.__cause__ or exc
        if isinstance(cause, httpx.HTTPStatusError):
            detail = f"来源返回 HTTP {cause.response.status_code}"
        elif isinstance(cause, httpx.TimeoutException):
            detail = "来源请求超时"
        elif isinstance(cause, httpx.ConnectError):
            detail = "无法连接来源"
        elif isinstance(exc, (OSError, httpx.HTTPError)):
            detail = "网络或服务异常"
        else:
            detail = "资料为空或格式变化"
        info.update(status="失败", detail=detail)
        rows = []
    return info, rows


def collect(cutoff: datetime, get=fetch, *, recover=()):
    if cutoff.utcoffset() is None:
        raise ValueError("timezone required")
    with ThreadPoolExecutor(max_workers=4) as pool:
        # Probe gaps first. Only if a source has recovered do we reread the
        # remaining feeds and build a coherent edition at the actual cutoff.
        def read(keys):
            return dict(
                zip(keys, pool.map(lambda k: one(k, get, cutoff), keys), strict=True)
            )

        found = read([k for k in NAMES if k in recover])
        if not recover or any(s["status"] == "正常" for s, _ in found.values()):
            found.update(read([k for k in NAMES if k not in found]))
        parts = [found[k] for k in NAMES if k in found]
    return [info for info, _ in parts], [row for _, rows in parts for row in rows]
