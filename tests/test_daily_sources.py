import json
from datetime import date, datetime, timedelta

import pytest

from macropulse.daily.sources import (
    BLS_API,
    RSS,
    SOFR_API,
    TEMP_SERIES,
    TOTAL_SERIES,
    collect,
)


def _items(*items):
    return (
        "<rss><channel>"
        + "".join(
            f"<item><title>{title}</title><link>{url}</link>"
            f"<pubDate>{stamp}</pubDate></item>"
            for title, url, stamp in items
        )
        + "</channel></rss>"
    ).encode()


def test_ecb_wages_parse_an_official_annual_table_only():
    base = "https://www.ecb.europa.eu"
    good = f"{base}/press/pr/date/2030/html/ecb.pr301218~ok.en.html"
    fake = "https://www.ecb.europa.eu.example/press/pr/date/2030/html/ecb.pr301218~fake.en.html"
    future = f"{base}/press/pr/date/2030/html/ecb.pr301219~future.en.html"
    responses = {
        RSS["ecb"]: _items(
            ("ECB wage tracker next year", future, "Thu, 19 Dec 2030 13:00:00 +0100"),
            ("ECB wage tracker next year", fake, "Wed, 18 Dec 2030 14:00:00 +0100"),
            ("ECB wage tracker next year", good, "Wed, 18 Dec 2030 12:00:00 +0100"),
            ("ECB wage tracker next year", good, "Wed, 18 Dec 2030 12:00:00 +0100"),
        ),
        good: b"""
        <table><tr><td>2030</td><td>99</td></tr></table>
        <table>
          <tr><td></td><th><a>Headline indicator</a></th>
          <th>With unsmoothed one-off payments</th><th>Excluding one-off payments</th>
          <th><strong>Share of employees</strong></th></tr>
          <tr><td>2030</td><td><em>2.5</em></td><td>2.9</td><td>2.7</td><td>44.3</td></tr>
          <tr><td>2031</td><td>2.9</td><td>2.9</td><td>2.8</td><td>35.2</td></tr>
          <tr><td>Q1 2031</td><td>2.1</td><td>1.9</td><td>3.8</td><td>14.2</td></tr>
        </table>
        """,
    }
    [item] = collect(
        "ecb",
        responses.__getitem__,
        datetime.fromisoformat("2030-12-19T10:00:00+00:00"),
    )
    assert item["kind"] == "signal"
    assert item["metric"] == "wages"
    assert item["urls"] == [good]
    assert item["values"] == {
        "year_now": 2030,
        "year_next": 2031,
        "headline_now": 2.5,
        "headline_next": 2.9,
        "raw_now": 2.9,
        "raw_next": 2.9,
        "coverage_now": 44.3,
        "coverage_next": 35.2,
    }


def test_policy_keeps_one_decision_and_cutoff_eligible_links():
    base = "https://www.federalreserve.gov/newsevents/pressreleases/"
    decision = base + "monetary20261209a.htm"
    projection = base + "monetary20261209b.htm"
    responses = {
        RSS["fed"]: _items(
            (
                "Federal Reserve issues FOMC statement",
                decision,
                "Wed, 9 Dec 2026 19:00:00 GMT",
            ),
            (
                "Federal Reserve Board and Federal Open Market Committee release economic projections",
                projection,
                "Wed, 9 Dec 2026 19:00:00 GMT",
            ),
        ),
        decision: "<p>The Committee decided to lower the target range for the federal funds rate by ¼ percentage point to 4 to 4¼ percent.</p>".encode(),
    }
    assert not collect(
        "fed",
        responses.__getitem__,
        datetime.fromisoformat("2026-12-09T18:59:00+00:00"),
    )
    [item] = collect(
        "fed",
        responses.__getitem__,
        datetime.fromisoformat("2026-12-09T19:00:00+00:00"),
    )
    assert item["urls"] == [decision, projection]
    assert item["published"] == "2026-12-09T14:00:00-05:00"
    assert item["kind"] == "major"
    assert item["values"] == {"lower": 4, "upper": 4.25, "change": -25}


def test_sofr_compares_preceding_60_days_and_ignores_unpublished_trades():
    first = date(2026, 9, 1)
    days = [first + timedelta(days=i) for i in range(100)]
    days = [day for day in days if day.weekday() < 5][:65]
    params = [(4.0, 8)] * 60 + [(4.01, 8), (4.02, 9), (4.03, 10), (4.08, 11), (4.5, 20)]
    rows = [
        {
            "type": "SOFR",
            "effectiveDate": day.isoformat(),
            "percentRate": rate,
            "percentPercentile99": rate + spread / 100,
            "volumeInBillions": 3200,
        }
        for day, (rate, spread) in zip(days, params, strict=True)
    ]
    cutoff = datetime.fromisoformat(f"{days[-1]}T12:00:00-05:00")
    results = collect(
        "nyfed", {SOFR_API: json.dumps({"refRates": rows}).encode()}.__getitem__, cutoff
    )
    lookup = {item["day"]: item for item in results}
    assert days[-1].isoformat() not in lookup
    assert lookup[days[59].isoformat()]["kind"] == "library"
    assert "threshold" not in lookup[days[59].isoformat()]["values"]
    assert lookup[days[60].isoformat()]["kind"] == "library"
    assert lookup[days[61].isoformat()]["kind"] == "signal"
    assert lookup[days[62].isoformat()]["values"]["hits"] == 2
    latest = lookup[days[63].isoformat()]
    assert latest["values"]["threshold"] == 8
    assert latest["values"]["change"] == 5
    assert latest["values"]["hits"] == 2
    assert latest["trend"][-3:] == [9, 10, 11]
    assert latest["published"] == ""


def _bls_payload(series_id, levels):
    return json.dumps(
        {
            "status": "REQUEST_SUCCEEDED",
            "Results": {
                "series": [
                    {
                        "seriesID": series_id,
                        "data": [
                            {
                                "year": "2026",
                                "period": f"M{month:02d}",
                                "value": level,
                                "footnotes": [{"code": "P"}] if month == 11 else [],
                            }
                            for month, level in levels.items()
                        ],
                    }
                ]
            },
        }
    ).encode()


def test_jobs_joins_seasonally_adjusted_months_and_marks_latest_vintage():
    temp = {7: "100", 8: "99", 9: "98", 10: "97", 11: "96", 13: "500"}
    total = {7: "200", 8: "201", 9: "202", 10: "203", 11: "204"}
    responses = {
        BLS_API + TEMP_SERIES: _bls_payload(TEMP_SERIES, temp),
        BLS_API + TOTAL_SERIES: _bls_payload(TOTAL_SERIES, total),
    }
    cutoff = datetime.fromisoformat("2026-12-19T00:00:00+00:00")
    [item] = collect("bls", responses.__getitem__, cutoff)
    assert item["day"] == "2026-11-30"
    assert item["period"] == "2026-11"
    assert item["published"] == ""
    assert item["provisional"]
    assert item["kind"] == "library"
    assert item["values"]["temp3"] == round((96 / 99 - 1) * 100, 6)
    assert item["values"]["total3"] == round((204 / 201 - 1) * 100, 6)
    assert item["values"]["months"] == 2
    del temp[9]
    responses[BLS_API + TEMP_SERIES] = _bls_payload(TEMP_SERIES, temp)
    with pytest.raises(ValueError, match="不齐全"):
        collect("bls", responses.__getitem__, cutoff)
