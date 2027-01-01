"""Raw annual Okun window and evidence shared by preview and estimation."""

from dataclasses import asdict, dataclass

from macropulse.analysis import research as lab

PRESET = lab.request_from_preset("okun")
INDICATORS = (PRESET.x_indicator, PRESET.y_indicator)
METHOD = "okun/1"


def selection(rows, country, start, end):
    """Restrict both legs before admission, vintage selection and transformation."""
    return [
        row
        for row in rows
        if row["country_iso3"] == country
        and row["indicator_id"] in INDICATORS
        and (start is None or str(start) <= row["period"][:4] <= str(end))
    ]


def missing(reason):
    return {
        "sampleId": None,
        "n": 0,
        "gaps": [],
        "rows": [],
        "excluded": [],
        "status": "missing",
        "reason": reason,
        "diagnostics": None,
    }


def _values(observations):
    return {int(row["period"][:4]): row["value"] for row in observations}


def _reasons(year, start, growth, unemployment):
    reasons = []
    if year == start:
        reasons.append("boundary")
    elif unemployment.get(year - 1) is None:
        reasons.append("previous")
    if unemployment.get(year) is None:
        reasons.append("unemployment")
    if growth.get(year) is None:
        reasons.append("growth")
    return reasons


@dataclass(frozen=True)
class Window:
    """One admitted vintage per raw input, already restricted to the chosen years."""

    request: lab.ResearchRequest
    growth: list[dict]
    unemployment: list[dict]
    start: int
    end: int

    @classmethod
    def from_selected(cls, country, rows, start, end):
        request = lab.request_from_preset(
            "okun",
            country_order=[country],
            date_range=(f"{start}-01-01", f"{end}-01-01"),
        )
        xs, ys = [], []
        for row in rows:
            key = row["indicator_id"]
            if (
                key not in INDICATORS
                or row["country_iso3"] != country
                or row["frequency"] != "annual"
                or row["unit"] != lab.indicator_unit(key)
                or not start <= int(row["period"][:4]) <= end
            ):
                raise ValueError("Expected one raw annual Okun window")
            (xs if key == request.x_indicator else ys).append(row)
        return cls(request, xs, ys, start, end)

    def preview(self):
        # Use the same transform and exact-calendar matcher without fitting.
        options = asdict(self.request)
        options.pop("annual_policy")
        return self.evidence(
            lab.build_pair_sample(self.growth, self.unemployment, **options)
        )

    def evidence(self, sample):
        growth, unemployment = _values(self.growth), _values(self.unemployment)
        rows = []
        for point in sample.points:
            year = int(point.y_period[:4])
            rows.append(
                {
                    "year": year,
                    "g": point.x_value,
                    "u": unemployment[year],
                    "previous": unemployment[year - 1],
                    "change": point.y_value,
                    "lag": growth.get(year - 1),
                }
            )
        years = {row["year"] for row in rows}
        excluded = [
            {
                "year": year,
                "reasons": _reasons(year, self.start, growth, unemployment),
            }
            for year in range(self.start, self.end + 1)
            if year not in years
        ]
        gaps = [
            item["year"]
            for item in excluded
            if rows and rows[0]["year"] < item["year"] < rows[-1]["year"]
        ]
        reason = "short" if len(rows) < 20 else "gaps" if gaps else None
        return {
            "sampleId": lab.sample_identity(sample),
            "n": len(rows),
            "rows": rows,
            "excluded": excluded,
            "gaps": gaps,
            "status": "preview" if rows else "missing",
            "reason": reason if rows else "no_pairs",
            "diagnostics": None,
        }
