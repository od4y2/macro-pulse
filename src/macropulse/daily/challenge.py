"""Verify an offline mock challenge against a caller-supplied public evidence set."""

import re
from datetime import datetime
from math import isfinite
from time import perf_counter

_FIELDS = {
    "id",
    "version",
    "published",
    "first_seen",
    "quote",
    "value",
    "unit",
    "period",
}
_TOKEN = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.:/-]{0,119}")
_PERIOD = re.compile(r"\d{4}(?:-Q[1-4]|-\d{2}(?:-\d{2})?)?")
_UNIT = re.compile(r"[a-zA-Z0-9%/ .·_-]{0,24}|[\u4e00-\u9fff]{1,12}")
_POLICY = {
    "scope": (r"适用|范围|appl(?:ies|icable) to|coverage|scope", "适用范围"),
    "threshold": (r"门槛|阈值|最低|最高|threshold|minimum|maximum", "门槛"),
    "deadline": (r"期限|截至|生效|deadline|effective|due date", "生效或截止时间"),
    "exception": (r"除外|例外|豁免|exception|exempt", "例外"),
}
_DOMAINS = {
    "policy": r"政策|监管|适用|tax|regulat|policy|applies to",
    "markets": r"利率|利差|收益率|信贷|rate|yield|spread|credit",
    "activity": r"就业|产出|价格|支出|employment|output|price|spending",
}
_TEMPLATES = {
    (
        "mechanism",
        "transmission",
    ): "猜想：政策或金融条件可能通过融资成本影响经济活动。需要对照时序和未受影响的组。",
    (
        "alternative",
        "common_driver",
    ): "竞争解释（猜想）：共同冲击也可能推动两组变化。先对照同期事件和未受该冲击的组。",
    (
        "counterexample",
        "no_response",
    ): "待查反例：如果对照期内前项变化而后项未响应，或变化顺序相反，传导猜想应削弱。",
    (
        "followup",
        "original_release",
    ): "补资料：查找官方原始发布、发布日期与修订记录，并确认单位和观测期。",
    (
        "followup",
        "comparison_series",
    ): "补资料：找同口径、同频率的对照序列，补足时间窗并核对缺失观测。",
}


def _instant(value):
    if not isinstance(value, str) or len(value) > 40 or "T" not in value:
        return None
    try:
        when = datetime.fromisoformat(value)
    except ValueError:
        return None
    return when if when.utcoffset() is not None else None


def _period(value):
    if not isinstance(value, str) or not _PERIOD.fullmatch(value):
        return False
    if "-Q" in value:
        return int(value[:4]) > 0
    try:
        datetime.fromisoformat(value + {4: "-01-01", 7: "-01", 10: ""}[len(value)])
    except ValueError:
        return False
    return True


def _shape(row):
    if not isinstance(row, dict) or row.keys() != _FIELDS:
        return False
    if not all(
        isinstance(row[key], str) and _TOKEN.fullmatch(row[key])
        for key in ("id", "version")
    ):
        return False
    if not isinstance(row["quote"], str) or not 0 < len(row["quote"].strip()) <= 3000:
        return False
    value, unit = row["value"], row["unit"]
    numeric = (
        type(value) is int
        and abs(value) <= 10**100
        or type(value) is float
        and isfinite(value)
    )
    return (
        (numeric or value is None)
        and isinstance(unit, str)
        and bool(_UNIT.fullmatch(unit))
        and (bool(unit.strip()) or value is None)
        and _period(row["period"])
    )


def _visible(evidence, cutoff):
    records, seen, ambiguous = {}, set(), set()
    for row in evidence:
        if not _shape(row):
            continue
        id_ = row["id"]
        if id_ in seen:
            ambiguous.add(id_)
        seen.add(id_)
        published = _instant(row["published"])
        first_seen = _instant(row["first_seen"])
        if (
            published is not None
            and first_seen is not None
            and published <= first_seen <= cutoff
        ):
            records[id_] = row
    return {id_: row for id_, row in records.items() if id_ not in ambiguous}


