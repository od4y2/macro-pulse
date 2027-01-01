"""One- and two-file offline verification against the native Python exports."""

import json
from base64 import b64decode
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest
from web import review
from web.tests.test_research_web import row, study

pytest_plugins = ["web.tests.test_research_web"]


def package(data, **settings):
    return b64decode(study(data, **settings)["downloads"]["research.zip"])


@pytest.mark.parametrize("n", [0, 1, 2, 3, 4])
@pytest.mark.parametrize("constant", [None, "unemployment_rate", "cpi_inflation"])
def test_minimum_pairs_across_views_and_unmodified_archive(batch, n, constant):
    for point in batch.rows:
        if point["indicator_id"] == constant and point["value"] is not None:
            point["value"] = 0.1
    data = study(batch, start="1990-01-01", end=f"{1994 + n}-12-31")
    downloads = data["downloads"]
    raw = b64decode(downloads["research.zip"])
    archive = ZipFile(BytesIO(raw))
    result = review.inspect(raw, report=True)
    html = result["html"]
    assert archive.read("regression.csv").decode() == downloads["regression.csv"]
    assert result["run"]["sample_id"] == data["sampleId"]
    assert n == result["run"]["pairs"] == len(data["points"])
    assert result["run"]["slope"] == data["fit"]["slope"]
    show = n >= 3 and not constant
    assert (data["line"] is not None) == show
    assert ("<polyline" in html) == show
    assert ("每增加 1 个 X 单位" in html) == show
    for key in ("slope", "intercept", "pearson_r", "r_squared"):
        assert (data["fit"][key] is not None) == show
    if not show:
        assert all(item["slope"] is None for item in data["inference"]["table"])
        assert "仅展示观测值" in html
    if n == 2 and not constant:
        assert "2,insufficient_df,1.0,1.0,1.0,1.0" in downloads["regression.csv"]


def test_windows_use_their_own_observations(batch):
    data = study(batch, windows="1995-1996,1997-2002,2004-2008")
    assert data["fit"]["slope"] is not None
    first, second, _ = data["windows"]
    assert first["n"] == 2 and first["slope"] is first["r_squared"] is None
    assert second["n"] == 6 and second["slope"] is not None
    result = review.inspect(b64decode(data["downloads"]["research.zip"]), report=True)
    assert "<td>1995–1996</td><td>2</td><td>—</td><td>—</td>" in result["html"]


def test_verified_report_and_identity(batch):
    raw = package(batch)
    manifest = json.loads(ZipFile(BytesIO(raw)).read("manifest.json"))
    result = review.inspect(raw, report=True)
    summary = result["run"]
    assert summary["pairs"] == 29
    assert summary["slope"] == study(batch)["fit"]["slope"]
    for key in ("sample_id", "research_run_id"):
        assert summary[key] == manifest[key]
        assert summary[key] in result["html"]
    assert "default-src 'none'" in result["html"]
    assert "不能推断因果" in result["html"]
    assert "<script" not in result["html"]
    assert review.inspect(raw, raw)["comparison"]["same_run"]


def test_compare_and_refuse_incompatible(batch):
    raw = package(batch)
    batch.rows[0]["value"] += 1
    other = package(batch, start="1995-01-01", end="2023-01-01")
    diff = review.inspect(raw, other)["comparison"]
    assert not diff["same_sample"]
    assert diff["pairs"]["values_changed"] == 1
    assert diff["pairs"]["removed"] == 1
    assert diff["conditions"] == ["date_range"]
    assert diff["changes"][0]["key"] == ("USA", "1995-01-01", "1995-01-01")
    assert diff["changes"][0]["before"] == [1, 2]
    assert diff["changes"][0]["after"] == [2, 2]
    assert diff["changes"][1]["after"] is None
    diff = review.inspect(raw, package(batch, lag="1"))["comparison"]
    assert "lag_steps" in diff["incompatible_fields"]
    assert "pairs" not in diff


