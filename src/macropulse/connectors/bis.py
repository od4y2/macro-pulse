"""BIS WS_CBPOL connector (unit U15, international policy-rate pilot).

Live by default - the BIS SDMX 3.0 REST API (stats.bis.org/api/v2) is keyless.
Deterministic tests inject an ``httpx.MockTransport``; the parser is shared by
both paths. Mirrors the WorldBankConnector structure (S05).

Provenance notes (traceability):
- Metadata FIRST: ``fetch_metadata()`` resolves dataflow -> DSD -> codelist ->
  coverage before any observation is fetched (U15 contract).
- SDMX-JSON 2.0 layout (U13-verified): ``data.structure`` (SINGULAR - plural
  ``structures`` fails), ``.dimensions.series/.observation``,
  ``.attributes.series/.observation``; ``data.dataSets[0].series`` keyed
  ``"freqIdx:areaIdx"``; observations ``{timeIdx: [value, attrIdx...]}``.
  Codelist items live under ``codes`` (NOT ``items``).
- Query brackets MUST be percent-encoded (literal ``c[REF_AREA]`` -> Tomcat
  400); httpx encodes query-param brackets automatically via ``params={}``.
  Structure endpoints reject ``Accept: application/vnd.sdmx.data+json`` (406);
  we send ``Accept: application/json`` + ``format=sdmx-json`` everywhere.
- The data endpoint needs the explicit dataflow version ``1.0``.
- BIS serves the current snapshot only: ``vintage`` is the retrieval date and
  the frozen pipeline sets ``release_time`` to the retrieval proxy (S06
  snapshot semantics - NOT a claimed official release date).
- Monthly periods are stored as the month start (2024-01 -> 2024-01-01);
  daily periods as the day itself.
- Null observations become explicit missing points (``bis_missing_value``),
  never dropped, never zero-filled.
- Retry boundary: this connector raises ``RetryableFetchError`` for HTTP
  429/5xx (``http_error``) and lets ``httpx.TransportError`` propagate; the
  bounded retry lives in ``ops.retry.fetch_with_retries`` (same boundary as
  the other connectors via ops.refresh - no internal retry, so attempts are
  never multiplied). JSON-decode failures are permanent ``ConnectorError``
  (parse_error category); 4xx are permanent ``ConnectorError``.
- DEU maps to the NATIONAL DE series, which BIS DISCONTINUED at 1998-12
  (verbatim COMPILATION: "From 1 Jan 1999 onwards: the series is discontinued
  as Germany joined the euro area"). The post-1999 applicable jurisdiction is
  the euro area (XM, ECB) - exposed read-only via
  ``fetch_euro_area_definitions()`` and NEVER spliced into the DE series.
  Per-economy definitions live in ``views.international_rates``.
- BIS US is the Fed TARGET mid-point (since 1985-12-19), NOT the FRED
  FEDFUNDS effective rate - never interchangeable.
"""

from __future__ import annotations

import json
import math
import re
from datetime import UTC, date, datetime

import httpx

from macropulse.connectors.base import (
    ConnectorError,
    FetchedPoint,
    FetchedSeries,
    http_error,
)

BIS_BASE_URL = "https://stats.bis.org/api/v2"
BIS_DATAFLOW = "WS_CBPOL"
BIS_DATAFLOW_VERSION = "1.0"  # data endpoint needs the explicit version (U13)
BIS_DSD_ID = "BIS_CBPOL"
BIS_DSD_VERSION = "1.0"
BIS_REF_AREA_CODELIST = "CL_BIS_GL_REF_AREA"
BIS_CODELIST_VERSION = "1.0"
EURO_AREA_REF_AREA = "XM"  # non-panel reference; metadata accessor only

BIS_MISSING_REASON = "bis_missing_value"

