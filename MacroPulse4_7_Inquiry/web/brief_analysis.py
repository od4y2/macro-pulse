"""Opt-in interpretation for the local desktop. No client prompts or audit mutations."""

import json
import re
import unicodedata
from datetime import UTC, datetime, timedelta

from macropulse.briefing.llm import LLMError
from web.dataset import TTL

FIELDS = ("title", "finding", "limit", "watch")
SYSTEM = """You write a short, evidence-based macroeconomic interpretation for a general
reader. Write in the requested language. Take a position on what matters and for whom.
Use the supplied public series only. Compare periods fairly. Distinguish description
from inference, test the most plausible rival explanation and say what observation
would reverse your view and why. Do not recite values or merely describe direction.
Do not invent events, explain causation, forecast, or give advice. No figures, dates,
numeric characters, URLs or markup in the prose. Each field must add new information.
Return just one JSON object. Keys: title (short conclusion), finding (interpretation
based on the main series), limit (specific rival or counterexample), watch (conditional
test), refs (unique series IDs used, main first, at most five). All fields except refs
must be plain text. Distinguish the latest year from current conditions and do not
treat unmatched years, survey waves or fiscal years as contemporaneous."""
UNSAFE = re.compile(
    r"[\d<>#@\[\]{}%$￥]|://|www\.|投资建议|买入|卖出|必然|必将|一定会|导致|预测|"
    r"\b(buy|sell|guaranteed|will|forecast|caused|causes|due to)\b",
    re.IGNORECASE,
)


def current(batch):
    """Match the preview freshness window. Never dispatch an immutable batch."""
    if getattr(batch, "frozen", False):
        return False
    stamp = datetime.fromisoformat(batch.retrieved)
    return stamp.tzinfo is not None and stamp <= datetime.now(UTC) < stamp + timedelta(
        seconds=TTL
    )


def _unique(pairs):
    if len(pairs) != len(dict(pairs)):
        raise ValueError("Repeated field")
    return dict(pairs)


def verify(raw, ids, lang):
    if not isinstance(raw, str) or len(raw) > 2500 or not ids:
        return None
    try:
        obj = json.loads(raw, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        return None
    if not isinstance(obj, dict) or set(obj) != {*FIELDS, "refs"}:
        return None
    refs = obj.pop("refs")
    if (
        not isinstance(refs, list)
        or not 1 <= len(refs) <= 5
        or refs[0] != ids[0]
        or any(not isinstance(k, str) or k not in ids for k in refs)
        or len(set(refs)) != len(refs)
    ):
        return None
    for key, text in obj.items():
        if (
            not isinstance(text, str)
            or not 5 <= len(text.strip()) <= (100 if key == "title" else 480)
            or any(unicodedata.category(c).startswith("C") for c in text)
            or UNSAFE.search(unicodedata.normalize("NFKC", text))
            or bool(re.search("[一-鿿]", text)) != (lang == "zh")
        ):
            return None
    if len({v.strip() for v in obj.values()}) != len(FIELDS):
        return None
    return {"state": "completed", "reading": obj, "refs": [ids.index(k) for k in refs]}


def interpret(task, source):
    failed = {"state": "failed", "reason": "validation"}
    series = task["series"]
    ids = [f"S{i}" for i in range(len(series))]
    if not 1 <= len(ids) <= 5:
        return failed
    payload = {
        "language": task["lang"],
        "country": task["country"],
        "topic": task["topic"],
        "series": [
            {
                "id": ref,
                "name": s["label"],
                "unit": s["unit"],
                "calendar": "fiscal" if s["source"] == "MOF" else "calendar",
                "values": s["points"],
            }
            for ref, s in zip(ids, series, strict=True)
        ],
    }
    prompt = json.dumps(payload, ensure_ascii=False, allow_nan=False)
    if len(prompt.encode()) > 8192:
        return failed
    try:
        raw = source.interpret(prompt, system=SYSTEM)
    except LLMError as e:
        return {
            "state": "failed",
            "reason": "timeout" if "timed out" in e.public_detail else "provider",
        }
    return verify(raw, ids, task["lang"]) or failed
