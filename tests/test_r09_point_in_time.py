"""Independent, hand-calculated R09 oracles. All inputs are synthetic."""

import json
from dataclasses import FrozenInstanceError, asdict, replace
from datetime import date, datetime
from decimal import Decimal

import pytest
from r09_market_fixture import (
    FX,
    MACRO,
    A,
    B,
    Event,
    Observation,
    Split,
    adjusted,
    load,
    quote,
    register,
    session,
)

from macropulse.features import build_default_registry
from macropulse.features.releases_timeline import build_default_timeline_registry

FRI, MON, TUE, EARLY, HOLIDAY, NEXT = [date(2026, 3, n) for n in (6, 9, 10, 11, 12, 13)]
dt = datetime.fromisoformat
CLOSE = dt("2026-03-09T20:00Z")
LATE = dt("2026-03-09T20:05Z")


def event(key, stamp=CLOSE):
    return Event(key, stamp, stamp, stamp, stamp)


def panel():
    rate = dt("2026-03-09T16:00Z")
    return [
        Observation(A, MON, Decimal(100), event("print-a")),
        Observation(B, MON, Decimal(73), event("print-b")),
        Observation(FX, MON, Decimal("1.25"), event("fix", rate)),
        Observation(
            MACRO, MON, Decimal(0), event("growth", dt("2026-03-09T15:59-04:00"))
        ),
    ]


@pytest.mark.parametrize(
    ("clock", "expected"), [("15:59", "ok"), ("16:00", "ok"), ("16:01", "after_close")]
)
def test_local_publication_boundary(clock, expected):
    aligned = session(MON).alignment(dt(f"2026-03-09T{clock}-04:00"))
    assert aligned.status == expected
    assert aligned.session_id == "east:2026-03-09"
    assert aligned.session_close == "2026-03-09T20:00:00Z"


def test_calendar_dst_early_close_holiday_and_next_session():
    assert session(FRI).opened == dt("2026-03-06T14:30Z")
    assert session(FRI).closed == dt("2026-03-06T21:00Z")
    assert session(MON).opened == dt("2026-03-09T13:30Z")
    assert session(MON, "west").closed == CLOSE
    assert session(EARLY).closed == dt("2026-03-11T17:00Z")
    news = event("late", dt("2026-03-11T13:01-04:00"))
    assert not news.available(session(EARLY))
    assert session(HOLIDAY) is None
    assert load(panel(), cutoff=HOLIDAY).exclusions == ["non_trading"]
    assert news.available(session(NEXT))


@pytest.mark.parametrize(
    "change",
    [
        {"origin": "retrieval-proxy", "retrieved_at": LATE},
        {"published_at": None},
        {"known_at": None},
        {"published_at": dt("2026-03-09T12:00")},
        {"known_at": LATE},
        {"effective_at": LATE},
        {"published_at": LATE},
    ],
)
def test_fail_closed(change):
    assert not replace(event("news"), **change).available(session(MON))


def test_knowledge_is_not_retrieval():
    assert replace(event("news"), retrieved_at=LATE).available(session(MON))
    assert not replace(event("news"), known_at=LATE).available(session(MON))


def test_same_country_same_symbol_distinct_identities_and_real_registries():
    features, kinds = register()
    assert features.has("overview") and kinds.has("macro_release")
    assert not build_default_registry().has("r09-market")
    assert not build_default_timeline_registry().has("r09-split")
    resolve = kinds.get("r09-split").resolver
    assert resolve("eq-a") == {"economies": ["USA"], "label": "east:ZZTEST"}
    assert resolve("eq-b")["label"] == "west:ZZTEST"
    assert A.source == B.source
    with pytest.raises(FrozenInstanceError):
        A.subject.symbol = "new"
    feature = features.get("r09-market")
    rows = [
        {
            "series_id": r.series.id,
            "source": r.series.source,
            "day": r.day,
            "value": r.value,
            "event": asdict(r.event),
            "evidence_label": "synthetic",
        }
        for r in panel()
    ]
    with pytest.raises(ValueError, match="identity"):
        feature.loader([{**rows[0], "source": "other"}], cutoff=MON)
    with pytest.raises(ValueError, match="identity"):
        feature.fallback([{**rows[0], "evidence_label": "real"}], cutoff=MON)
    result = feature.loader(rows, cutoff=MON)
    assert result == feature.loader(rows[::-1] + rows, cutoff=MON)
    assert not result.exclusions
    assert [(v["series"], v["value"]) for v in result.values] == [
        ("px-a", "100"),
        ("px-b", "73"),
        ("fix", "1.25"),
        ("macro", "0"),
    ]
    assert all(v["evidence_label"] == "synthetic" for v in result.values)
    assert [r["series"]["subject"]["listing"] for r in result.provenance[:2]] == [
        "list-a",
        "list-b",
    ]
    assert result.provenance[3]["event"]["published_at"] == "2026-03-09T19:59:00+00:00"
    json.dumps(result.provenance)
    assert feature.fallback(rows, cutoff=MON) == result.text_summary
    assert (
        "SYNTHETIC" in result.text_summary
        and "px-a=100 USD/share" in result.text_summary
    )


