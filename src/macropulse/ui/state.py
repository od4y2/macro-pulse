"""Pure dashboard state transitions (R06).

The global chart-display preference is mirrored by the sidebar selectbox and the
in-page mobile radio through these on_change callbacks. The canonical key is
initialized ONCE before any widget is created; both controls bind to it without
index= so a value the other control wrote to session_state is honored on the next
run (callbacks fire before widgets re-instantiate). Keys/values are unchanged.

Also holds the shared briefing-validity judgment (R06 §9.4) used by BOTH the
Briefing tab and the read-only Overview preview, so old briefing text can never
be presented as current beside charts from a different data snapshot.
"""

from __future__ import annotations

import streamlit as st

from macropulse.views.briefing_view import briefing_fingerprint, briefing_is_stale
from macropulse.views.charts import DISPLAY_MODE_LABELS


def init_display_mode() -> None:
    """Initialize the canonical chart-display key once, before widget creation."""
    if "chart-display-mode" not in st.session_state:
        st.session_state["chart-display-mode"] = DISPLAY_MODE_LABELS[
            "continuous_segments"
        ]


def _sync_mode_from_sidebar() -> None:
    st.session_state["chart-display-mode-inline"] = st.session_state[
        "chart-display-mode"
    ]


def _sync_mode_from_inline() -> None:
    st.session_state["chart-display-mode"] = st.session_state[
        "chart-display-mode-inline"
    ]


def briefing_context_key(
    api_url: str,
    country_iso3: str,
    as_of_iso: str | None,
    data_version: str,
    revision: str | None,
) -> str:
    """UI-layer briefing validity key (R06 §9.4).

    ``DATA_VERSION`` is a STATIC schema label ("s03-v1"); it cannot distinguish
    two data snapshots. The dataset revision (the R04 snapshot pin) and the
    service identity CAN. This key binds all five so a stored briefing is reused
    only while the service, economy, as-of, data version AND dataset revision are
    unchanged. The generation API returns no server-side snapshot, so this binds
    the CLIENT-OBSERVED revision at generation time — a UI validity binding, not
    a claim that server-side evidence is pinned. An unpinned legacy service uses
    a stable ``unpinned`` token so same-context legacy reuse still works.
    """
    return (
        f"{api_url}|{country_iso3}|{as_of_iso or 'latest'}|"
        f"{data_version}|{revision if revision is not None else 'unpinned'}"
    )


def briefing_is_current(
    result: dict | None,
    *,
    api_url: str,
    country_iso3: str,
    as_of_iso: str | None,
    data_version: str,
    revision: str | None,
) -> bool:
    """Shared validity for the Briefing tab AND the Overview preview (R06 §9.4).

    True only when the stored briefing matches the current context on BOTH the
    legacy fingerprint (economy / as-of / data version) and the UI context key
    (which additionally binds service identity + dataset revision). A result with
    no ``ui_context_key`` cannot confirm its snapshot, so it is treated as stale
    (isolate the old text; never mix it into new charts). This NEVER triggers a
    generation — the only paid action remains an explicit Generate press.
    """
    if result is None:
        return False
    if briefing_is_stale(
        result, briefing_fingerprint(country_iso3, as_of_iso, data_version)
    ):
        return False
    return result.get("ui_context_key") == briefing_context_key(
        api_url, country_iso3, as_of_iso, data_version, revision
    )