# The locked S01 panel -> BIS REF_AREA (ISO2). Verified by scripts/u15_bis_probe.py
# against the codelist names AND the serieskeysonly coverage (each D+M).
# KR is named "Korea" in the BIS codelist (ISO2 KR = Republic of Korea).
ISO3_TO_REF_AREA: dict[str, str] = {
    "USA": "US",
    "CHN": "CN",
    "JPN": "JP",
    "DEU": "DE",
    "GBR": "GB",
    "IND": "IN",
    "BRA": "BR",
    "KOR": "KR",
    "ZAF": "ZA",
    "MEX": "MX",
}

_FREQUENCIES = ("M", "D")
_MONTH_RE = re.compile(r"^(\d{4})-(\d{2})(?:-(\d{2}))?$")
_URN_RE = re.compile(r"([A-Za-z0-9_]+):([A-Za-z0-9_]+)\(([^)]+)\)")


def _parse_urn(urn: str, code: str) -> tuple[str, str]:
    """``urn:...=BIS:BIS_CBPOL(1.0)`` -> ("BIS_CBPOL", "1.0")."""
    tail = str(urn).rsplit("=", 1)[-1]
    m = _URN_RE.match(tail)
    if not m:
        raise ConnectorError(f"{code}: unparseable SDMX structure urn {urn!r}")
    return m.group(2), m.group(3)


def bis_period_to_date(
    period_id: str, frequency: str, code: str = BIS_DATAFLOW
) -> date:
    """SDMX time id -> date. M: ``YYYY-MM`` -> month start; D: ``YYYY-MM-DD``."""
    m = _MONTH_RE.match(str(period_id))
    if not m:
        raise ConnectorError(f"{code}: malformed period {period_id!r}")
    year, month, day = int(m.group(1)), int(m.group(2)), m.group(3)
    if not 1 <= month <= 12:
        raise ConnectorError(f"{code}: malformed period {period_id!r}")
    if frequency == "M":
        if day is not None:
            raise ConnectorError(
                f"{code}: monthly period {period_id!r} must be YYYY-MM"
            )
        return date(year, month, 1)
    if day is None:
        raise ConnectorError(f"{code}: daily period {period_id!r} must be YYYY-MM-DD")
    try:
        return date(year, month, int(day))
    except ValueError as exc:
        raise ConnectorError(f"{code}: malformed period {period_id!r}") from exc


