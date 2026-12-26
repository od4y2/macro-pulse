from copy import deepcopy
from datetime import datetime

import pytest

from macropulse.daily.cross import CURRENCIES, FX_URL, UST_URL, collect, connect

DAYS = [f"2026-12-{i:02d}" for i in (4, 7, 8, 9, 10, 11, 14, 15, 16, 17, 18)]
CUTOFF = datetime.fromisoformat("2026-12-19T00:00:00+00:00")


def fixture(usd=0.98, two=4.1):
    fx = []
    bonds = []
    for i, day in enumerate(DAYS):
        # Same EUR cross for most currencies. JPY gives back the dollar gain.
        price = 1.01 if i < 5 else (1 if i == 5 else usd)
        rate = 4 if i < 5 else (4.05 if i == 5 else two)
        rates = {
            "USD": price,
            **{k: 2 for k in CURRENCIES if k != "EUR"},
            "JPY": 100 * price,
        }
        quotes = "".join(f'<Cube currency="{k}" rate="{v}"/>' for k, v in rates.items())
        fx.append(f'<Cube time="{day}">{quotes}</Cube>')
        bonds.append(
            f"<entry><updated>{day}T20:49:18Z</updated><properties><NEW_DATE>{day}T00:00:00</NEW_DATE><BC_2YEAR>{rate}</BC_2YEAR><BC_10YEAR>4.20</BC_10YEAR></properties></entry>"
        )
    return {
        FX_URL: ("<Cube>" + "".join(reversed(fx)) + "</Cube>").encode(),
        UST_URL.format(year=2026): ("<feed>" + "".join(bonds) + "</feed>").encode(),
    }


def readings(files, cutoff=CUTOFF):
    return [
        row for key in ("fx", "ust") for row in collect(key, files.__getitem__, cutoff)
    ]


def test_xml_as_of_and_constant_currency_universe():
    files = fixture()
    rows = readings(files, datetime.fromisoformat("2026-12-18T20:49:17Z"))
    assert max(r["day"] for r in rows) == DAYS[-2]
    rows = readings(files)
    fx, ust = (
        next(r for r in rows if r["id"] == f"{key}:{DAYS[5]}") for key in ("fx", "ust")
    )
    assert fx["values"]["EUR"] == 1 and fx["values"]["JPY"] == 0
    assert fx["values"]["up"] == 8 and fx["values"]["down"] == 0
    assert fx["kind"] == "signal" and fx["start"] == ust["start"] == DAYS[0]
    assert ust["values"] == {
        "two": 4.05,
        "ten": 4.2,
        "two5": 5,
        "ten5": 0,
        "spread": 15,
    }
    assert not ust["published"] and not fx["published"]
    files[FX_URL] = files[FX_URL].replace(b'currency="JPY"', b'currency="ZAR"', 1)
    with pytest.raises(ValueError):
        readings(files)


def test_supplement_uses_the_same_dates_without_changing_frozen_dollar_evidence():
    files = fixture()
    original = readings(files)
    # CNY is constant against the dollar, KRW changes and only BRL conflicts.
    for price in (b"0.98", b"1", b"1.01"):
        usd = b'<Cube currency="USD" rate="' + price + b'"/>'
        files[FX_URL] = files[FX_URL].replace(
            usd,
            usd
            + (
                f'<Cube currency="CNY" rate="{7 * float(price)}"/>'
                '<Cube currency="KRW" rate="1400"/><Cube currency="ZAR" rate="bad"/>'
                '<Cube currency="BRL" rate="6"/><Cube currency="BRL" rate="5"/>'
            ).encode(),
        )
    actual = readings(files)
    last = next(row for row in actual if row["id"] == "fx:" + DAYS[-1])
    assert last["fx_supplement"] == {
        "CNY": 0,
        "KRW": 2.04081633,
        "BRL": None,
        "INR": None,
        "MXN": None,
        "ZAR": None,
    }
    assert connect(actual, [], "2026-12-19") == connect(original, [], "2026-12-19")
    for row in actual + original:
        row.pop("fx_supplement", None)
    assert actual == original


@pytest.mark.parametrize(
    "usd,two,state", [(0.98, 4.1, "支持"), (1.03, 4.1, "削弱"), (1, 4.07, "证据混合")]
)
def test_nonoverlapping_followup_and_immutable_origin(usd, two, state):
    rows = readings(fixture(usd, two))
    first = connect(rows, [], "2026-12-12")
    assert first and first[0]["evidence"] == ["fx:" + DAYS[5], "ust:" + DAYS[5]]
    frozen = deepcopy(first)
    pending = connect(rows, first, "2026-12-17")
    assert pending[0]["state"] == "待验证"
    final = connect(rows, pending, "2026-12-19")
    assert final[0]["state"] == state
    assert frozen == first and connect(rows, final, "2026-12-12") == first


def test_dates_must_match_and_small_changes_do_not_trigger():
    rows = readings(fixture(usd=0.999, two=4.06))
    assert not connect(rows, [], "2026-12-19")
    rows = readings(fixture())
    assert not connect(rows, [], "2026-12-30")
    latest = [r for r in rows if r["day"] == DAYS[-1]]
    assert not connect([latest[0], dict(latest[1], stale=True)], [], "2026-12-19")
    assert not connect([latest[0], dict(latest[1], start=DAYS[4])], [], "2026-12-19")
