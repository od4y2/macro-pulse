"""U14 labels tests (subagent A: views/labels.py U14 append).

Pins the five U14 note constants VERBATIM (evidence/U14/contract.md) and
the three U14 caption functions against HAND-DERIVED display rows. This
file deliberately does NOT import the vintage_archive engine: the caption
inputs are hand-built dicts with the exact pinned keys, so the label
surface is verified independently of the engine (mirrors
tests/test_replay_views.py independence). Every expected string is written
out in full - nothing is read back from the code under test.

Also asserts the append-only boundary: representative U09/U10 pinned
constants stay byte-identical, and the labels module remains
streamlit/plotly-free (pure prose + pure caption functions).

Run:
  env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src \
    ~/venvs/mp-dev/bin/python -m pytest tests/test_u14_labels.py \
    -q -p no:cacheprovider
"""

from __future__ import annotations

import ast
import copy
import inspect
from pathlib import Path

from macropulse.views import labels

JOIN = "  \n"  # the house-style labelled-line join


# --- the five U14 note constants, VERBATIM (contract-pinned) ----------------------


def test_archive_view_note_verbatim() -> None:
    assert labels.ARCHIVE_VIEW_NOTE == (
        "Archive view as of the cutoff: the latest STORED vintage visible at "
        "that date (ALFRED archive visibility). This is an archive view, not a "
        "claim of confirmed public availability - official replay above selects "
        "by confirmed public release."
    )


def test_confirmed_release_note_verbatim() -> None:
    assert labels.CONFIRMED_RELEASE_NOTE == (
        "Confirmed releases for this selection come from the official FRED "
        "release calendar (release 53, Gross Domestic Product) mapped to ALFRED "
        "vintages: a vintage whose date is an official release date carries that "
        "publication DATE. Date precision only - the calendar publishes dates, "
        "not timestamps; stored at midnight UTC and replayed at UTC-day "
        "granularity. Vintages without an official release date stay archive-only."
    )


def test_first_release_marks_note_verbatim() -> None:
    assert labels.FIRST_RELEASE_MARKS_NOTE == (
        "First stored, earliest archive-visible and confirmed first release are "
        "marked separately. First stored is the earliest vintage held in the "
        "database; earliest archive-visible is the earliest ALFRED vintage "
        "carrying the period; confirmed first release is the earliest "
        "official-calendar-mapped publication - never inferred from ingestion."
    )


def test_same_value_note_verbatim() -> None:
    assert labels.SAME_VALUE_NOTE == (
        "Same-value vintages are retained and annotated separately: a "
        "republication with an unchanged value is a genuine zero revision, not a "
        "missing revision."
    )


def test_three_point_note_verbatim() -> None:
    assert labels.THREE_POINT_NOTE == (
        "Three-point comparison: the day before the first confirmed release "
        "(nothing public yet), the first confirmed release, and the first later "
        "confirmed release with a different value. Deltas are exact; an "
        "unavailable point is named, never zero-filled."
    )


def test_u14_notes_nonempty_ascii_hyphens() -> None:
    for note in (
        labels.ARCHIVE_VIEW_NOTE,
        labels.CONFIRMED_RELEASE_NOTE,
        labels.FIRST_RELEASE_MARKS_NOTE,
        labels.SAME_VALUE_NOTE,
        labels.THREE_POINT_NOTE,
    ):
        assert note.strip()
        # The contract pins ASCII " - " hyphens, never en/em dashes.
        assert "—" not in note
        assert "–" not in note


# --- append-only boundary: representative U09/U10 constants stay verbatim ---------


def test_u09_first_stored_note_untouched() -> None:
    assert labels.FIRST_STORED_NOTE == (
        "First stored is the earliest vintage held in the database - not a "
        "confirmed first release. The release calendar is unpopulated and "
        "release_time is a retrieval proxy, so no confirmed first-release date "
        "is claimed."
    )


def test_u09_single_vintage_note_untouched() -> None:
    assert labels.SINGLE_VINTAGE_NOTE == (
        "Only one stored vintage for this period - a revision is unavailable, not zero."
    )