def _citation(cited, records):
    if not _shape(cited):
        return None
    public = records.get(cited["id"])
    if public is None or any(cited[key] != public[key] for key in _FIELDS - {"quote"}):
        return None
    # Match a literal excerpt. The excerpt is data and never drives instructions.
    if len(cited["quote"].strip()) < 4 or cited["quote"] not in public["quote"]:
        return None
    return public


def _finding(finding, records):
    if not isinstance(finding, dict) or finding.keys() != {"kind", "code", "citations"}:
        return None
    kind, code, citations = (finding[key] for key in ("kind", "code", "citations"))
    if (
        not isinstance(kind, str)
        or not isinstance(code, str)
        or not isinstance(citations, list)
    ):
        return None
    if not 1 <= len(citations) <= 4:
        return None
    sources = [_citation(cited, records) for cited in citations]
    if any(row is None for row in sources) or len(
        {row["id"] for row in sources}
    ) != len(sources):
        return None
    if kind == "policy":
        policy = _POLICY.get(code)
        if (
            policy is None
            or len(sources) != 1
            or not re.search(policy[0], citations[0]["quote"], re.IGNORECASE)
        ):
            return None
        return f"政策条款：公开原文包含{policy[1]}表述。", sources
    text = _TEMPLATES.get((kind, code))
    if text is None:
        return None
    if kind in {"mechanism", "alternative", "counterexample"}:
        domains = [
            {
                domain
                for domain, pattern in _DOMAINS.items()
                if re.search(pattern, cited["quote"], re.IGNORECASE)
            }
            for cited in citations
        ]
        if not any(
            group and other and len(group | other) > 1
            for i, group in enumerate(domains)
            for other in domains[i + 1 :]
        ):
            return None
    return text, sources


def examine(
    evidence: list[dict], cutoff: str, reply: dict | None = None, **kwargs
) -> dict:
    """Return a local challenge from mock findings. Never send requests or store personal data."""
    started = perf_counter()

    def result(lines, references, fallback=None):
        body = "\n".join(lines)
        return {
            "body": body,
            "verified": fallback is None,
            "fallback": fallback,
            "log": {
                "model_version": "offline-mock-v1",
                "prompt_version": "challenge-v1",
                "references": references,
                "output": body,
                "verified": fallback is None,
                "elapsed_ms": round((perf_counter() - started) * 1000, 2),
                "cost": 0,
                "simulated": True,
                "fallback": fallback,
            },
        }

    def fail(reason):
        return result(
            ["待查：请核对截至时间可见的官方原文、版本、单位和观测期。"], [], reason
        )

    if set(kwargs) - {"configured", "timed_out"} or any(
        type(value) is not bool for value in kwargs.values()
    ):
        return fail("out_of_scope")
    if kwargs.get("timed_out"):
        return fail("timeout")
    if reply is None or not kwargs.get("configured", True):
        return fail("not_configured")
    when = _instant(cutoff)
    if (
        when is None
        or not isinstance(evidence, list)
        or len(evidence) > 500
        or any(not isinstance(row, dict) or row.keys() != _FIELDS for row in evidence)
    ):
        return fail("out_of_scope")
    if not isinstance(reply, dict) or reply.keys() != {"findings"}:
        return fail("out_of_scope")
    findings = reply["findings"]
    if not isinstance(findings, list) or not 1 <= len(findings) <= 12:
        return fail("out_of_scope")
    records = _visible(evidence, when)
    if not records:
        return fail("no_public_evidence")
    lines, references = [], {}
    for proposed in findings:
        finding = _finding(proposed, records)
        if finding is None:
            return fail("unverified")
        text, sources = finding
        cited = []
        for row in sources:
            references[row["id"]] = {"id": row["id"], "version": row["version"]}
            cited.append(f"{row['id']} · {row['version']}")
        lines.append(f"{text}〔{'、'.join(cited)}〕")
    return result(lines, list(references.values()))
