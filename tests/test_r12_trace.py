"""Independent R12 sample, presentation and export checks."""

import csv
import hashlib
import io
import json
from zipfile import ZipFile

import pytest
import test_research_lab as lab

from macropulse.analysis import research
from macropulse.analysis.vintage import VintageConflictError
from macropulse.views import assembly as a
from macropulse.views import pairing, regression

dash_env = lab.dash_env

REQUEST = research.ResearchRequest(
    "unemployment_rate",
    "cpi_inflation",
    "time_series",
    0,
    "level",
    "level",
    None,
    None,
    ("USA",),
    None,
)


def row(year, value, leg="x"):
    return {
        "country_iso3": "USA",
        "indicator_id": "unemployment_rate" if leg == "x" else "cpi_inflation",
        "period": f"{year}-01-01",
        "vintage": "2026-01-01",
        "value": value,
        "frequency": "annual",
        "unit": "percent" if leg == "x" else "percent_per_year",
        "quality_grade": "ungraded",
        "evidence_label": "synthetic",
        "missing_reason": "gap" if value is None else None,
        "source": {"system": "world_bank", "code": leg, "role": "primary"},
        "release_time": "2026-01-01",
        "retrieval_time": "2026-01-01",
    }


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"value": 9.0}, "conflicting_values"),
        ({"value": None, "missing_reason": "gap"}, "conflicting_values"),
        ({"unit": "other"}, "mixed_units"),
        (
            {"source": {"system": "fred", "code": "alt", "role": "fallback"}},
            "ambiguous_source",
        ),
    ],
)
def test_r12_ties(change, reason):
    original = row(2020, 1.0)
    other = original | change
    for rows in ([original, other], [other, original]):
        for view in (
            a.comparison_matrix,
            a.chart_traces,
            a.heatmap_matrix,
            a.latest_observed_by_country,
            a.coverage_counts,
            a.common_observed_periods,
        ):
            with pytest.raises(VintageConflictError, match=reason):
                view(rows, ["USA"])
        with pytest.raises(VintageConflictError, match=reason):
            a.common_period_bars(rows, ["USA"], original["period"])
        with pytest.raises(VintageConflictError, match=reason):
            a.country_view_rows(rows)
        with pytest.raises(VintageConflictError, match=reason):
            research.compute_pair_research(REQUEST, rows, [row(2020, 2.0, "y")])
        audit = a.provenance_rows(rows)
        assert len(audit) == 2
        if reason == "ambiguous_source":
            # Raw history keeps both series. Only analysis needs one selected source.
            assert all(r["is_latest_vintage"] for r in audit)
            assert len({r["source"] for r in audit}) == 2
        else:
            assert all(
                not r["is_latest_vintage"] and r["conflict_reason"] == reason
                for r in audit
            )
        assert audit == a.provenance_rows(rows[::-1])


def test_r12_no_resurrection_or_loss():
    old = row(2020, 1.0)
    new = row(2020, None) | {"vintage": "2026-02-01"}
    for rows in ([old, new, dict(new)], [new, dict(new), old]):
        assert a.chart_traces(rows, ["USA"])[0]["ys"] == [None]
        assert a.latest_observed_by_country(rows, ["USA"])["USA"] is None
        assert a.comparison_matrix(rows, ["USA"])[0]["USA"] == "missing (gap)"
        assert [r["is_latest_vintage"] for r in a.provenance_rows(rows)] == [
            False,
            True,
            True,
        ]
    assert len(a.country_view_rows([old, row(2020, 2.0, "y")])) == 2


def sample_inputs():
    return (
        [row(2001 + i, v) for i, v in enumerate([1.0, 2.0, 3.0, None])],
        [row(2001 + i, v, "y") for i, v in enumerate([2.0, 4.0, 6.0, 8.0])],
    )


def exports(x, y):
    result = research.compute_pair_research(REQUEST, x, y)
    sample = result.sample
    windows = regression.compare_windows(
        sample, (regression.Window("early", 2001, 2002),)
    )
    pairs = pairing.pair_export_csv(sample)
    fit = regression.regression_export_csv(sample, result.fit, windows)
    manifest = regression.research_export_manifest(
        sample,
        result.fit,
        windows,
        snapshot="isolated:7",
        pairs_csv=pairs,
        regression_csv=fit,
        x_sources=result.x_sources,
        y_sources=result.y_sources,
    )
    return pairs, fit, manifest


