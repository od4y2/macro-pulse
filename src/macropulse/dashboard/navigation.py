"""Ordered dashboard tabs. Isolate a failed read to the page that requested it."""

from __future__ import annotations

import streamlit as st

from macropulse.selection import (
    SelectionError,
)
from macropulse.views.client import QueryServiceError

from . import briefing, comparison, country, overview, provenance, research
from .context import DashboardContext, show_query_failure

PAGES = (
    ("Overview", overview.render),
    ("Country view", country.render),
    ("Comparison view", comparison.render),
    ("Research lab", research.render),
    ("Provenance view", provenance.render),
    ("AI briefing", briefing.render),
)


def render_pages(ctx: DashboardContext) -> None:
    tabs = st.tabs([label for label, _ in PAGES])
    for tab, (_, render) in zip(tabs, PAGES, strict=True):
        with tab:
            try:
                render(ctx)
            except SelectionError as exc:
                st.warning(str(exc))
            except QueryServiceError as exc:
                show_query_failure(ctx.api_url, exc, f"retry-{render.__module__}")