def test_verified_check_selection_does_not_change_benchmark(batch):
    fixture = json.loads(Path(__file__).with_name("mp313.json").read_text())
    batch.rows = [
        r
        for year, x, y in fixture["fixtures"]["china"]["rows"]
        for r in (row("unemployment_rate", year, x), row("cpi_inflation", year, y))
    ]
    raw = package(batch)
    reference = review.inspect(raw)["runs"][0]
    for view in ("all", "marked", "later"):
        result = review.inspect(raw, report=True, view=view)
        assert result["run"] == reference and result["view"] == view
        html = result["html"]
        assert "1993、1994、1995" in html and "共排除 5 组" in html
        for n, r in ((35, "-0.500"), (32, "-0.209"), (30, "0.018")):
            assert f"<td>{n}</td><td>{r}</td>" in html
        assert ("当前探索性对照" in html) == (view != "all")
        if view != "all":
            assert html.split("</figure>")[0].count("<circle ") == (
                32 if view == "marked" else 30
            )
    with pytest.raises(ValueError):
        review.inspect(raw, report=True, view="marked; r=999")
    with pytest.raises(ValueError):
        review.inspect(raw, view="later")
    with pytest.raises(ValueError):
        review.inspect(
            package(batch, start="2018-01-01", end="2025-01-01"),
            report=True,
            view="later",
        )


def test_revision_without_changed_observations(batch):
    first = package(batch)
    batch.revision = "another-upstream-revision"
    diff = review.inspect(first, package(batch))["comparison"]
    assert diff["same_snapshot"] is False
    assert diff["changes"] == []
    assert diff["pairs"]["values_changed"] == 0


def test_verified_cross_section_keeps_all_omissions(batch):
    fixture = json.loads(Path(__file__).with_name("mp313.json").read_text())
    cross = fixture["fixtures"]["cross2024"]["rows"]
    batch.countries = {iso: iso for iso, _, _ in cross}
    batch.rows = [
        {**r, "country_iso3": iso}
        for iso, x, y in cross
        for r in (
            row("internet_users_pct", 2024, x),
            row("account_ownership_pct", 2024, y),
        )
    ]
    raw = package(
        batch, mode="cross_section", x="internet_users_pct", y="account_ownership_pct"
    )
    report = review.inspect(raw, report=True)["html"]
    assert report.count("去掉 ") == 10
    assert "IND（r = 0.625）" in report and "MEX（r = 0.622）" in report
    with pytest.raises(ValueError):
        review.inspect(raw, report=True, view="marked")


def test_reject_modified_or_incomplete(batch, monkeypatch):
    raw = package(batch)
    broken = BytesIO()
    with ZipFile(BytesIO(raw)) as src, ZipFile(broken, "w") as dst:
        for key in src.namelist():
            dst.writestr(
                key, src.read(key) + (b"!" if key == "regression.csv" else b"")
            )
    for payload in (broken.getvalue(), raw[:40], b"", b"invalid"):
        with pytest.raises(ValueError):
            review.inspect(raw, payload)
        with pytest.raises(ValueError):
            review.inspect(payload, report=True)
    with pytest.raises(ValueError):
        review.inspect(raw, raw, report=True)
    monkeypatch.setattr(review, "LIMIT", len(raw) - 1)
    with pytest.raises(ValueError):
        review.inspect(raw)


