"""U11 Evidence-Linked AI Briefing — text/label pins (subagent A).

Pins the labels/summary APPENDS: BRIEFING_THEMATIC_NOTE / BRIEFING_METHODOLOGY_NOTE
/ BRIEFING_CONFLICT_NOTE / BRIEFING_PREVIEW_NOTE / BRIEFING_STALE_NOTE (each a
non-empty str carrying its key meaning, banned-phrase-free via check_prose, ASCII
hyphens / no em-dash), and briefing_text_summary (SUMMARY_PREAMBLE first, wraps the
thematic lead verbatim, one bullet per theme, empty themes named by their own
reason, closes with BRIEFING_THEMATIC_NOTE, banned-phrase-free, empty inputs safe).

Independence: B's briefing view (views.briefing_view) is built concurrently and may
not exist yet. NOTHING here imports it. The theme sections are hand-derived dicts
shaped to the pinned briefing_themes output (theme / label / entries / empty_reason);
the lead is a hand-written banned-phrase-free string. Every expectation is derived
from the fixture values and the pinned contract strings - never read back from the
view code under test. Synthetic fixtures carry evidence_label="synthetic".

Governance pins: additions-only (the pre-existing labels/summary names stay
importable), summary.py stays component-free (no streamlit/plotly import), and the
count-of-4 SUMMARY_PREAMBLE caption invariant is preserved (the summary returns a
markdown STRING; it renders NO st.caption).
"""

from __future__ import annotations

import inspect

import macropulse.views.labels as labels_mod
import macropulse.views.summary as summary_mod
from macropulse.briefing.prose import check_prose
from macropulse.views.labels import (
    BRIEFING_CONFLICT_NOTE,
    BRIEFING_METHODOLOGY_NOTE,
    BRIEFING_PREVIEW_NOTE,
    BRIEFING_STALE_NOTE,
    BRIEFING_THEMATIC_NOTE,
)
from macropulse.views.summary import SUMMARY_PREAMBLE, briefing_text_summary

_NEW_NOTES = (
    BRIEFING_THEMATIC_NOTE,
    BRIEFING_METHODOLOGY_NOTE,
    BRIEFING_CONFLICT_NOTE,
    BRIEFING_PREVIEW_NOTE,
    BRIEFING_STALE_NOTE,
)

# A hand-written thematic lead (banned-phrase-free), shaped like the deterministic
# lead B's briefing_summary produces. Rendered VERBATIM by briefing_text_summary.
_LEAD = (
    "USA briefing: 3 validated value statements, 1 recorded missing, 1 rejected "
    "claim; 1 economy, 4 indicators. Themes with coverage: Growth, Inflation."
)


# --- hand-derived theme sections (pinned briefing_themes output shape) ------------


def _entry(**overrides: object) -> dict:
    base: dict[str, object] = {
        "indicator_id": "gdp_real_growth",
        "title": "Real GDP growth",
        "period": "2025-01-01",
        "value_display": "2.4",
        "unit": "percent_per_year",
        "unit_display": "% per year",
        "vintage": "2026-09-01",
        "evidence_label": "synthetic",
        "quality_grade": "official",
        "source_label": "World Bank NY.GDP.MKTP.KD.ZG",
        "source_url": "https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG",
        "calculation": {
            "comparable": True,
            "delta_display": "+0.3 pp",
            "formula": "2.4 - 2.1",
            "direction": "up",
        },
        "change_reason": None,
    }
    base.update(overrides)
    return base


def _growth_section() -> dict:
    return {
        "theme": "growth",
        "label": "Growth",
        "entries": [_entry()],
        "empty_reason": None,
    }


def _empty_labour_section() -> dict:
    return {
        "theme": "labour",
        "label": "Labour",
        "entries": [],
        "empty_reason": "No validated Labour observations in this briefing.",
    }


# --- new constants: existence, meaning, prose, hyphen convention ------------------


def test_new_constants_are_non_empty_strings() -> None:
    for note in _NEW_NOTES:
        assert isinstance(note, str)
        assert note.strip() != ""


