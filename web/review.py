"""Recompute native research downloads with the existing offline tools, in RAM."""

from io import BytesIO

from scripts import research_report, verify_research

LIMIT = 32 * 1024 * 1024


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
    return {
        **run.summary(),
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
                "date_range",
                "vintage_policy",
            )
        },
        "windows": len(run.windows),
        "snapshot": run.snapshot,
    }


def inspect(first: bytes, second: bytes | None = None, *, report=False):
    files = [first] if second is None else [first, second]
    if any(not data or len(data) > LIMIT for data in files) or (
        report and second is not None
    ):
        raise ValueError
    runs = [verify_research.verify(_Upload(data)) for data in files]
    if report:
        html = research_report.render(runs[0])
        return {"html": html, "run": _summary(runs[0])}
    result = {"runs": [_summary(run) for run in runs]}
    if second is not None:
        result["comparison"] = verify_research.compare(*runs)
    return result
