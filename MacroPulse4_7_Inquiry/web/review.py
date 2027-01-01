"""Recompute native research downloads with the existing offline tools, in RAM."""

from io import BytesIO

from macropulse.analysis.pair_evidence import visible_window
from scripts import research_report, verify_research

from web.pair_results import presentation

LIMIT = 32 * 1024 * 1024
VIEWS = ("all", "later", "marked")


class _Upload:
    """File-like adapter for verify(). Never open a user-supplied filename."""

    def __init__(self, payload):
        self.payload = payload

    def open(self, mode):
        if mode != "rb":
            raise ValueError
        return BytesIO(self.payload)


def _summary(run):
    sample = run.sample
    _, evidence = presentation(run, run.annual_policy)
    return {
        **run.summary(),
        "code_sha": run.code_sha,
        **evidence,
        "segments": [
            {
                "name": w.window.label,
                "first": w.actual_start_year,
                "last": w.actual_end_year,
                "n": w.fit.n,
                "slope": visible_window(w, sample.points).slope,
            }
            for w in run.windows
        ],
        "definition": {
            name: getattr(sample, name)
            for name in (
                "x_indicator",
                "x_transform",
                "x_unit",
                "y_indicator",
                "y_transform",
                "y_unit",
                "frequency",
                "aggregation",
                "lag_steps",
                "mode",
                "countries",
                "y_country_iso3",
                "date_range",
                "vintage_policy",
            )
            if hasattr(sample, name)
        },
        "windows": len(run.windows),
        "snapshot": run.snapshot,
    }


def _changes(first, second):
    def index(sample):
        return {(p.country_iso3, p.x_period, p.y_period): p for p in sample.points}

    def values(point):
        return [point.x_value, point.y_value] if point else None

    a, b = index(first), index(second)
    for key in sorted(a.keys() | b.keys()):
        before, after = a.get(key), b.get(key)
        if before != after:
            yield {"key": key, "before": values(before), "after": values(after)}


def inspect(first: bytes, second: bytes | None = None, *, report=False, view="all"):
    if view not in VIEWS or (not report and view != "all"):
        raise ValueError
    files = [first] if second is None else [first, second]
    if any(not data or len(data) > LIMIT for data in files) or (
        report and second is not None
    ):
        raise ValueError
    runs = [verify_research.verify(_Upload(data)) for data in files]
    if report:
        html = research_report.render(runs[0], view=view)
        return {"html": html, "run": _summary(runs[0]), "view": view}
    result = {"runs": [_summary(run) for run in runs]}
    if second is not None:
        diff = verify_research.compare(*runs)
        a, b = (run.sample for run in runs)
        diff["conditions"] = [
            k for k in ("countries", "date_range") if getattr(a, k) != getattr(b, k)
        ]
        if "pairs" in diff:
            diff["changes"] = list(_changes(a, b))
        result["comparison"] = diff
    return result