def parse_bis_data(payload: str, code: str = BIS_DATAFLOW) -> list[dict]:
    """Parse an SDMX-JSON 2.0 data response into one entry per series.

    Entry: ``{"dimensions": {dim_id: value_id}, "attributes": {attr_id:
    {"id", "name"}}, "observations": {period_id: raw_value},
    "observation_attributes": {attr_id: {period_id: text}}}``. Attribute
    values keep BOTH id and name verbatim (free-text definitions may live in
    either; no invented labels). Works for ``detail=serieskeysonly`` too
    (no observations). Raises ConnectorError on any structural deviation -
    a response that cannot be trusted is never silently coerced.
    """
    try:
        doc = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise ConnectorError(f"{code}: response is not valid JSON") from exc
    if not isinstance(doc, dict) or "data" not in doc:
        raise ConnectorError(f"{code}: unexpected response structure (no data)")
    data = doc["data"]
    # SINGULAR "structure" is the verified 2.0 shape; plural "structures" fails.
    structure = data.get("structure")
    datasets = data.get("dataSets")
    if not isinstance(structure, dict) or not isinstance(datasets, list):
        raise ConnectorError(f"{code}: missing data.structure/dataSets")
    if len(datasets) != 1:
        raise ConnectorError(
            f"{code}: expected exactly one dataSet, got {len(datasets)}"
        )
    series_dims = structure.get("dimensions", {}).get("series")
    obs_dims = structure.get("dimensions", {}).get("observation")
    if not series_dims or not obs_dims:
        raise ConnectorError(f"{code}: missing series/observation dimensions")
    ser_attrs = structure.get("attributes", {}).get("series", [])
    obs_attrs = structure.get("attributes", {}).get("observation", [])

    entries: list[dict] = []
    for key, ser in (datasets[0].get("series") or {}).items():
        parts = str(key).split(":")
        if len(parts) != len(series_dims):
            raise ConnectorError(
                f"{code}: series key {key!r} does not match dimensions"
            )
        try:
            dims = {
                d["id"]: d["values"][int(parts[i])]["id"]
                for i, d in enumerate(series_dims)
            }
        except (KeyError, IndexError, ValueError, TypeError) as exc:
            raise ConnectorError(f"{code}: malformed series key {key!r}") from exc
        attrs: dict[str, dict] = {}
        ser_idx = ser.get("attributes") or []
        for i, a in enumerate(ser_attrs):
            vals = a.get("values") or []
            idx = ser_idx[i] if i < len(ser_idx) else None
            if idx is not None and idx < len(vals):
                attrs[a["id"]] = {
                    "id": vals[idx].get("id"),
                    "name": vals[idx].get("name"),
                }
        observations: dict[str, object] = {}
        obs_attr_values: dict[str, dict[str, str]] = {}
        for ok, ov in (ser.get("observations") or {}).items():
            try:
                period_id = obs_dims[0]["values"][int(ok)]["id"]
            except (KeyError, IndexError, ValueError, TypeError) as exc:
                raise ConnectorError(
                    f"{code}: malformed observation key {ok!r}"
                ) from exc
            observations[period_id] = ov[0] if ov else None
            for j, a in enumerate(obs_attrs):
                idx = ov[j + 1] if ov and j + 1 < len(ov) else None
                vals = a.get("values") or []
                if idx is not None and idx < len(vals):
                    v = vals[idx]
                    text = v.get("name") or v.get("id") or ""
                    obs_attr_values.setdefault(a["id"], {})[period_id] = text
        entries.append(
            {
                "dimensions": dims,
                "attributes": attrs,
                "observations": observations,
                "observation_attributes": obs_attr_values,
            }
        )
    return entries


def select_bis_series(
    entries: list[dict], ref_area: str, frequency: str, code: str = BIS_DATAFLOW
) -> dict:
    """The ONE entry matching (REF_AREA, FREQ); 0 or 2+ matches is an error."""
    matches = [
        e
        for e in entries
        if e["dimensions"].get("REF_AREA") == ref_area
        and e["dimensions"].get("FREQ") == frequency
    ]
    if not matches:
        raise ConnectorError(
            f"{code}: no {frequency} series for REF_AREA {ref_area} in response"
        )
    if len(matches) > 1:
        raise ConnectorError(
            f"{code}: ambiguous response: {len(matches)} series for "
            f"REF_AREA {ref_area} FREQ {frequency}"
        )
    return matches[0]


def parse_bis_codelist(payload: str, code: str = BIS_DATAFLOW) -> dict[str, str]:
    """REF_AREA codelist: code id -> name. 2.0 items live under ``codes``."""
    try:
        doc = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise ConnectorError(f"{code}: response is not valid JSON") from exc
    try:
        cl = doc["data"]["codelists"][0]
    except (KeyError, IndexError, TypeError) as exc:
        raise ConnectorError(f"{code}: unexpected codelist structure") from exc
    if "codes" not in cl:
        raise ConnectorError(f"{code}: codelist has no 'codes' key (SDMX-JSON 2.0)")
    return {v["id"]: v.get("name", "") for v in cl["codes"]}


def _validate_period_arg(value: str | None, name: str, code: str) -> None:
    if value is None:
        return
    m = _MONTH_RE.match(str(value))
    if not m or not 1 <= int(m.group(2)) <= 12:
        raise ConnectorError(
            f"{code}: {name} must be YYYY-MM or YYYY-MM-DD, got {value!r}"
        )
    if m.group(3) is not None and not 1 <= int(m.group(3)) <= 31:
        raise ConnectorError(
            f"{code}: {name} must be YYYY-MM or YYYY-MM-DD, got {value!r}"
        )


