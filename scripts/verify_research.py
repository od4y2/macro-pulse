"""Rebuild one MacroPulse research archive offline, or compare two verified runs.

Run from the project root with the matching package installed:
    python -m scripts.verify_research run.zip [later.zip]
The result describes internal consistency only. A ZIP is not a signed source.
"""

from __future__ import annotations

import argparse
import json
import math
import re
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_STORED, BadZipFile, ZipFile

from macropulse.analysis import research
from macropulse.analysis.pair_evidence import visible_fit
from macropulse.views import pairing, regression

_FILES = {"pairs.csv", "regression.csv", "manifest.json"}
_MAX_BYTES = 32 * 1024 * 1024


class InvalidArchive(ValueError):
    """Closed messages only. Never echo untrusted file contents."""


@dataclass(frozen=True)
class VerifiedRun:
    sample: research.PairSample
    fit: research.RegressionFit
    sample_id: str
    run_id: str
    csv_digests: dict[str, str]
    snapshot: str | None
    windows: tuple[research.WindowFit, ...]
    annual_policy: str | None
    x_sources: tuple[str, ...]
    y_sources: tuple[str, ...]
    code_sha: str | None = None

    def summary(self) -> dict:
        fit = visible_fit(self.fit, self.sample.points)
        return {
            "sample_id": self.sample_id,
            "research_run_id": self.run_id,
            "pairs": self.fit.n,
            "exclusions": len(self.sample.exclusions),
            "fit_status": fit.status,
            "slope": fit.slope,
            "snapshot_recorded": bool(self.snapshot),
            "csv_sha256": self.csv_digests,
        }


def _members(path: Path) -> dict[str, bytes]:
    # Read a bounded local file once, never extract paths or open URLs.
    with path.open("rb") as f:
        raw = f.read(_MAX_BYTES + 1)
    if len(raw) > _MAX_BYTES:
        raise InvalidArchive("Archive exceeds the 32 MiB limit")
    with ZipFile(BytesIO(raw)) as z:
        if len(z.infolist()) != 3 or set(z.namelist()) != _FILES:
            raise InvalidArchive("Expected three unique research files")
        if any(
            i.compress_type != ZIP_STORED
            or i.flag_bits & 1
            or i.file_size != i.compress_size
            or i.orig_filename != i.filename
            for i in z.infolist()
        ):
            raise InvalidArchive("Expected an unencrypted MacroPulse export")
        return {name: z.read(name) for name in _FILES}


def _point_key(point: research.PairedPoint) -> tuple[str, str, str]:
    return point.country_iso3, point.y_period, point.x_period


def _sample(data: dict) -> research.PairSample:
    params = dict(data["parameters"])
    if not isinstance(params["countries"], list) or not all(
        isinstance(c, str) for c in params["countries"]
    ):
        raise InvalidArchive("Invalid countries")
    if type(params["lag_steps"]) is not int or params["lag_steps"] < 0:
        raise InvalidArchive("Invalid lag")
    params.pop("annual_policy")
    params["countries"] = tuple(params["countries"])
    if params["date_range"] is not None:
        params["date_range"] = tuple(params["date_range"])
    dual = data["manifest_version"] == 2
    if dual:
        countries = params["countries"]
        yc = params["y_country_iso3"]
        if (
            params["mode"] != "time_series"
            or len(countries) != 1
            or not re.fullmatch("[A-Z]{3}", countries[0])
            or not re.fullmatch("[A-Z]{3}", yc)
            or countries[0] == yc
            or any(row["y_country_iso3"] != yc for row in data["rows"])
            or any(
                row["country_iso3"] != {"x": countries[0], "y": yc}[row["leg"]]
                for row in (*data["exclusions"], *data["aggregation"])
            )
        ):
            raise InvalidArchive("Invalid cross-country axes")
    point_type = research.CrossCountryPoint if dual else research.PairedPoint
    sample_type = research.CrossCountrySample if dual else research.PairSample
    points = tuple(point_type(**row) for row in data["rows"])
    periods = tuple(sorted({p.y_period for p in points}))
    keys = [_point_key(p) for p in points]
    if keys != sorted(set(keys)) or any(
        type(v) not in (float, int) or not math.isfinite(v)
        for p in points
        for v in (p.x_value, p.y_value)
    ):
        raise InvalidArchive("Invalid pair order, duplicate identity or invalid value")
    sample = sample_type(
        **params,
        points=points,
        exclusions=tuple(research.PairExclusion(**e) for e in data["exclusions"]),
        matched_y_periods=periods,
    )
    shared = (
        "mode",
        "frequency",
        "lag_steps",
        "aggregation",
        "x_transform",
        "y_transform",
        "x_unit",
        "y_unit",
    )
    if any(
        any(getattr(sample, field) != getattr(p, field) for field in shared)
        or (sample.countries and p.country_iso3 not in sample.countries)
        for p in points
    ):
        raise InvalidArchive("Pair settings disagree with the sample")
    if research.sample_identity(sample) != data["sample_id"]:
        raise InvalidArchive("Sample identity mismatch")
    return sample