def test_pdf_requires_verified_zip_and_returns_matching_ids(batch, monkeypatch):
    from email.message import Message
    from unittest.mock import Mock

    from web import research_pdf
    from web.server import WorkspaceRequest

    raw = package(batch)
    manifest = json.loads(ZipFile(BytesIO(raw)).read("manifest.json"))
    run = manifest["research_run_id"]
    sample = manifest["sample_id"]
    pdf = b"%PDF-1.7\n%%EOF\n"
    printer = Mock(return_value=pdf)
    monkeypatch.setattr(research_pdf, "render", printer)

    def post(data, query="report=pdf", split=None, views=()):
        handler = WorkspaceRequest()
        handler.headers = Message()
        host = "127.0.0.1:5190"
        handler.headers["Origin"] = "http://" + host
        handler.headers["Content-Type"] = "application/octet-stream"
        handler.headers["X-MacroPulse-Intent"] = "review"
        handler.headers["Content-Length"] = str(len(data))
        for view in views:
            handler.headers["X-MacroPulse-View"] = view
        if split is not None:
            handler.headers["X-MacroPulse-Split"] = str(split)
        handler.read_upload = Mock(return_value=data)
        handler.respond = Mock()
        handler.review_request(host, query)
        return handler.respond.call_args.args

    assert post(b"")[0] == 400
    assert post(raw[:40])[0] == 422
    assert post(raw + raw, split=len(raw))[0] == 422
    with monkeypatch.context() as limit:
        limit.setattr(review, "LIMIT", len(raw) - 1)
        assert post(raw)[0] == 413
    assert post(raw, "report=unknown")[0] == 400
    assert post(raw, views=["all", "marked"])[0] == 400
    assert post(raw, views=["unknown"])[0] == 400
    assert post(raw, "", views=["later"])[0] == 400
    assert json.loads(post(raw, "report=1", views=["later"])[1])["view"] == "later"
    assert sample in json.loads(post(raw, "report=1")[1])["html"]
    printer.assert_not_called()
    status, body, headers = post(raw)
    assert (status, body) == (200, pdf)
    assert headers["Content-Type"] == "application/pdf"
    assert headers["Cache-Control"] == "no-store"
    assert headers["X-MacroPulse-Run"] == run
    assert headers["X-MacroPulse-Sample"] == sample
    assert (
        headers["Content-Disposition"]
        == f'attachment; filename="MacroPulse-{run[:12]}.pdf"'
    )
    html = printer.call_args.args[0]
    assert sample in html and run in html and "复核记录" in html
    assert post(raw, views=["later"])[2]["X-MacroPulse-View"] == "later"
    assert "当前探索性对照" in printer.call_args.args[0]
    printer.side_effect = research_pdf.RenderError
    assert post(raw)[0] == 503
    assert json.loads(post(raw, "report=1")[1])["html"] == html


def test_renderer_rejects_bad_output_and_handles_missing_executable(monkeypatch):
    from unittest.mock import Mock

    from web import research_pdf

    for data in (b"<!DOCTYPE html>", b"%PDF-1.7\n"):
        monkeypatch.setattr(
            research_pdf.subprocess, "run", Mock(return_value=Mock(stdout=data))
        )
        with pytest.raises(research_pdf.RenderError):
            research_pdf.render("test")
    missing = Mock(side_effect=FileNotFoundError)
    monkeypatch.setattr(research_pdf.subprocess, "run", missing)
    with pytest.raises(research_pdf.RenderError):
        research_pdf.render("test")
    assert 0 < missing.call_args.kwargs["timeout"] < 45


def test_streamed_review_requires_unambiguous_headers(batch):
    from types import SimpleNamespace

    from starlette.applications import Starlette
    from starlette.routing import Route
    from starlette.testclient import TestClient
    from web.combined import workspace

    app = Starlette(routes=[Route("/api/review", workspace, methods=["POST"])])
    app.state.workspace = SimpleNamespace(server_port=5190)
    origin = "http://127.0.0.1:5190"
    raw = package(batch)
    headers = [
        ("Origin", origin),
        ("Content-Type", "application/octet-stream"),
        ("X-MacroPulse-Intent", "review"),
        ("X-MacroPulse-Split", str(len(raw))),
    ]
    with TestClient(app, base_url=origin) as client:

        def post(*extra):
            return client.post(
                "/api/review", headers=headers + list(extra), content=raw + raw
            )

        assert post(("x-MacroPulse-Intent", "calculate")).status_code == 403
        assert post(("Content-Type", "application/json")).status_code == 403
        assert post(("x-macropulse-split", "2")).status_code == 400
        assert post().json()["comparison"]["same_run"]
