"""Explicit briefing actions. A browser can select a report, never its contents."""

import json

from starlette.datastructures import Headers

from web import brief_analysis

PREVIEW = "preview"
GENERATE = "generate-once"
INTERPRET = "interpret-once"
ACTIONS = {
    "/api/briefing": PREVIEW,
    "/api/briefing/ai": GENERATE,
    "/api/brief-topics/analysis": INTERPRET,
}
_FIELDS = {GENERATE: {"country"}, INTERPRET: {"country", "topic", "lang"}}


def allowed(intent, headers: Headers, params, origin, ai):
    if (
        headers.getlist("Origin") != [origin]
        or headers.getlist("X-MacroPulse-Intent") != [intent]
        or headers.getlist("Content-Length") not in ([], ["0"])
        or "Transfer-Encoding" in headers
    ):
        return False
    if intent == PREVIEW:
        return True
    if (
        ai is None
        or headers.getlist("Sec-Fetch-Site") != ["same-origin"]
        or len(headers.getlist("X-MacroPulse-Batch")) != 1
        or len(headers.getlist("X-MacroPulse-Report")) != 1
        or set(params) != _FIELDS[intent]
    ):
        return False
    return intent != INTERPRET or (
        params["lang"] in ("en", "zh")
        and not headers["X-MacroPulse-Batch"].startswith("saved.")
    )


def _current(store, pin):
    return not store.warning and getattr(store.batch, "batch_id", None) == pin


def interpret(store, ai, headers, params, report, *, public):
    lang, topic = params["lang"], params["topic"]
    pin = headers["X-MacroPulse-Batch"]
    note = report["topics"][int(lang == "en")].get(topic)
    if not note or not note["series"]:
        return 422, {}
    ref = note["input_id"]
    if ref != headers["X-MacroPulse-Report"] or not _current(store, pin):
        return 409, {}
    if not (
        public and getattr(store.batch, "frozen", False)
    ) and not brief_analysis.current(store.batch):
        return 409, {}
    task = {"country": params["country"], "topic": topic, "lang": lang}
    state = ai.status(
        {"report_id": f"topic/{ref}/{lang}"},
        generate=True,
        analysis={**task, "series": note["series"]},
    )
    if not _current(store, pin):
        return 409, {}
    return 200, {**task, "batch": pin, "input_id": ref, "ai": state}


def briefing(store, ai, headers, report, *, generate):
    if ai is None:
        return 200, report
    if not report.get("available"):
        return (409 if generate else 200), report
    audit = json.loads(report["evidence"])
    if not generate:
        return 200, {**report, "ai": ai.status(audit)}
    pin = report["batch"]
    if headers["X-MacroPulse-Report"] != audit["report_id"] or not _current(store, pin):
        return 409, {}
    state = ai.status(audit, generate=True)
    if not _current(store, pin):
        return 409, {}
    return 200, {
        "country": report["country"],
        "batch": pin,
        "report_id": audit["report_id"],
        "ai": state,
    }
