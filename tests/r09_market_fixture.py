"""R09 synthetic session model. No real tickers, observations or exchange rules."""

from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from macropulse.features import FeatureDescriptor, FeatureResult, build_default_registry
from macropulse.features.releases_timeline import (
    TimelineEventKind,
    align_publication_to_session,
    build_default_timeline_registry,
)


def utc(stamp: datetime) -> datetime:
    if stamp.utcoffset() is None:
        raise ValueError("unknown time zone")
    return stamp.astimezone(UTC)


@dataclass(frozen=True)
class Listing:
    issuer: str
    instrument: str
    listing: str
    venue: str
    symbol: str
    country: str = "USA"


@dataclass(frozen=True)
class Fixing:
    venue: str
    numerator: str
    denominator: str


@dataclass(frozen=True)
class Series:
    id: str
    subject: Listing | Fixing | str
    currency: str
    unit: str
    basis: str
    source: str = "synthetic-tape"


A = Series(
    "px-a",
    Listing("co-a", "eq-a", "list-a", "east", "ZZTEST"),
    "USD",
    "USD/share",
    "raw",
)
B = Series(
    "px-b",
    Listing("co-b", "eq-b", "list-b", "west", "ZZTEST"),
    "USD",
    "USD/share",
    "raw",
)
MACRO = Series("macro", "USA-test-growth", "", "percent", "as published")
PAIR = Fixing("fix-london", numerator="USD", denominator="EUR")
FX = Series(
    "fix", PAIR, PAIR.numerator, f"{PAIR.numerator}/{PAIR.denominator}", "fixing"
)
PANEL = (A, B, FX, MACRO)


@dataclass(frozen=True)
class Session:
    venue: str
    day: date
    zone: str
    opened: datetime
    closed: datetime

    def alignment(self, publication: datetime):
        row = {
            "symbol": self.venue,
            "date": self.day.isoformat(),
            "vintage": self.day.isoformat(),
            "close_time": self.closed.isoformat(),
            "release_time": (self.closed + timedelta(minutes=5)).isoformat(),
        }
        return align_publication_to_session(
            [row],
            utc(publication).isoformat(),
            cutoff=self.closed.isoformat(),
            cutoff_precision="instant",
        )


def session(day: date, venue: str = "east") -> Session | None:
    # Fictional 2026 calendar. No inference outside this tiny served sample.
    if day not in {date(2026, 3, n) for n in (6, 9, 10, 11, 13)}:
        return None
    zone, start, end = {
        "east": ("America/New_York", "09:30", "16:00"),
        "west": ("America/Chicago", "08:30", "15:00"),
        "fix-london": ("Europe/London", "15:59", "16:00"),
    }[venue]
    if day.day == 11 and venue != "fix-london":
        end = "13:00" if venue == "east" else "12:00"

    def instant(clock):
        return (
            datetime.fromisoformat(f"{day}T{clock}")
            .replace(tzinfo=ZoneInfo(zone))
            .astimezone(UTC)
        )

    return Session(venue, day, zone, instant(start), instant(end))


@dataclass(frozen=True)
class Event:
    id: str
    published_at: datetime | None
    known_at: datetime | None
    retrieved_at: datetime
    effective_at: datetime
    revision: int = 1
    origin: str = "synthetic-official"

    def available(self, market: Session) -> bool:
        if (
            self.origin != "synthetic-official"
            or not self.published_at
            or not self.known_at
        ):
            return False
        try:
            utc(self.retrieved_at)  # provenance only, never a publication proxy
            gate = max(utc(self.known_at), utc(self.effective_at))
            return (
                gate <= market.closed and market.alignment(self.published_at).available
            )
        except ValueError:
            return False


@dataclass(frozen=True)
class Observation:
    series: Series
    day: date
    value: Decimal
    event: Event


@dataclass(frozen=True)
class Split:
    instrument: str
    event: Event
    ratio: Decimal


def adjusted(price: Observation, action: Split, market: Session) -> Decimal:
    listing = price.series.subject
    if not isinstance(listing, Listing) or price.series.basis != "raw":
        raise ValueError("expected raw equity")
    original = session(price.day, listing.venue)
    if not original or not eligible(price, market):
        raise ValueError("unavailable raw price")
    if action.ratio <= 0:
        raise ValueError("invalid split ratio")
    if action.instrument != listing.instrument or not action.event.available(market):
        return price.value
    if original.closed >= utc(action.event.effective_at):
        return price.value
    return price.value / action.ratio