def test_r12_archive():
    x, y = sample_inputs()
    pairs, fit, manifest = exports(x, y)
    archive = regression.research_archive(pairs, fit, manifest)
    assert archive == regression.research_archive(*exports(x[::-1], y[::-1]))
    with ZipFile(io.BytesIO(archive)) as z:
        assert z.namelist() == ["pairs.csv", "regression.csv", "manifest.json"]
        assert z.read("manifest.json") == manifest.encode()
        m = json.loads(manifest)
        for key, expected in [("pairs", pairs), ("regression", fit)]:
            data = z.read(key + ".csv")
            assert data == expected.encode()
            assert hashlib.sha256(data).hexdigest() == m["csv_sha256"][key]
    for bad in ((pairs + "x", fit, manifest), (pairs, fit + "x", manifest)):
        with pytest.raises(ValueError):
            regression.research_archive(*bad)
    assert m["snapshot"] == "isolated:7"
    assert [(e["y_period"], e["reason"]) for e in m["exclusions"]] == [
        ("2004-01-01", "x_missing")
    ]
    assert [(r["x_value"], r["y_value"]) for r in m["rows"]] == [(1, 2), (2, 4), (3, 6)]
    params = dict(m["parameters"])
    params.pop("annual_policy")
    canonical = json.dumps(
        {"parameters": params, "rows": m["rows"]},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    assert hashlib.sha256(canonical.encode()).hexdigest() == m["sample_id"]
    assert (
        json.loads(exports([row(2001, 3.5), *x[1:]], y)[2])["sample_id"]
        != m["sample_id"]
    )
    fields = [
        "country_iso3",
        "x_period",
        "y_period",
        "x_value",
        "y_value",
        "x_unit",
        "y_unit",
        "x_vintage",
        "y_vintage",
        "x_evidence_label",
        "y_evidence_label",
        "x_quality_grade",
        "y_quality_grade",
        "x_transform",
        "y_transform",
        "lag_steps",
        "frequency",
        "mode",
        "aggregation",
        "x_aggregation_n",
        "y_aggregation_n",
    ]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(fields)
    for point in m["rows"]:
        writer.writerow([point[f] for f in fields])
    assert buf.getvalue() == pairs
    metrics = [
        "n",
        "status",
        "slope",
        "intercept",
        "pearson_r",
        "r_squared",
        "slope_std_err",
        "slope_ci_low",
        "slope_ci_high",
        "df",
        "ci_level",
    ]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["scope", "label", *metrics, "actual_start_year", "actual_end_year"]
    )
    assert m["fit"]["slope"] == 2 and m["fit"]["intercept"] == 0
    writer.writerow(
        [
            "full",
            "unemployment_rate~cpi_inflation",
            *[m["fit"][k] for k in metrics],
            2001,
            2003,
        ]
    )
    writer.writerow(
        ["window", "early", *[m["windows"][0]["fit"][k] for k in metrics], 2001, 2002]
    )
    assert buf.getvalue() == fit


def test_r12_archive_matches_downloads(dash_env):

    captured = []
    with lab._download_spy(captured):
        app = lab._run_panel(dash_env)
    downloads = {f["file_name"]: f["data"] for f in captured}
    stem = "unemployment_rate-cpi_inflation"
    with ZipFile(io.BytesIO(downloads[f"macropulse-research-{stem}.zip"])) as archive:
        for filename in ("pairs.csv", "regression.csv", "manifest.json"):
            name, ext = filename.split(".")
            data = downloads[f"macropulse-{name}-{stem}.{ext}"]
            assert archive.read(filename) == (
                data.encode() if isinstance(data, str) else data
            )
        manifest = json.loads(archive.read("manifest.json"))
    assert len(manifest["rows"]) == 6
    assert (
        manifest["snapshot"]
        == app.session_state["export-revisions"]["research-lab-archive"]
    )


def test_r12_cache_does_not_store_conflicts(monkeypatch):
    from macropulse.views import fetch
    from macropulse.views.client import QueryServiceError

    calls = []

    class Client:
        def __init__(self, api_url):
            pass

        def observations(self, **options):
            calls.append(options["revision"])
            if len(calls) == 1 or not options.get("latest_vintage"):
                return [row(2020, 1.0), row(2020, 2.0)]
            return [row(2020, float(len(calls)))]

    monkeypatch.setattr(fetch, "QueryServiceClient", Client)
    args = ("http://test", "unemployment_rate", "USA")
    fetch.fetch_observations.clear()
    try:
        with pytest.raises(QueryServiceError, match="conflicting_values"):
            fetch.fetch_observations(*args, revision="before:0")
        for rev, expected in [
            ("before:0", 2.0),
            ("before:0", 2.0),
            ("restored:0", 3.0),
        ]:
            assert fetch.fetch_observations(*args, revision=rev)[0]["value"] == expected
        assert (
            len(
                fetch.fetch_observations(
                    *args, revision="restored:0", vintage_mode="all"
                )
            )
            == 2
        )
        assert calls == ["before:0", "before:0", "restored:0", "restored:0"]
    finally:
        fetch.fetch_observations.clear()


def test_r12_cache_preserves_release_history(monkeypatch):
    from macropulse.views import fetch

    confirmed = row(2020, 1.0) | {
        "release_time": "2026-04-01",
        "retrieval_time": "2026-04-02",
    }
    proxy = row(2020, 2.0) | {
        "vintage": "2026-09-10",
        "release_time": "2026-09-10",
        "retrieval_time": "2026-09-10",
    }

    class Client:
        def __init__(self, api_url):
            pass

        def observations(self, **options):
            return [confirmed, proxy]

    monkeypatch.setattr(fetch, "QueryServiceClient", Client)
    fetch.fetch_observations.clear()
    try:
        rows = fetch.fetch_observations(
            "http://test", "unemployment_rate", "USA", revision="release:1"
        )
        assert rows == [confirmed, proxy]
        assert a.chart_traces(rows, ["USA"])[0]["ys"] == [2.0]
    finally:
        fetch.fetch_observations.clear()