def test_u10_replay_note_untouched() -> None:
    assert labels.REPLAY_NOTE == (
        "Historical replay selects, for each observation period, the latest "
        "confirmed public release at or before the chosen UTC-day cutoff - a "
        "historical view separate from freshness. Rows without a verifiable "
        "confirmed release are excluded and reported, never filled or implied. "
        "Replay is descriptive; no causal claim is made."
    )


def test_u10_replay_timezone_note_untouched() -> None:
    assert labels.REPLAY_TIMEZONE_NOTE == (
        "Confirmed release timestamps are UTC; the cutoff is a UTC day (inclusive)."
    )


def test_naming_cap_untouched() -> None:
    assert labels.OBSERVED_PERIODS_LIST_MAX == 10


# --- hand-derived display rows (exact pinned keys; NO engine import) --------------


def _hist(period: str, status: str) -> dict:
    return {
        "period": period,
        "unit": "billions_chained_2017_usd_saar",
        "selected_vintage": "2024-04-25" if status == "ok" else "missing",
        "selected_value": "22768.866"
        if status == "ok"
        else "missing (no reason recorded)",
        "status": status,
        "n_visible_at_cutoff": 1 if status == "ok" else 0,
        "source": "FRED GDPC1",
        "source_url": "https://fred.stlouisfed.org/series/GDPC1",
    }


def _mark(
    period: str,
    *,
    confirmed: str | None,
    n_vintages: int,
    changes: int,
    same: int,
) -> dict:
    return {
        "country_iso3": "USA",
        "indicator_id": "gdp_real_level_usa",
        "unit": "billions_chained_2017_usd_saar",
        "period": period,
        "first_stored": "2024-04-25",
        "earliest_archive_visible": "2024-04-25",
        "confirmed_first_release": confirmed,
        "n_vintages": n_vintages,
        "n_value_changes": changes,
        "n_same_value_transitions": same,
    }


def _point(timepoint: str, status: str) -> dict:
    ok = status == "ok"
    return {
        "timepoint": timepoint,
        "cutoff": "2024-04-25" if ok else "unavailable",
        "status": status,
        "vintage": "2024-04-25" if ok else "missing",
        "value": "22768.866" if ok else "missing (no reason recorded)",
        "confirmed_release": "2024-04-25" if ok else "unavailable",
    }


# --- archive_history_caption ------------------------------------------------------


def test_archive_history_caption_mixed_exact() -> None:
    rows = [
        _hist("2024-01-01", "ok"),
        _hist("2024-04-01", "ok"),
        _hist("2024-07-01", "not_yet_visible"),
    ]
    assert labels.archive_history_caption(rows) == JOIN.join(
        [
            (
                "**Archive history** one row per observation period: the latest "
                "stored vintage visible at the cutoff, its value and the archive "
                "status - an archive view (ALFRED visibility), not confirmed public "
                "availability."
            ),
            (
                "**Visible** 2 periods with a stored vintage at or before the cutoff "
                "(status ok)"
            ),
            "**Excluded** 1 period - named, never filled or implied (2024-07-01)",
            (
                "**Sources** each row links the selected stored vintage's source; "
                "official replay by confirmed public release is the separate U10 "
                "view."
            ),
        ]
    )


def test_archive_history_caption_empty() -> None:
    assert labels.archive_history_caption([]) == "No observations in the archive view."


def test_archive_history_caption_singular_ok_no_excluded_line() -> None:
    caption = labels.archive_history_caption([_hist("2024-01-01", "ok")])
    assert (
        "**Visible** 1 period with a stored vintage at or before the cutoff (status ok)"
        in caption
    )
    assert "**Excluded**" not in caption


def test_archive_history_caption_all_excluded() -> None:
    rows = [_hist("2024-01-01", "not_yet_visible"), _hist("2024-04-01", "empty")]
    caption = labels.archive_history_caption(rows)
    assert (
        "**Visible** 0 periods with a stored vintage at or before the cutoff (status ok)"
        in caption
    )
    assert (
        "**Excluded** 2 periods - named, never filled or implied "
        "(2024-01-01, 2024-04-01)" in caption
    )


