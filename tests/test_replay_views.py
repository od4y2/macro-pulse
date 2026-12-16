"""U10 Historical Replay and Releases — frontend view pins (subagent A).

Pins the labels/summary APPENDS verbatim: REPLAY_NOTE / REPLAY_TIMEZONE_NOTE /
REPLAY_UNAVAILABLE_NOTE / REPLAY_INCOMPLETE_NOTE / REPLAY_NO_RELEASE_NOTE /
REPLAY_LATEST_NOTE (REPLAY_TIMEZONE_NOTE word-for-word: UTC + inclusive UTC day),
replay_history_caption / replay_exclusions_caption / latest_releases_caption
(exact pinned lines, hand-derived counts and named periods), and
replay_text_summary / latest_releases_text_summary (SUMMARY_PREAMBLE first,
mode + cutoff named, ok/excluded counts, archive state, stored-vs-public split,
unavailable series named, NO causal claim).

Independence: B's replay engine (views.replay) is built concurrently and may not
exist yet. NOTHING here imports views.replay. The ReplayResult is a lightweight
types.SimpleNamespace stub exposing the pinned contract fields; every row dict is
hand-derived to the pinned replay_history_rows / replay_exclusions_rows /
latest_releases_rows keys. Every expectation is derived from the fixture values
and the pinned contract strings - never read back from the view code under test.
Synthetic fixtures carry evidence_label="synthetic" where a row models an
observation; the caption/summary rows are display dicts (no evidence field).
"""

from __future__ import annotations

import inspect
from datetime import date
from types import SimpleNamespace

import macropulse.views.labels as labels_mod
import macropulse.views.summary as summary_mod
from macropulse.views.labels import (
    REPLAY_INCOMPLETE_NOTE,
    REPLAY_LATEST_NOTE,
    REPLAY_NO_RELEASE_NOTE,
    REPLAY_NOTE,
    REPLAY_TIMEZONE_NOTE,
    REPLAY_UNAVAILABLE_NOTE,
    latest_releases_caption,
    replay_exclusions_caption,
    replay_history_caption,
)
from macropulse.views.summary import (
    SUMMARY_PREAMBLE,
    latest_releases_text_summary,
    replay_text_summary,
)

# No causal claim may appear in any replay summary/caption text.
_BANNED_CAUSAL = ("causes", "causal effect identified", "proves that", "drives")


# --- ReplayResult stubs (pinned contract fields; NO views.replay import) ----------