def quote(fix: Observation, numerator: str, denominator: str) -> Decimal:
    if fix.series != FX or fix.value <= 0:
        raise ValueError("invalid fixing")
    if (numerator, denominator) == (PAIR.numerator, PAIR.denominator):
        return fix.value
    if (denominator, numerator) == (PAIR.numerator, PAIR.denominator):
        return Decimal(1) / fix.value
    raise ValueError("unrelated currencies")


def eligible(row: Observation, market: Session) -> bool:
    if not row.event.available(market):
        return False
    if row.series == MACRO:
        return True
    subject = row.series.subject
    if not isinstance(subject, (Listing, Fixing)):
        return False
    local = session(row.day, subject.venue)
    return bool(local and local.closed <= utc(row.event.effective_at) <= market.closed)


def select_vintage(
    rows: list[Observation], series: Series, observed: date, market: Session
) -> tuple[Observation | None, str]:
    candidates = [
        r
        for r in rows
        if r.day == observed and r.series == series and eligible(r, market)
    ]
    if not candidates:
        return None, "unavailable"
    latest = max(r.event.revision for r in candidates)
    winners = {r for r in candidates if r.event.revision == latest}
    if len(winners) != 1:
        return None, "ambiguous"
    return winners.pop(), ""


def load(
    rows: list[Observation], *, cutoff: date, observed: date | None = None
) -> FeatureResult:
    """Exact session keys. Omit missing legs explicitly. No carry forward."""
    market = session(cutoff)
    observed = observed or cutoff
    values, trace, excluded = [], [], []
    if market is None or session(observed) is None:
        excluded.append("non_trading")
    elif observed > cutoff:
        excluded.append("future_session")
    else:
        for series in PANEL:
            row, reason = select_vintage(rows, series, observed, market)
            if row is None:
                excluded.append(f"{series.id}:{reason}")
                continue
            values.append(
                {
                    "series": series.id,
                    "value": str(row.value),
                    "unit": series.unit,
                    "evidence_label": "synthetic",
                }
            )
            trace.append(
                {
                    "series": asdict(series),
                    "day": row.day.isoformat(),
                    "event": {
                        k: utc(v).isoformat() if isinstance(v, datetime) else v
                        for k, v in asdict(row.event).items()
                    },
                }
            )
    data = [f"{v['series']}={v['value']} {v['unit']}" for v in values]
    return FeatureResult(
        feature_id="r09-market",
        values=values,
        text_summary="SYNTHETIC | " + " | ".join(data + excluded),
        provenance=trace,
        units=[v["unit"] for v in values],
        dates=[observed.isoformat()],
        exclusions=excluded,
        warnings=["Synthetic only"],
        parameters={
            "cutoff": market.closed.isoformat() if market else None,
            "basis": "raw",
        },
    )


def load_rows(
    rows: list[dict], *, cutoff: date, observed: date | None = None
) -> FeatureResult:
    """FeatureLoader boundary. Accept only the fixture's labeled dictionary rows."""
    series_by_id = {s.id: s for s in PANEL}
    observations = []
    for row in rows:
        series = series_by_id.get(row["series_id"])
        if (
            series is None
            or row["source"] != series.source
            or row["evidence_label"] != "synthetic"
        ):
            raise ValueError("unexpected synthetic series identity")
        observations.append(
            Observation(series, row["day"], row["value"], Event(**row["event"]))
        )
    return load(observations, cutoff=cutoff, observed=observed)


def register():
    features = build_default_registry()
    timeline = build_default_timeline_registry()
    features.register(
        FeatureDescriptor(
            id="r09-market",
            nav_label="Synthetic panel",
            order=9,
            capabilities=frozenset({"text_summary"}),
            loader=load_rows,
            fallback=lambda rows, **kw: load_rows(rows, **kw).text_summary,
            widget_namespace="r09-market",
        )
    )
    instruments = {s.subject.instrument: s.subject for s in (A, B)}

    def resolve(instrument):
        item = instruments[instrument]
        return {"economies": [item.country], "label": f"{item.venue}:{item.symbol}"}

    timeline.register(
        TimelineEventKind(
            id="r09-split",
            label="Synthetic split",
            order=9,
            capabilities=frozenset({"as_of_alignment"}),
            resolver=resolve,
        )
    )
    return features, timeline
