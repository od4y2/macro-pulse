"""Offline report boundaries and consistency with a downloaded archive."""

import sys
from dataclasses import replace
from html.parser import HTMLParser
from pathlib import Path

import pytest
import test_r12_trace as fixtures

from macropulse.views.regression import research_archive

# Plain pytest omits the project root. Limit the path change to these imports.
with pytest.MonkeyPatch.context() as _paths:
    _paths.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    from scripts.research_report import main, render
    from scripts.verify_research import verify


class Inspect(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        assert not any(k.startswith("on") or k in {"src", "href"} for k, _ in attrs)


def bundle(tmp_path, *, empty=False, flat=False):
    x, y = fixtures.sample_inputs()
    for row in x:
        if empty:
            row.update(value=None, missing_reason="gap")
        if flat:
            row.update(value=2.0, missing_reason=None)
    path = tmp_path / "research.zip"
    path.write_bytes(research_archive(*fixtures.exports(x, y)))
    return path


def test_report_from_verified_download(tmp_path):
    run = verify(bundle(tmp_path))
    page = render(run)
    assert page == render(run)
    tags = Inspect(page).tags
    assert tags.count("circle") == 3 and tags.count("polyline") == 1
    assert tags.count("table") == 2 and "2001–2002" in page
    assert run.sample_id in page and run.run_id in page
    assert "world_bank / x" in page and "isolated:7" not in page
    assert "回归斜率<b>2</b>" in page and "x_missing × 1" in page
    assert "default-src 'none'" in page and "@media print" in page
    assert "script" not in tags and "img" not in tags


@pytest.mark.parametrize("kind", ["empty", "flat"])
def test_no_invented_estimate(tmp_path, kind):
    run = verify(bundle(tmp_path, **{kind: True}))
    page = render(run)
    assert "无法估计斜率" in page and "<polyline" not in page
    assert Inspect(page).tags.count("circle") == (4 if kind == "flat" else 0)
    assert ("<svg" in page) == (kind == "flat")


def test_hostile_archive_fields(tmp_path):
    run = verify(bundle(tmp_path))
    marker = '</title><script>alert(42)</script><img src="bad">'
    sample = replace(run.sample, x_indicator=marker)
    window = replace(
        run.windows[0], window=replace(run.windows[0].window, label=marker)
    )
    page = render(
        replace(
            run,
            sample=sample,
            windows=(window,),
            x_sources=(marker,),
            y_sources=(),
            snapshot=None,
        )
    )
    assert "&lt;script&gt;" in page and marker not in page
    assert "数据库版本未记录" in page and "未提供可显示的来源编号" in page
    assert not set(Inspect(page).tags).intersection({"script", "img"})


def test_never_overwrite_or_render_a_broken_zip(tmp_path, monkeypatch):
    path = bundle(tmp_path)
    out = tmp_path / "report.html"
    monkeypatch.setattr(sys, "argv", ["report", str(path), str(out)])
    assert main() == 0
    assert out.read_text() == render(verify(path))
    out.write_text("prior work")
    with pytest.raises(SystemExit):
        main()
    assert out.read_text() == "prior work"
    path.write_bytes(b"broken")
    new = tmp_path / "second.html"
    monkeypatch.setattr(sys, "argv", ["report", str(path), str(new)])
    with pytest.raises(SystemExit):
        main()
    assert not new.exists()


def test_zoom_keeps_full_fit_and_ties(tmp_path):
    from scripts.research_report import _detail

    point = verify(bundle(tmp_path)).sample.points[0]
    rows = tuple(replace(point, y_value=v) for v in [0, 0, *range(1, 18), 2000])
    markup = _detail(rows, "X", "Y")
    assert Inspect(markup).tags.count("circle") == 19
    assert "省略 1 个点" in markup and "全部 20 对" in markup
    assert "<polyline" not in markup
    assert not _detail(rows[:-1], "X", "Y")