def _result(**overrides: object) -> SimpleNamespace:
    base: dict[str, object] = {
        "mode": "historical",
        "cutoff": date(2026, 2, 10),
        "n_ok": 1,
        "n_groups": 2,
        "n_excluded_no_release": 0,
        "n_excluded_after_cutoff": 1,
        "archive_state": "incomplete",
        "confirmed_release_count": 2,
        "selections": (),
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _unavailable_result() -> SimpleNamespace:
    return _result(
        mode="historical",
        cutoff=date(2026, 2, 9),
        n_ok=0,
        n_groups=2,
        n_excluded_no_release=2,
        n_excluded_after_cutoff=0,
        archive_state="unavailable",
        confirmed_release_count=0,
    )


def _latest_result() -> SimpleNamespace:
    return _result(
        mode="latest",
        cutoff=None,
        n_ok=3,
        n_groups=3,
        n_excluded_no_release=0,
        n_excluded_after_cutoff=0,
        archive_state="available",
        confirmed_release_count=3,
    )


# --- hand-derived display rows (EXACT pinned keys) --------------------------------


def _history_row(period: str, status: str = "ok", **extra: object) -> dict:
    row: dict[str, object] = {
        "period": period,
        "unit": "percent",
        "selected_vintage": "2026-02-10",
        "selected_value": "2.1",
        "confirmed_release": "2026-02-10",
        "status": status,
        "n_confirmed": 1,
        "n_available_at_cutoff": 1,
        "source": "FRED CPIAUCSL",
        "source_url": "https://fred.stlouisfed.org/series/CPIAUCSL",
    }
    row.update(extra)
    return row


def _exclusion_row(
    period: str, reason: str = "no_confirmed_release", n_vintages: int = 1
) -> dict:
    return {
        "period": period,
        "reason": reason,
        "detail": "excluded from the replay",
        "n_vintages": n_vintages,
    }


def _release_row(**overrides: object) -> dict:
    base: dict[str, object] = {
        "indicator_id": "cpi_inflation",
        "title": "Consumer price inflation",
        "latest_stored_vintage": "2026-09-10",
        "latest_stored_period": "2026-01-01",
        "latest_confirmed_release": "unavailable (no confirmed release date)",
        "public_availability": "unavailable",
        "source": "FRED CPIAUCSL",
        "source_url": "https://fred.stlouisfed.org/series/CPIAUCSL",
    }
    base.update(overrides)
    return base


def _confirmed_release_row() -> dict:
    return _release_row(
        indicator_id="gdp_real_growth",
        title="Real GDP growth",
        latest_stored_vintage="2026-09-01",
        latest_stored_period="2025-01-01",
        latest_confirmed_release="2026-03-15",
        public_availability="confirmed",
        source="World Bank NY.GDP.MKTP.KD.ZG",
        source_url="https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG",
    )


# --- constants --------------------------------------------------------------------


def test_new_constants_are_non_empty_strings() -> None:
    for note in (
        REPLAY_NOTE,
        REPLAY_TIMEZONE_NOTE,
        REPLAY_UNAVAILABLE_NOTE,
        REPLAY_INCOMPLETE_NOTE,
        REPLAY_NO_RELEASE_NOTE,
        REPLAY_LATEST_NOTE,
    ):
        assert isinstance(note, str)
        assert note.strip() != ""


def test_replay_timezone_note_exact_utc_inclusive_day() -> None:
    assert REPLAY_TIMEZONE_NOTE == (
        "Confirmed release timestamps are UTC; the cutoff is a UTC day (inclusive)."
    )
    assert "UTC" in REPLAY_TIMEZONE_NOTE
    assert "inclusive" in REPLAY_TIMEZONE_NOTE


def test_replay_note_describes_cutoff_separate_from_freshness() -> None:
    assert "cutoff" in REPLAY_NOTE
    assert "freshness" in REPLAY_NOTE
    assert "excluded" in REPLAY_NOTE


def test_replay_unavailable_note_names_ingestion_proxy() -> None:
    assert "UNAVAILABLE" in REPLAY_UNAVAILABLE_NOTE
    assert "ingestion proxy" in REPLAY_UNAVAILABLE_NOTE
    assert "unpopulated" in REPLAY_UNAVAILABLE_NOTE


def test_replay_incomplete_and_no_release_and_latest_notes() -> None:
    assert "Incomplete archive" in REPLAY_INCOMPLETE_NOTE
    assert "excluded" in REPLAY_INCOMPLETE_NOTE
    assert "unverifiable" in REPLAY_NO_RELEASE_NOTE
    assert "excluded" in REPLAY_NO_RELEASE_NOTE
    assert "latest" in REPLAY_LATEST_NOTE.lower()
    assert "no historical cutoff" in REPLAY_LATEST_NOTE


# --- replay_text_summary ----------------------------------------------------------


def test_replay_text_summary_preamble_first_every_state() -> None:
    for result in (_unavailable_result(), _result(), _latest_result()):
        assert replay_text_summary(result).split("\n")[0] == SUMMARY_PREAMBLE


def test_replay_text_summary_unavailable_reports_unavailable_history() -> None:
    text = replay_text_summary(_unavailable_result())
    assert "History unavailable" in text
    assert "no confirmed public release metadata" in text
    assert "UNAVAILABLE" in text
    assert "- **Archive** unavailable · 0 confirmed release dates" in text.split("\n")
    # ok/excluded counts still appear honestly (0 replayed, 2 excluded).
    assert "- **Replayed** 0 periods (status ok) of 2 period groups" in text.split("\n")
    assert "- **Excluded** 2 - no confirmed release 2 · after cutoff 0" in text.split(
        "\n"
    )


def test_replay_text_summary_historical_names_cutoff_date() -> None:
    text = replay_text_summary(_result())
    lines = text.split("\n")
    assert lines[1] == "**Historical replay** — mode historical cutoff 2026-02-10."
    assert "2026-02-10" in text


def test_replay_text_summary_latest_names_latest() -> None:
    text = replay_text_summary(_latest_result())
    lines = text.split("\n")
    assert lines[1] == "**Historical replay** — mode latest (no historical cutoff)."
    assert "latest" in text


def test_replay_text_summary_counts_ok_and_excluded() -> None:
    lines = replay_text_summary(_result()).split("\n")
    assert lines[2] == "- **Replayed** 1 period (status ok) of 2 period groups"
    assert lines[3] == "- **Excluded** 1 - no confirmed release 0 · after cutoff 1"
    assert lines[4] == "- **Archive** incomplete · 2 confirmed release dates"


def test_replay_text_summary_incomplete_archive_named() -> None:
    text = replay_text_summary(_result())
    assert "Incomplete archive" in text
    assert "named in the exclusions report" in text


def test_replay_text_summary_available_archive_no_unavailable_claim() -> None:
    text = replay_text_summary(_latest_result())
    assert "- **Archive** available · 3 confirmed release dates" in text.split("\n")
    assert "History unavailable" not in text
    assert "Incomplete archive" not in text


def test_replay_text_summary_no_banned_causal_words() -> None:
    for result in (_unavailable_result(), _result(), _latest_result()):
        text = replay_text_summary(result).lower()
        for word in _BANNED_CAUSAL:
            assert word not in text
    assert "no causal claim is made" in replay_text_summary(_result()).lower()


def test_replay_text_summary_deterministic() -> None:
    assert replay_text_summary(_result()) == replay_text_summary(_result())


# --- latest_releases_text_summary -------------------------------------------------


def test_latest_releases_text_summary_preamble_first() -> None:
    rows = [_release_row(), _confirmed_release_row()]
    assert latest_releases_text_summary(rows).split("\n")[0] == SUMMARY_PREAMBLE


def test_latest_releases_text_summary_distinguishes_stored_vs_public() -> None:
    rows = [_release_row(), _confirmed_release_row()]
    lines = latest_releases_text_summary(rows).split("\n")
    assert lines[1] == (
        "**Latest releases** — per headline indicator, the latest stored "
        "snapshot (vintage) is distinct from confirmed public availability:"
    )
    assert lines[2] == (
        "- **Consumer price inflation**: stored vintage 2026-09-10 "
        "(period 2026-01-01) · public availability unavailable "
        "(no confirmed release date)"
    )
    assert lines[3] == (
        "- **Real GDP growth**: stored vintage 2026-09-01 (period 2025-01-01) · "
        "public release 2026-03-15 (confirmed)"
    )


def test_latest_releases_text_summary_names_unavailable_series() -> None:
    rows = [_release_row(), _confirmed_release_row()]
    text = latest_releases_text_summary(rows)
    assert "**Unavailable series** (no confirmed public release date): " in text
    assert text.split("\n")[-1] == (
        "**Unavailable series** (no confirmed public release date): "
        "Consumer price inflation."
    )


def test_latest_releases_text_summary_all_confirmed_no_unavailable_line() -> None:
    text = latest_releases_text_summary([_confirmed_release_row()])
    assert "**Unavailable series**" not in text
    assert "public release 2026-03-15 (confirmed)" in text


def test_latest_releases_text_summary_empty_rows() -> None:
    text = latest_releases_text_summary([])
    lines = text.split("\n")
    assert lines[0] == SUMMARY_PREAMBLE
    assert "- No headline indicators to report." in lines


def test_latest_releases_text_summary_no_banned_causal_words() -> None:
    text = latest_releases_text_summary(
        [_release_row(), _confirmed_release_row()]
    ).lower()
    for word in _BANNED_CAUSAL:
        assert word not in text


# --- replay_history_caption -------------------------------------------------------


def test_replay_history_caption_exact_lines() -> None:
    rows = [
        _history_row("2024-01-01"),
        _history_row("2024-02-01", status="no_confirmed_release"),
        _history_row("2024-03-01"),
        _history_row("2024-04-01", status="after_cutoff"),
    ]
    assert replay_history_caption(rows).split("  \n") == [
        (
            "**Replay history** one row per observation period: the selected "
            "vintage and value, its confirmed public release date and the replay "
            "status."
        ),
        "**Replayed** 2 periods with a confirmed public release (status ok)",
        (
            "**Excluded** 2 periods - named, never filled or implied "
            "(2024-02-01, 2024-04-01)"
        ),
    ]


def test_replay_history_caption_empty() -> None:
    assert replay_history_caption([]) == "No observations to replay."


def test_replay_history_caption_singular_ok() -> None:
    lines = replay_history_caption([_history_row("2024-01-01")]).split("  \n")
    assert "**Replayed** 1 period with a confirmed public release (status ok)" in lines
    assert "**Excluded**" not in "\n".join(lines)


def test_replay_history_caption_all_excluded() -> None:
    rows = [_history_row("2024-02-01", status="no_confirmed_release")]
    lines = replay_history_caption(rows).split("  \n")
    assert "**Replayed** 0 periods with a confirmed public release (status ok)" in lines
    assert lines[-1] == (
        "**Excluded** 1 period - named, never filled or implied (2024-02-01)"
    )


def test_replay_history_caption_many_excluded_counted() -> None:
    rows = [
        _history_row(f"2024-{m:02d}-01", status="after_cutoff") for m in range(1, 12)
    ]
    lines = replay_history_caption(rows).split("  \n")
    assert lines[-1] == (
        "**Excluded** 11 periods - named, never filled or implied "
        "(each named in the exclusions report)"
    )
    assert "2024-01-01" not in lines[-1]


# --- replay_exclusions_caption ----------------------------------------------------


def test_replay_exclusions_caption_exact_lines() -> None:
    rows = [
        _exclusion_row("2024-01-01", reason="no_confirmed_release"),
        _exclusion_row("2024-02-01", reason="no_confirmed_release"),
        _exclusion_row("2024-03-01", reason="after_cutoff"),
    ]
    assert replay_exclusions_caption(rows).split("  \n") == [
        (
            "**Exclusions** 3 periods excluded from the replay - named, never "
            "filled or implied."
        ),
        "**Reasons** no_confirmed_release x2 · after_cutoff x1",
        "**Periods** 2024-01-01, 2024-02-01, 2024-03-01",
    ]


def test_replay_exclusions_caption_empty() -> None:
    assert replay_exclusions_caption([]) == "No excluded periods to report."


def test_replay_exclusions_caption_singular() -> None:
    lines = replay_exclusions_caption([_exclusion_row("2024-01-01")]).split("  \n")
    assert lines == [
        (
            "**Exclusions** 1 period excluded from the replay - named, never "
            "filled or implied."
        ),
        "**Reasons** no_confirmed_release x1",
        "**Periods** 2024-01-01",
    ]


def test_replay_exclusions_caption_many_counted() -> None:
    rows = [_exclusion_row(f"2024-{m:02d}-01") for m in range(1, 12)]
    lines = replay_exclusions_caption(rows).split("  \n")
    assert lines[-1] == "**Periods** 11 periods (each named in the exclusions table)"
    assert "2024-01-01" not in lines[-1]


# --- latest_releases_caption ------------------------------------------------------


def test_latest_releases_caption_exact_lines() -> None:
    rows = [
        _confirmed_release_row(),
        _release_row(),
        _release_row(indicator_id="unemployment_rate", title="Unemployment rate"),
    ]
    assert latest_releases_caption(rows).split("  \n") == [
        (
            "**Latest releases** per headline indicator: the latest stored "
            "snapshot (vintage) is shown separately from confirmed public "
            "availability."
        ),
        "**Confirmed** 1 indicator with a confirmed public release date",
        (
            "**Unavailable** 2 indicators - no confirmed release date, named "
            "never implied (Consumer price inflation, Unemployment rate)"
        ),
    ]


def test_latest_releases_caption_empty() -> None:
    assert latest_releases_caption([]) == "No headline indicators to report."


def test_latest_releases_caption_all_confirmed() -> None:
    text = latest_releases_caption([_confirmed_release_row()])
    assert "**Confirmed** 1 indicator with a confirmed public release date" in text
    assert "**Unavailable**" not in text


def test_latest_releases_caption_many_unavailable_counted() -> None:
    rows = [
        _release_row(indicator_id=f"ind_{i}", title=f"Indicator {i}") for i in range(11)
    ]
    lines = latest_releases_caption(rows).split("  \n")
    assert lines[-1] == (
        "**Unavailable** 11 indicators - no confirmed release date, named never "
        "implied (each named in the panel)"
    )
    assert "Indicator 0" not in lines[-1]


# --- independence / component-free ------------------------------------------------


def test_summary_and_labels_modules_component_free() -> None:
    for mod in (summary_mod, labels_mod):
        src = inspect.getsource(mod)
        assert "import streamlit" not in src
        assert "import plotly" not in src


def test_summary_does_not_import_replay_engine() -> None:
    # Decoupling: views.replay is built concurrently; summary must never import
    # it at module load (duck-typed result instead).
    src = inspect.getsource(summary_mod)
    assert "views.replay" not in src
    assert "import replay" not in src