def _definition_entry(entry: dict, ref_area: str, frequency: str) -> dict:
    """Public definition accessor payload built from one parsed series entry."""
    periods = sorted(entry["observations"])
    values = entry["observations"]
    non_null = [p for p in periods if values[p] is not None]
    return {
        "series_id": BIS_DATAFLOW,
        "ref_area": ref_area,
        "frequency": frequency,
        "dimensions": dict(entry["dimensions"]),
        "attributes": {k: dict(v) for k, v in entry["attributes"].items()},
        "first_period": periods[0] if periods else None,
        "last_period": periods[-1] if periods else None,
        "n_observations": len(periods),
        "n_non_null": len(non_null),
        "n_missing": len(periods) - len(non_null),
        "observation_attribute_values": {
            a: sorted(set(texts.values()))
            for a, texts in entry["observation_attributes"].items()
        },
    }


class BisConnector:
    """Fetches BIS WS_CBPOL policy rates, one economy per call.

    ``transport`` lets tests inject an ``httpx.MockTransport``; ``base_url``
    supports offline fixtures. Metadata accessors are separate so callers can
    verify structure/coverage BEFORE fetching data (U15 contract).
    """

    def __init__(
        self,
        base_url: str = BIS_BASE_URL,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._transport = transport

    # --- transport (single attempt; ops.retry is the bounded boundary) ------

    def _get(self, path: str, params: dict, code: str = BIS_DATAFLOW) -> str:
        with httpx.Client(
            transport=self._transport,
            timeout=60.0,
            headers={"Accept": "application/json"},
        ) as client:
            response = client.get(f"{self._base_url}{path}", params=params)
        if response.status_code != 200:
            raise http_error(response.status_code, "BIS", code)
        return response.text

    # --- metadata accessors (metadata-first) ---------------------------------

    def fetch_dataflow(self) -> dict:
        """Dataflow structure: id/version/name/description + resolved DSD."""
        payload = self._get(
            f"/structure/dataflow/BIS/{BIS_DATAFLOW}/latest",
            {"format": "sdmx-json"},
        )
        try:
            doc = json.loads(payload)
            df = doc["data"]["dataflows"][0]
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
            raise ConnectorError(
                f"{BIS_DATAFLOW}: unexpected dataflow structure"
            ) from exc
        dsd_id, dsd_version = _parse_urn(df.get("structure", ""), BIS_DATAFLOW)
        return {
            "id": df["id"],
            "version": df["version"],
            "name": df.get("name"),
            "description": df.get("description"),
            "dsd_id": dsd_id,
            "dsd_version": dsd_version,
        }

    def fetch_dsd(
        self, dsd_id: str = BIS_DSD_ID, dsd_version: str = BIS_DSD_VERSION
    ) -> dict:
        """DSD dimensions (id/position/codelist urn) + attribute ids."""
        payload = self._get(
            f"/structure/datastructure/BIS/{dsd_id}/{dsd_version}",
            {"format": "sdmx-json"},
        )
        try:
            doc = json.loads(payload)
            dsd = doc["data"]["dataStructures"][0]
            comps = dsd["dataStructureComponents"]
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
            raise ConnectorError(f"{BIS_DATAFLOW}: unexpected DSD structure") from exc
        dimensions = [
            {
                "id": d["id"],
                "position": d.get("position"),
                "codelist": d.get("localRepresentation", {}).get("enumeration"),
            }
            for d in comps["dimensionList"]["dimensions"]
        ]
        attributes = [
            {"id": a["id"]}
            for a in comps.get("attributeList", {}).get("attributes", [])
        ]
        return {"dimensions": dimensions, "attributes": attributes}

    def fetch_codelist(
        self,
        codelist_id: str = BIS_REF_AREA_CODELIST,
        version: str = BIS_CODELIST_VERSION,
    ) -> dict[str, str]:
        """REF_AREA codelist (239 codes): id -> name, from the ``codes`` key."""
        payload = self._get(
            f"/structure/codelist/BIS/{codelist_id}/{version}",
            {"format": "sdmx-json"},
        )
        return parse_bis_codelist(payload)

    def fetch_coverage(self) -> dict:
        """Series-key-only coverage over the FULL time range (never one month).

        Returns ``{"series_count", "economies": {ref_area: [freqs]},
        "panel": {iso3: {"ref_area", "present", "frequencies"}}}``.
        """
        payload = self._get(
            f"/data/dataflow/BIS/{BIS_DATAFLOW}/{BIS_DATAFLOW_VERSION}",
            {"detail": "serieskeysonly", "format": "sdmx-json"},
        )
        entries = parse_bis_data(payload)
        economies: dict[str, set] = {}
        for e in entries:
            economies.setdefault(e["dimensions"]["REF_AREA"], set()).add(
                e["dimensions"]["FREQ"]
            )
        panel = {}
        for iso3, area in ISO3_TO_REF_AREA.items():
            freqs = sorted(economies.get(area, set()))
            panel[iso3] = {
                "ref_area": area,
                "present": "M" in freqs,
                "frequencies": freqs,
            }
        return {
            "series_count": len(entries),
            "economies": {a: sorted(f) for a, f in sorted(economies.items())},
            "panel": panel,
        }

    def fetch_metadata(self) -> dict:
        """Metadata-first bundle: dataflow -> DSD -> codelist -> coverage.

        The DSD and codelist ids/versions are RESOLVED from the dataflow/DSD
        urns (not hardcoded) so a provider version bump is followed honestly.
        """
        dataflow = self.fetch_dataflow()
        dsd = self.fetch_dsd(dataflow["dsd_id"], dataflow["dsd_version"])
        ref_area_dim = next(
            (d for d in dsd["dimensions"] if d["id"] == "REF_AREA"), None
        )
        if ref_area_dim is None or not ref_area_dim["codelist"]:
            raise ConnectorError(f"{BIS_DATAFLOW}: DSD has no REF_AREA codelist")
        cl_id, cl_version = _parse_urn(ref_area_dim["codelist"], BIS_DATAFLOW)
        codelist = self.fetch_codelist(cl_id, cl_version)
        coverage = self.fetch_coverage()
        return {
            "dataflow": dataflow,
            "dsd": dsd,
            "codelist": codelist,
            "coverage": coverage,
        }

    # --- data ----------------------------------------------------------------

    def _fetch_data(
        self,
        ref_area: str,
        frequency: str,
        start_period: str | None,
        end_period: str | None,
    ) -> tuple[str, dict]:
        if frequency not in _FREQUENCIES:
            raise ConnectorError(
                f"{BIS_DATAFLOW}: frequency must be one of {_FREQUENCIES}, got {frequency!r}"
            )
        _validate_period_arg(start_period, "start_period", BIS_DATAFLOW)
        _validate_period_arg(end_period, "end_period", BIS_DATAFLOW)
        params: dict[str, str] = {
            "c[REF_AREA]": ref_area,
            "c[FREQ]": frequency,
            "format": "sdmx-json",
        }
        if start_period is not None:
            params["startPeriod"] = start_period
        if end_period is not None:
            params["endPeriod"] = end_period
        # httpx percent-encodes the c[...] brackets (literal brackets -> 400).
        payload = self._get(
            f"/data/dataflow/BIS/{BIS_DATAFLOW}/{BIS_DATAFLOW_VERSION}", params
        )
        entry = select_bis_series(parse_bis_data(payload), ref_area, frequency)
        return payload, entry

    def fetch_policy_rate(
        self,
        country_iso3: str,
        frequency: str = "M",
        start_period: str | None = None,
        end_period: str | None = None,
    ) -> FetchedSeries:
        """One economy's WS_CBPOL policy rate as a governed FetchedSeries.

        ``series_id`` is always "WS_CBPOL" (the catalog source code); the
        economy is carried by ``country_iso3`` and the REF_AREA filter.
        DEU fetches the NATIONAL DE series (discontinued at 1998-12) - the
        euro-area XM series is NEVER spliced in (see module docstring).
        Vintage = retrieval date (snapshot semantics, same as World Bank).
        """
        if (
            len(country_iso3) != 3
            or not country_iso3.isalpha()
            or not country_iso3.isupper()
        ):
            raise ConnectorError(f"invalid ISO3 country code: {country_iso3!r}")
        ref_area = ISO3_TO_REF_AREA.get(country_iso3)
        if ref_area is None:
            raise ConnectorError(
                f"no verified BIS REF_AREA mapping for {country_iso3!r} "
                "(panel mappings are probe-verified, never guessed)"
            )
        retrieval_time = datetime.now(UTC)
        payload, entry = self._fetch_data(ref_area, frequency, start_period, end_period)
        vintage = retrieval_time.date()
        points: list[FetchedPoint] = []
        for period_id in sorted(entry["observations"]):
            period = bis_period_to_date(period_id, frequency)
            raw = entry["observations"][period_id]
            if raw is None:
                points.append(FetchedPoint(period, None, BIS_MISSING_REASON, vintage))
                continue
            try:
                value = float(raw)
            except (TypeError, ValueError) as exc:
                raise ConnectorError(
                    f"{BIS_DATAFLOW}: non-numeric value {raw!r} at {period_id}"
                ) from exc
            if not math.isfinite(value):
                raise ConnectorError(
                    f"{BIS_DATAFLOW}: non-finite value {raw!r} at {period_id}"
                )
            points.append(FetchedPoint(period, value, None, vintage))
        return FetchedSeries(
            system="bis",
            series_id=BIS_DATAFLOW,
            country_iso3=country_iso3,
            evidence_label="real",
            retrieval_time=retrieval_time,
            points=tuple(points),
            raw_payload=payload,
        )

    def fetch_definitions(self, country_iso3: str, frequency: str = "M") -> dict:
        """Source-verification accessor: the series-level BIS attributes.

        Returns dimensions, verbatim attributes (COMPILATION/TITLE/SOURCE_REF/
        UNIT_MEASURE/DECIMALS/... as {"id", "name"} pairs), coverage counts and
        first/last period. Full history (definitions do not depend on a window).
        """
        if country_iso3 not in ISO3_TO_REF_AREA:
            raise ConnectorError(
                f"no verified BIS REF_AREA mapping for {country_iso3!r}"
            )
        ref_area = ISO3_TO_REF_AREA[country_iso3]
        _payload, entry = self._fetch_data(ref_area, frequency, None, None)
        return _definition_entry(entry, ref_area, frequency)

    def fetch_euro_area_definitions(self, frequency: str = "M") -> dict:
        """Euro-area XM definitions (ECB) - READ-ONLY metadata, no import path.

        Documents the applicable jurisdiction for Germany from 1999-01 (the
        DE national series is discontinued). XM is not a panel ISO3, so this
        accessor never produces a FetchedSeries - splicing DE+XM is forbidden.
        """
        _payload, entry = self._fetch_data(EURO_AREA_REF_AREA, frequency, None, None)
        return _definition_entry(entry, EURO_AREA_REF_AREA, frequency)


__all__ = [
    "BIS_BASE_URL",
    "BIS_DATAFLOW",
    "BIS_DATAFLOW_VERSION",
    "BIS_MISSING_REASON",
    "EURO_AREA_REF_AREA",
    "ISO3_TO_REF_AREA",
    "BisConnector",
    "bis_period_to_date",
    "parse_bis_codelist",
    "parse_bis_data",
    "select_bis_series",
]