def test_thematic_note_carries_its_meaning() -> None:
    assert "validated" in BRIEFING_THEMATIC_NOTE
    assert "display-rounded" in BRIEFING_THEMATIC_NOTE
    assert "2 decimals" in BRIEFING_THEMATIC_NOTE
    assert "methodology expander" in BRIEFING_THEMATIC_NOTE
    assert "Country table" in BRIEFING_THEMATIC_NOTE
    assert "imputed" in BRIEFING_THEMATIC_NOTE
    assert "zero-filled" in BRIEFING_THEMATIC_NOTE
    assert "reason" in BRIEFING_THEMATIC_NOTE


def test_methodology_note_carries_its_meaning() -> None:
    for key in ("period", "source", "vintage", "calculation"):
        assert key in BRIEFING_METHODOLOGY_NOTE
    assert "rejected" in BRIEFING_METHODOLOGY_NOTE
    assert "fallback" in BRIEFING_METHODOLOGY_NOTE
    assert "auditable" in BRIEFING_METHODOLOGY_NOTE


def test_conflict_note_carries_its_meaning() -> None:
    assert "compatible" in BRIEFING_CONFLICT_NOTE
    assert "window" in BRIEFING_CONFLICT_NOTE
    assert "never compared" in BRIEFING_CONFLICT_NOTE
    assert "descriptive" in BRIEFING_CONFLICT_NOTE
    assert "no causal claim" in BRIEFING_CONFLICT_NOTE


def test_preview_note_carries_its_meaning() -> None:
    assert "existing" in BRIEFING_PREVIEW_NOTE
    assert "read-only" in BRIEFING_PREVIEW_NOTE
    assert "no generation request" in BRIEFING_PREVIEW_NOTE
    assert "Generate briefing" in BRIEFING_PREVIEW_NOTE
    assert "paid" in BRIEFING_PREVIEW_NOTE


def test_stale_note_carries_its_meaning() -> None:
    assert "invalidated" in BRIEFING_STALE_NOTE
    assert "context" in BRIEFING_STALE_NOTE
    assert "Generate briefing" in BRIEFING_STALE_NOTE


def test_new_constants_pass_check_prose() -> None:
    for note in _NEW_NOTES:
        assert check_prose(note) == []


def test_new_constants_ascii_hyphens_no_em_dash() -> None:
    # The contract pins ASCII " - " hyphens; no em/en dash in the note literals.
    for note in _NEW_NOTES:
        assert "—" not in note
        assert "–" not in note


# --- briefing_text_summary --------------------------------------------------------


def test_signature_is_pinned() -> None:
    params = list(inspect.signature(briefing_text_summary).parameters)
    assert params == ["sections", "summary_lead"]


def test_preamble_first() -> None:
    text = briefing_text_summary([_growth_section()], _LEAD)
    assert text.startswith(SUMMARY_PREAMBLE)
    assert text.split("\n")[0] == SUMMARY_PREAMBLE


def test_banned_phrase_free() -> None:
    text = briefing_text_summary([_growth_section(), _empty_labour_section()], _LEAD)
    assert check_prose(text) == []


def test_lead_rendered_verbatim() -> None:
    text = briefing_text_summary([_growth_section()], _LEAD)
    assert _LEAD in text.split("\n")


def test_theme_bullet_hand_derived() -> None:
    lines = briefing_text_summary([_growth_section()], _LEAD).split("\n")
    assert (
        "- **Growth**: 1 validated observation — Real GDP growth 2.4 % per year "
        "(2025-01-01)" in lines
    )


def test_multiple_entries_plural_and_joined() -> None:
    section = _growth_section()
    section["entries"] = [
        _entry(),
        _entry(
            indicator_id="gdp_real_growth",
            title="Real GDP growth (prior)",
            period="2024-01-01",
            value_display="2.1",
        ),
    ]
    lines = briefing_text_summary([section], _LEAD).split("\n")
    assert (
        "- **Growth**: 2 validated observations — Real GDP growth 2.4 % per year "
        "(2025-01-01); Real GDP growth (prior) 2.1 % per year (2024-01-01)" in lines
    )