def test_fixing_direction_and_time():
    fixing = panel()[2]
    assert (fixing.series.subject.numerator, fixing.series.subject.denominator) == (
        "USD",
        "EUR",
    )
    assert quote(fixing, "USD", "EUR") == Decimal("1.25")
    assert quote(fixing, "EUR", "USD") == Decimal("0.8")
    with pytest.raises(ValueError):
        quote(fixing, "USD", "JPY")
    early = replace(fixing, event=event("early", dt("2026-03-09T15:59Z")))
    assert not load([early], cutoff=MON).values


def test_no_carry_no_backfill_and_explicit_revision():
    rows = panel()
    revised = replace(
        rows[0],
        value=Decimal(102),
        event=replace(event("correction", LATE), revision=2),
    )
    rows.insert(0, revised)
    assert load(rows, cutoff=MON).values[0]["value"] == "100"
    assert load(rows, cutoff=TUE).exclusions == [
        "px-a:unavailable",
        "px-b:unavailable",
        "fix:unavailable",
        "macro:unavailable",
    ]
    after = load(rows, observed=MON, cutoff=TUE)
    assert after.values[0]["value"] == "102"
    assert after.provenance[0]["event"]["id"] == "correction"
    assert load(rows, observed=MON, cutoff=FRI).exclusions == ["future_session"]


def test_no_mixed_sources_or_ambiguous_winner():
    rows = panel()
    wrong = replace(rows[0], series=replace(A, source="other"))
    assert load([wrong], cutoff=MON).values == []
    rows.append(replace(rows[1], value=Decimal(74)))
    assert load(rows, cutoff=MON).exclusions == ["px-b:ambiguous"]
    assert load(rows, cutoff=MON) == load(rows[::-1], cutoff=MON)


def test_post_close_print_never_joins_same_close():
    raw = replace(panel()[0], event=replace(event("after", LATE), effective_at=CLOSE))
    assert not load([raw], cutoff=MON).values
    assert load([raw], observed=MON, cutoff=TUE).values[0]["value"] == "100"


def test_split_is_separate_and_both_gates_matter():
    prior, other = panel()[:2]
    effective = dt("2026-03-10T13:30Z")
    action = Split("eq-a", replace(event("split"), effective_at=effective), Decimal(2))
    current = Observation(
        A, TUE, Decimal(50), event("current", dt("2026-03-10T20:00Z"))
    )
    assert adjusted(prior, action, session(MON)) == 100
    assert adjusted(prior, action, session(TUE)) == 50
    assert adjusted(current, action, session(TUE)) == 50
    assert adjusted(other, action, session(TUE)) == 73
    late = replace(
        action, event=replace(action.event, published_at=dt("2026-03-10T20:01Z"))
    )
    assert adjusted(prior, late, session(TUE)) == 100
    assert prior.value == 100 and current.value == 50


def test_invalid_split_and_unavailable_raw_close():
    price = panel()[0]
    action = Split("eq-a", event("invalid"), Decimal(0))
    with pytest.raises(ValueError, match="ratio"):
        adjusted(price, action, session(MON))
    premature = replace(price, event=event("pre", dt("2026-03-09T19:59Z")))
    with pytest.raises(ValueError, match="unavailable"):
        adjusted(premature, replace(action, ratio=Decimal(2)), session(MON))


def test_delayed_revision_preserves_previously_known_value():
    original = panel()[0]
    correction = replace(
        original,
        value=Decimal(97),
        event=replace(event("amend"), revision=2, known_at=LATE, retrieved_at=LATE),
    )
    rows = [correction, original]
    assert load(rows, cutoff=MON).values[0]["value"] == "100"
    assert load(rows, cutoff=TUE, observed=MON).values[0]["value"] == "97"
