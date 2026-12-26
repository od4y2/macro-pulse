"""Read-only acceptance against the same local service. Never log raw series."""

import json
from decimal import Decimal

from macropulse.views.overview import HEADLINE_INDICATORS
from web.snapshot import OUTPUT, SERVICE, QueryServiceClient


def check():
    data = json.loads(OUTPUT.read_text(encoding="utf-8"))
    client = QueryServiceClient(SERVICE)
    n = valid = unavailable = changes = missing = 0
    for i, key in enumerate(HEADLINE_INDICATORS):
        rows = client.observations(
            indicator_id=key, latest_vintage=True, revision=data["revision"]
        )
        assert rows
        n += len(rows)
        for e in data["economies"]:
            card = e["cards"][i]
            assert card["indicator_id"] == key
            group = sorted(
                (r for r in rows if r["country_iso3"] == e["iso"]),
                key=lambda r: r["period"],
            )
            assert len(group) == len(card["points"])
            for row, p in zip(group, card["points"], strict=True):
                assert all(
                    row[k] == p[k]
                    for k in (
                        "period",
                        "value",
                        "missing_reason",
                        "vintage",
                        "evidence_label",
                        "quality_grade",
                    )
                )
                assert (p["provider"], p["code"]) == (
                    row["source"]["system"],
                    row["source"]["code"],
                )
                missing += int(p["value"] is None)
            observed = [r for r in group if r["value"] is not None]
            if not observed:
                unavailable += 1
                assert card["latest"] is None
                continue
            valid += 1
            latest = observed[-1]
            assert all(
                latest[k] == card["latest"][k]
                for k in ("value", "period", "frequency", "unit")
            )
            if c := card["change"]:
                prior = observed[-2]
                assert (
                    c["prior_period"] == prior["period"]
                    and c["prior_value"] == prior["value"]
                )
                delta = Decimal(str(latest["value"])) - Decimal(str(prior["value"]))
                assert c["direction"] == (
                    "down" if delta < 0 else "up" if delta > 0 else "unchanged"
                )
                changes += 1
    assert n == sum(len(c["points"]) for e in data["economies"] for c in e["cards"])
    print(
        f"{n} rows matched, {missing} nulls, {valid} latest, {changes} changes, {unavailable} unavailable"
    )


if __name__ == "__main__":
    check()
