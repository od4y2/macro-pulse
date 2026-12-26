"""Inputs for a single rerun and recovery for failed reads."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import streamlit as st

from macropulse.catalog import Indicator
from macropulse.views.client import QueryServiceClient
from macropulse.views.fetch import DATA_VERSION
from macropulse.views.summary import failure_recovery_message


@dataclass(frozen=True, slots=True)
class DashboardContext:
    client: QueryServiceClient
    as_of: date
    display_mode: str
    country_labels: dict[str, str]
    indicator_by_id: dict[str, dict]
    catalog_by_id: dict[str, Indicator]
    option_labels: dict[str, str]
    indicator_help: str

    @property
    def data_version(self) -> str:
        revision = self.client.revision
        return f"{DATA_VERSION}:{revision}" if revision else DATA_VERSION

    @property
    def api_url(self) -> str:
        return self.client.base_url


def show_query_failure(api_url: str, exc: Exception, retry_key: str) -> None:
    """Failed reads are never cached. Rerun only on explicit request."""
    st.error("Query service problem — no data is shown rather than inferred.")
    st.markdown(failure_recovery_message(api_url, exc))
    if st.button("Retry once", key=retry_key):
        st.rerun()


def note_export_revision(key: str, revision: str | None) -> None:
    """Link each download to the same data revision as the displayed results."""
    st.session_state.setdefault("export-revisions", {})[key] = revision
    if revision:
        st.caption(f"Dataset revision: {revision}")


def code_sha() -> str | None:
    """Report a checkout revision only when this package resides in its source tree."""
    import subprocess
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    if not (root / ".git").exists():
        return None
    try:
        return (
            subprocess.check_output(
                ["git", "rev-parse", "HEAD"],
                cwd=root,
                text=True,
                timeout=2,
                stderr=subprocess.DEVNULL,
            ).strip()
            or None
        )
    except (OSError, subprocess.SubprocessError):
        return None
