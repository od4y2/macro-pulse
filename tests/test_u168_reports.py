"""Independent reconstruction of the four case downloads, using U16.5 fixtures."""

import hashlib
import json
from dataclasses import replace

import pytest
import test_u16_5_research_cases as fixtures

from macropulse.features import research_cases as rc
from macropulse.report.case_export import build_report
from macropulse.report.case_html import render_case


def capture(descriptor, rows, **params):
    result = descriptor.builder(rows, fixtures.META, params=params)
    report = build_report(
        descriptor, result, revision="private-db-revision", code_sha="abcd123"
    )
    assert report == build_report(
        descriptor, result, revision="private-db-revision", code_sha="abcd123"
    )
    data = json.loads(report.sample_json)
    assert (
        data.pop("report_id")
        == hashlib.sha256(
            json.dumps(
                data, sort_keys=True, ensure_ascii=False, separators=(",", ":")
            ).encode()
        ).hexdigest()
    )
    assert "private-db-revision" not in report.sample_json + report.html
    assert report.sample_id in report.html and "<script" not in report.html
    return data, report


def test_case_samples():
    a, _ = capture(rc.PHILLIPS_DESCRIPTOR, fixtures._phillips_rows())
    assert a["fit"]["slope"] == pytest.approx(0.7)
    assert [(p["x"], p["y"]) for p in a["rows"]] == list(
        zip(fixtures.PHILLIPS_X.values(), fixtures.PHILLIPS_Y.values(), strict=True)
    )
    b, _ = capture(rc.GDP_DESCRIPTOR, fixtures._gdp_rows(fixtures.GDP_LEVELS))
    assert any(p["series"] == "USA" and p["y"] == pytest.approx(106) for p in b["rows"])
    c, _ = capture(rc.RATES_DESCRIPTOR, fixtures._rates_fit_rows())
    assert c["rows"][0]["x"] == 2 and c["rows"][0]["x_members"] == 12
    assert c["rows"][0]["y"] == 2.5
    assert all("<" not in name for name in a["sources"])


@pytest.mark.parametrize(
    "cutoff,n", [("2024-04-24", 0), ("2024-04-25", 1), ("2024-05-30", 2)]
)
def test_replay_visibility(cutoff, n):
    data, r = capture(rc.VINTAGE_DESCRIPTOR, fixtures._vintage_rows(), cutoff=cutoff)
    assert len(data["rows"]) == n
    if n < 2:
        assert (
            "22050.3" not in r.html + r.sample_json
            and "2024-05-30" not in r.html + r.sample_json
        )
    else:
        assert data["delta"] == 50.2


def test_changed_selection_and_frozen_download():
    rows = fixtures._phillips_rows()
    d = rc.PHILLIPS_DESCRIPTOR
    result = d.builder(rows, fixtures.META)
    first = build_report(d, result, revision="a")
    prev = first.sample_json
    result.parameters["lag"] = 100
    assert first.sample_json == prev and '"lag":100' not in prev
    second = build_report(
        d, d.builder(rows, fixtures.META, params={"lag_steps": 1}), revision="a"
    )
    assert second.report_id != first.report_id and second.sample_id != first.sample_id
    with pytest.raises(ValueError):
        build_report(rc.RATES_DESCRIPTOR, result)


def test_empty_and_untrusted():
    desc = replace(rc.PHILLIPS_DESCRIPTOR, title="<img src=x onerror=1>")
    data, report = capture(desc, [])
    assert not data["rows"] and not data["sources"]
    assert "<svg" not in report.html and "<img" not in report.html
    extra = ("Audit appendix", lambda d: d["title"])
    out = render_case(data, sections=(extra,))
    assert "Audit appendix" in out and "&lt;img" in out
    with pytest.raises(ValueError):
        render_case(data, sections=(extra, extra))
