"""Integration contract for the read-only briefing menu. No external services."""

from types import SimpleNamespace

from web import brief_topics
from web.server import dispatch


def test_cited_sections_and_pinned_topic_request():
    issues = brief_topics.archive()
    for members in brief_topics.COLLECTIONS.values():
        for country, indices in members.items():
            issue = issues[country]
            assert indices and all(issue["sections"][i]["refs"] for i in indices)
    batch = SimpleNamespace(batch_id="first")
    store = SimpleNamespace(batch=batch, warning="", read=lambda: (batch, ""))
    assert dispatch(store, "brief-topics", {"country": "CHN"}, "old")[0] == 409