def test_archive_history_caption_many_excluded_counted_not_listed() -> None:
    rows = [_hist(f"2024-{m:02d}-01", "not_yet_visible") for m in range(1, 12)]
    caption = labels.archive_history_caption(rows)
    assert (
        "**Excluded** 11 periods - named, never filled or implied "
        "(each named in the exclusions report)" in caption
    )
    assert "2024-01-01" not in caption  # >cap: counted, not enumerated


# --- vintage_marks_caption --------------------------------------------------------


def test_vintage_marks_caption_mixed_exact() -> None:
    rows = [
        _mark("2024-01-01", confirmed="2024-04-25", n_vintages=4, changes=3, same=0),
        _mark("2024-04-01", confirmed=None, n_vintages=1, changes=0, same=0),
    ]
    assert labels.vintage_marks_caption(rows) == JOIN.join(
        [
            (
                "**Vintage marks** per observation period: first stored, earliest "
                "archive-visible and confirmed first release are marked separately - "
                "never inferred from ingestion."
            ),
            "**Coverage** 2 periods · 5 stored vintages",
            (
                "**Transitions** 3 value changes · 0 same-value transitions (a genuine "
                "zero revision, annotated separately)"
            ),
            (
                "**Confirmed first release** 1 period with an official-calendar-mapped "
                "publication date"
            ),
            (
                "**Unavailable** 1 period - no confirmed first release, named never "
                "implied (2024-04-01)"
            ),
        ]
    )


def test_vintage_marks_caption_empty() -> None:
    assert labels.vintage_marks_caption([]) == "No vintage marks to report."


def test_vintage_marks_caption_singular_all_confirmed() -> None:
    rows = [
        _mark("2024-01-01", confirmed="2024-04-25", n_vintages=1, changes=0, same=0)
    ]
    caption = labels.vintage_marks_caption(rows)
    assert "**Coverage** 1 period · 1 stored vintage" in caption
    assert (
        "**Transitions** 0 value changes · 0 same-value transitions (a genuine "
        "zero revision, annotated separately)" in caption
    )
    assert (
        "**Confirmed first release** 1 period with an official-calendar-mapped "
        "publication date" in caption
    )
    assert "**Unavailable**" not in caption


def test_vintage_marks_caption_singular_transition_words() -> None:
    rows = [
        _mark("2024-01-01", confirmed="2024-04-25", n_vintages=3, changes=1, same=1)
    ]
    caption = labels.vintage_marks_caption(rows)
    assert (
        "**Transitions** 1 value change · 1 same-value transition (a genuine zero "
        "revision, annotated separately)" in caption
    )


def test_vintage_marks_caption_many_unconfirmed_counted() -> None:
    rows = [
        _mark(f"2024-{m:02d}-01", confirmed=None, n_vintages=1, changes=0, same=0)
        for m in range(1, 12)
    ]
    caption = labels.vintage_marks_caption(rows)
    assert (
        "**Unavailable** 11 periods - no confirmed first release, named never "
        "implied (each named in the marks table)" in caption
    )
    assert "2024-01-01" not in caption


# --- three_point_caption (incl. the main-approved revision-fallback disclosure) ---

_THREE_INTRO = (
    "**Three-point comparison** the day before the first confirmed release, the "
    "first confirmed release and the first later confirmed release with a "
    "different value - deltas exact, an unavailable point named never zero-filled."
)
_THREE_FALLBACK = (
    "**Revision fallback** with no later confirmed release carrying a different "
    "value, the after-revision point falls back to the latest confirmed release "
    "(a genuine zero revision when values repeat); with only one confirmed release "
    "there is no revision point and the comparison is not verified (verified "
    "False) - never a fabricated second value."
)