def _verify(files: dict[str, bytes]) -> VerifiedRun:
    raw = files["manifest.json"]
    data = json.loads(raw)
    if (
        data["manifest_version"] not in (1, 2)
        or data["algorithm_version"] != research.ALGORITHM_VERSION
    ):
        raise InvalidArchive("Unsupported research version")
    if data["snapshot"] is not None and not isinstance(data["snapshot"], str):
        raise InvalidArchive("Invalid snapshot")
    sample = _sample(data)
    fit = research.fit_sample(sample)
    if len(data["windows"]) > 64:
        raise InvalidArchive("Too many research windows")
    specs = [research.Window(**item["window"]) for item in data["windows"]]
    windows = research.compare_windows(sample, specs) if specs else ()
    pairs = pairing.pair_export_csv(sample)
    results = regression.regression_export_csv(sample, fit, windows)
    if pairs.encode() != files["pairs.csv"]:
        raise InvalidArchive("Pairs CSV differs from the reconstructed sample")
    if results.encode() != files["regression.csv"]:
        raise InvalidArchive("Regression CSV differs from the recalculated fits")
    policy = data["annual_policy"]
    rebuilt = regression.research_export_manifest(
        sample,
        fit,
        windows,
        snapshot=data["snapshot"],
        code_sha=data["code_sha"],
        pairs_csv=pairs,
        regression_csv=results,
        aggregation_facts=[
            research.AggregationFact(**row) for row in data["aggregation"]
        ],
        annual_policy_facts=research.AnnualPolicyFacts(**policy)
        if policy is not None
        else None,
        x_sources=data["indicators"]["x"]["sources"],
        y_sources=data["indicators"]["y"]["sources"],
    )
    # Matching canonical bytes also rejects duplicate JSON keys, invented
    # fields, altered fit details, dates, hashes or run identifiers.
    if rebuilt.encode() != raw:
        raise InvalidArchive("Canonical manifest mismatch")
    return VerifiedRun(
        sample,
        fit,
        data["sample_id"],
        data["research_run_id"],
        data["csv_sha256"],
        data["snapshot"],
        windows,
        data["parameters"]["annual_policy"],
        tuple(data["indicators"]["x"]["sources"]),
        tuple(data["indicators"]["y"]["sources"]),
        data["code_sha"]
        if isinstance(data["code_sha"], str)
        and re.fullmatch(r"[a-fA-F0-9]{7,64}", data["code_sha"])
        else None,
    )


def verify(path: Path) -> VerifiedRun:
    try:
        return _verify(_members(path))
    except InvalidArchive:
        raise
    except (
        OSError,
        ValueError,
        BadZipFile,
        KeyError,
        TypeError,
        AttributeError,
        ArithmeticError,
        IndexError,
        RecursionError,
        NotImplementedError,
        EOFError,
        RuntimeError,
    ):
        raise InvalidArchive("Unreadable or malformed research archive") from None


def compare(first: VerifiedRun, second: VerifiedRun) -> dict:
    """Distinguish environment changes from revised or newly paired rows."""
    a, b = first.sample, second.sample
    fields = (
        "x_indicator",
        "y_indicator",
        "mode",
        "lag_steps",
        "x_transform",
        "y_transform",
        "aggregation",
        "frequency",
        "x_unit",
        "y_unit",
        "vintage_policy",
    )
    changed = [k for k in fields if getattr(a, k) != getattr(b, k)]
    if getattr(a, "y_country_iso3", None) != getattr(b, "y_country_iso3", None):
        changed.append("y_country_iso3")
    if first.annual_policy != second.annual_policy:
        changed.append("annual_policy")
    result = {
        "same_sources": (first.x_sources, first.y_sources)
        == (second.x_sources, second.y_sources),
        "same_exclusions": a.exclusions == b.exclusions,
        "same_windows": [w.window for w in first.windows]
        == [w.window for w in second.windows],
        "same_sample": first.sample_id == second.sample_id,
        "same_run": first.run_id == second.run_id,
        "same_csv": first.csv_digests == second.csv_digests,
        "same_snapshot": first.snapshot == second.snapshot
        if first.snapshot and second.snapshot
        else None,
        "incompatible_fields": changed,
    }
    if changed:
        return result
    old = {_point_key(p): p for p in a.points}
    new = {_point_key(p): p for p in b.points}
    common = old.keys() & new.keys()
    revised = sum(
        (old[k].x_value, old[k].y_value) != (new[k].x_value, new[k].y_value)
        for k in common
    )
    result["pairs"] = {
        "added": len(new.keys() - old.keys()),
        "removed": len(old.keys() - new.keys()),
        "values_changed": revised,
        "metadata_only": sum(old[k] != new[k] for k in common) - revised,
    }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("later", type=Path, nargs="?")
    args = parser.parse_args()
    try:
        first = verify(args.archive)
        output = {
            "consistent": True,
            "source_authenticated": False,
            "first": first.summary(),
        }
        if args.later:
            second = verify(args.later)
            output.update(second=second.summary(), comparison=compare(first, second))
    except InvalidArchive as err:
        print(json.dumps({"consistent": False, "error": str(err)}))
        return 1
    print(json.dumps(output, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
