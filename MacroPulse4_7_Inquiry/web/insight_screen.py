"""Chronological annual screens, kept separate from the descriptive full fit."""

from statistics import NormalDist, median

from macropulse.analysis.factors import fit

# Each term is assessed conditional on the other predictor. Inflation is an
# exploratory candidate beyond the preset growth question.
CANDIDATES = (
    ("growth", "inflation"),
    ("lag_growth", "inflation"),
    ("inflation", "growth"),
)
MINIMUM = 14  # 12 (four rows per parameter) after dropping a year and its lag use.
Z = NormalDist().inv_cdf(1 - 0.05 / (2 * len(CANDIDATES) * 2))


def unusual(rows):
    """Flag large unemployment changes against ten preceding calendar years."""
    changes = {r["year"]: r["delta"] for r in rows}
    flags = []
    for y, value in sorted(changes.items()):
        past = [changes[t] for t in range(y - 10, y) if t in changes]
        if len(past) < 8:
            continue
        center = median(past)
        mad = median(abs(v - center) for v in past)
        if mad and abs(value - center) > 3 * 1.4826 * mad:
            flags.append(y)
    return flags


def _term(rows, terms):
    result = fit(rows, terms)
    if result["status"] != "ok":
        return None, result["status"]
    return result["terms"][1], "ok"


def _candidate(terms, samples):
    result = {"term": terms[0], "windows": [{"n": len(s)} for s, _ in samples]}
    direction = None
    for window, (rows, span) in zip(result["windows"], samples, strict=True):
        if len(rows) < MINIMUM:
            return {**result, "status": "short"}
        if len(rows) < 0.8 * span:
            return {**result, "status": "coverage"}
        term, status = _term(rows, terms)
        if term is None:
            return {**result, "status": status}
        estimate, se = term["estimate"], term["se"]
        window.update(estimate=estimate, se=se)
        if direction is not None and estimate * direction <= 0:
            return {**result, "status": "reversal"}
        if abs(estimate) <= Z * se:
            return {**result, "status": "uncertain"}
        direction = estimate
        # Deleting a calendar year must also remove its use as next year's base.
        for dropped in rows:
            y = dropped["year"]
            reduced = [r for r in rows if r["year"] not in (y, y + 1)]
            trial, _ = _term(reduced, terms)
            if trial is None:
                reason = "unavailable"
            elif trial["estimate"] * estimate <= 0:
                reason = "direction"
            elif not 0.5 <= trial["estimate"] / estimate <= 1.5:
                reason = "magnitude"
            else:
                continue
            # Report only the first failing refit. A gap or the window boundary
            # can leave just one observation to omit, even if y + 1 exists elsewhere.
            window["sensitivity"] = {
                "omitted": [r["year"] for r in rows if r["year"] in (y, y + 1)],
                "n": len(reduced),
                "estimate": trial["estimate"] if trial is not None else None,
                "reason": reason,
            }
            return {**result, "status": "sensitive"}
    return {**result, "status": "stable"}


def screen(rows, start, end):
    split = (start + end) // 2
    # Gap avoids sharing the last development-year level with a holdout change.
    samples = [
        ([r for r in rows if start <= r["year"] <= split], split - start + 1),
        ([r for r in rows if split + 2 <= r["year"] <= end], end - split - 1),
    ]
    return {
        "split": split,
        "unusual": unusual(rows),
        "candidates": [_candidate(terms, samples) for terms in CANDIDATES],
    }