def test_three_point_caption_mixed_exact() -> None:
    rows = [
        _point("before_release", "after_cutoff"),
        _point("after_first_release", "ok"),
        _point("after_revision", "ok"),
    ]
    assert labels.three_point_caption(rows) == JOIN.join(
        [
            _THREE_INTRO,
            _THREE_FALLBACK,
            "**Points** 2 of 3 with a confirmed release at the cutoff (status ok)",
            "**Unavailable** 1 point - named, never zero-filled (before_release)",
        ]
    )


def test_three_point_caption_discloses_single_release_fallback() -> None:
    # Main requirement (2026-12-16): the caption MUST explicitly disclose that
    # with only one confirmed release the after-revision point falls back and
    # is NOT a verified revision - never a fabricated second value.
    caption = labels.three_point_caption(
        [
            _point("before_release", "after_cutoff"),
            _point("after_first_release", "ok"),
            _point("after_revision", "ok"),
        ]
    )
    assert "falls back to the latest confirmed release" in caption
    assert "with only one confirmed release" in caption
    assert "not verified (verified False)" in caption
    assert "never a fabricated second value" in caption


def test_three_point_caption_all_ok_no_unavailable_line() -> None:
    rows = [
        _point("before_release", "ok"),
        _point("after_first_release", "ok"),
        _point("after_revision", "ok"),
    ]
    caption = labels.three_point_caption(rows)
    assert (
        "**Points** 3 of 3 with a confirmed release at the cutoff (status ok)"
        in caption
    )
    assert "**Unavailable**" not in caption
    assert _THREE_FALLBACK in caption  # the disclosure is always present


def test_three_point_caption_empty() -> None:
    assert labels.three_point_caption([]) == "No three-point comparison to report."


def test_three_point_caption_all_unavailable() -> None:
    rows = [
        _point("before_release", "no_confirmed_release"),
        _point("after_first_release", "no_confirmed_release"),
        _point("after_revision", "no_confirmed_release"),
    ]
    caption = labels.three_point_caption(rows)
    assert (
        "**Points** 0 of 3 with a confirmed release at the cutoff (status ok)"
        in caption
    )
    assert (
        "**Unavailable** 3 points - named, never zero-filled "
        "(before_release, after_first_release, after_revision)" in caption
    )


# --- purity: captions never mutate, are deterministic, module is component-free ---


def test_captions_do_not_mutate_input_rows() -> None:
    hist = [_hist("2024-01-01", "ok"), _hist("2024-04-01", "not_yet_visible")]
    marks = [
        _mark("2024-01-01", confirmed="2024-04-25", n_vintages=4, changes=3, same=0),
        _mark("2024-04-01", confirmed=None, n_vintages=1, changes=0, same=0),
    ]
    points = [
        _point("before_release", "after_cutoff"),
        _point("after_first_release", "ok"),
        _point("after_revision", "ok"),
    ]
    before = copy.deepcopy((hist, marks, points))
    labels.archive_history_caption(hist)
    labels.vintage_marks_caption(marks)
    labels.three_point_caption(points)
    assert (hist, marks, points) == before


def test_captions_deterministic() -> None:
    hist = [_hist("2024-01-01", "ok")]
    marks = [
        _mark("2024-01-01", confirmed="2024-04-25", n_vintages=4, changes=3, same=0)
    ]
    points = [_point("after_first_release", "ok")]
    assert labels.archive_history_caption(hist) == labels.archive_history_caption(hist)
    assert labels.vintage_marks_caption(marks) == labels.vintage_marks_caption(marks)
    assert labels.three_point_caption(points) == labels.three_point_caption(points)


def test_labels_module_is_component_free() -> None:
    source = Path(inspect.getfile(labels)).read_text(encoding="utf-8")
    imported: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not imported & {"streamlit", "plotly", "numpy", "scipy", "pandas"}


def test_label_tests_do_not_import_the_engine() -> None:
    # Independence guard: this test file pins captions from hand-derived rows,
    # never from vintage_archive output (mirrors test_replay_views.py).
    imported: set[str] = set()
    for node in ast.walk(ast.parse(Path(__file__).read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    assert not any("vintage_archive" in name for name in imported)