def test_empty_theme_named_by_its_own_reason() -> None:
    lines = briefing_text_summary([_empty_labour_section()], _LEAD).split("\n")
    assert "- **Labour**: No validated Labour observations in this briefing." in lines


def test_closes_with_thematic_note() -> None:
    text = briefing_text_summary([_growth_section()], _LEAD)
    assert text.split("\n")[-1] == BRIEFING_THEMATIC_NOTE


def test_empty_sections_safe_and_preamble_first() -> None:
    text = briefing_text_summary([], _LEAD)
    assert text.split("\n")[0] == SUMMARY_PREAMBLE
    assert "- No thematic sections to report." in text.split("\n")
    assert check_prose(text) == []


def test_empty_lead_safe_and_preamble_first() -> None:
    text = briefing_text_summary([_growth_section()], "")
    assert text.split("\n")[0] == SUMMARY_PREAMBLE
    assert "- No briefing lead to report." in text.split("\n")
    assert check_prose(text) == []


def test_both_empty_safe() -> None:
    text = briefing_text_summary([], "")
    assert text.split("\n")[0] == SUMMARY_PREAMBLE
    assert check_prose(text) == []
    assert text.split("\n")[-1] == BRIEFING_THEMATIC_NOTE


def test_deterministic() -> None:
    sections = [_growth_section(), _empty_labour_section()]
    assert briefing_text_summary(sections, _LEAD) == briefing_text_summary(
        sections, _LEAD
    )


# --- additions-only / purity / caption-invariant guards ---------------------------


def test_preexisting_labels_names_still_present() -> None:
    # Guard against accidental deletion: the U05-U10 constants stay importable.
    for name in (
        "REPLAY_NOTE",
        "REPLAY_TIMEZONE_NOTE",
        "REPLAY_UNAVAILABLE_NOTE",
        "REPLAY_INCOMPLETE_NOTE",
        "REPLAY_NO_RELEASE_NOTE",
        "REPLAY_LATEST_NOTE",
        "REGRESSION_NOTE",
        "NO_CAUSAL_NOTE",
        "WINDOW_NOTE",
        "REVISION_NOTE",
        "PAIRING_NOTE",
        "INDEX_FORMULA_NOTE",
        "LATEST_AVAILABLE_NOTE",
        "HEATMAP_ENCODING_NOTE",
        "quality_badge",
        "freshness_summary",
        "chart_caption",
        "coverage_caption",
        "missingness_note",
        "replay_history_caption",
        "latest_releases_caption",
    ):
        assert hasattr(labels_mod, name), f"labels.{name} was deleted"


def test_preexisting_summary_names_still_present() -> None:
    for name in (
        "SUMMARY_PREAMBLE",
        "country_text_summary",
        "comparison_text_summary",
        "provenance_text_summary",
        "replay_text_summary",
        "latest_releases_text_summary",
        "revision_text_summary",
        "regression_text_summary",
        "pair_text_summary",
        "bar_text_summary",
        "heatmap_text_summary",
        "indexed_text_summary",
    ):
        assert hasattr(summary_mod, name), f"summary.{name} was deleted"
    assert isinstance(summary_mod.SUMMARY_PREAMBLE, str)
    assert summary_mod.SUMMARY_PREAMBLE.strip() != ""


def test_summary_and_labels_modules_component_free() -> None:
    for mod in (summary_mod, labels_mod):
        src = inspect.getsource(mod)
        assert "import streamlit" not in src
        assert "import plotly" not in src


def test_summary_does_not_import_briefing_view() -> None:
    # Decoupling: views.briefing_view is built concurrently; summary must never
    # import it at module load (duck-typed section dicts instead). Mirrors the
    # U10 replay-engine pin: check the module path / import statement, not a bare
    # word (the docstring may name the lead's source).
    src = inspect.getsource(summary_mod)
    assert "views.briefing_view" not in src
    assert "import briefing_view" not in src


def test_summary_renders_no_caption() -> None:
    # The count-of-4 SUMMARY_PREAMBLE caption invariant: the summary returns a
    # markdown STRING and never renders a caption (no st.caption anywhere).
    src = inspect.getsource(summary_mod)
    assert "caption" not in src
    assert "st.caption" not in src
