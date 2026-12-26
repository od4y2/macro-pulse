"""Structured JSONL logging for the refresh layer (unit S17).

Operational logs are records, not analysis artifacts: each line is one
JSON object with ``ts`` (UTC ISO-8601), ``level``, ``event``, and the
event's fields. The same events that reach the log stream also drive the
durable ``refresh_runs`` row - the log answers "what happened in this
run, in order", the run row answers "what is the final state".

The only clock read in the ops layer lives here (and in the run-row
timestamps); analysis code stays clock-free.

Event vocabulary (see docs/OpsRunbook.md):
``run_started``, ``run_interrupted_marked``, ``run_finished``,
``series_started``, ``series_finished``, ``series_retry``,
``daemon_started``, ``daemon_sleep``, ``dry_run_plan``.

R03 (S2) value sanitization: before serialization every field value
passes a value-based gate applying the same policy as the briefing
path - secret-looking strings (Bearer tokens, ``sk-``-style keys,
``password=``/``secret=``/``token=``/``api_key=``/``apikey=``
assignments, URLs carrying userinfo credentials, or any value containing
a call-time-read ``LLM_API_KEY`` / ``FRED_API_KEY`` / secret-named
``MACROPULSE_PAID_*`` value) become ``"[REDACTED]"``, and
strings over 2000 chars are truncated with a ``"..."`` suffix. Benign
values (``"boom"``, ``run_id``, ``trigger``), the ``ts``/``level``/
``event`` keys, and the JSONL format are unchanged; redaction is
additive defense-in-depth. Sensitive field names mask their payloads;
keys containing credentials are replaced with distinct safe labels.
"""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import UTC, datetime
from pathlib import Path

LOGGER_NAME = "macropulse.ops"

# R03 (S2): closed pattern set for secret-looking VALUES. Benign short
# strings ("boom", "manual"), numbers, and the ts/level/event keys never
# match; redaction replaces the value, it never removes the field.
_MAX_VALUE_CHARS = 2000
_REDACTED = "[REDACTED]"
_SECRET_PATTERNS = (
    re.compile(r"\bbearer\s+\S", re.IGNORECASE),
    re.compile(r"\bsk-\S"),
    # Assignments (case-insensitive); no leading \b so prefixed forms
    # like FRED_API_KEY= / my_password= are caught too.
    re.compile(r"(?:password|secret|token|api_key|apikey)\s*=", re.IGNORECASE),
    re.compile(r"://[^/\s:@]+:[^/\s@]+@"),
)
_PAID_SECRET_MARKERS = ("KEY", "SECRET", "TOKEN", "PASSWORD")


def _configured_secrets() -> tuple[str, ...]:
    """Secret values read from the environment AT CALL TIME (never at
    import): ``LLM_API_KEY``, ``FRED_API_KEY``, plus any secret-named
    ``MACROPULSE_PAID_*`` variable. A logged value containing one of these
    is redacted even when it matches no pattern."""
    secrets = []
    for name in ("LLM_API_KEY", "FRED_API_KEY"):
        value = os.environ.get(name, "").strip()
        if value:
            secrets.append(value)
    for name, raw in os.environ.items():
        if name.startswith("MACROPULSE_PAID_") and any(
            marker in name for marker in _PAID_SECRET_MARKERS
        ):
            value = raw.strip()
            if value:
                secrets.append(value)
    return tuple(secrets)


_SENSITIVE_FIELD = re.compile(
    r"(?:^|[_-])(?:pass(?:word|wd)|pwd|secret|token|api[_-]?key|authorization|"
    r"cookie|private[_-]?key|access[_-]?key)$",
    re.IGNORECASE,
)


def _sensitive_text(text: str, secrets: tuple[str, ...]) -> bool:
    return any(secret in text for secret in secrets) or any(
        pattern.search(text) for pattern in _SECRET_PATTERNS
    )


def _sanitize_fields(fields: dict, secrets: tuple[str, ...]) -> dict:
    result = {}
    suffix = 0
    for key, item in fields.items():
        if isinstance(key, str) and _sensitive_text(key, secrets):
            # Avoid overwriting a benign field or disclosing a value under a lost key.
            while True:
                suffix += 1
                label = f"{_REDACTED}_{suffix}"
                if label not in fields:
                    break
            result[label] = _REDACTED
        elif isinstance(key, str) and _SENSITIVE_FIELD.search(key.strip()):
            result[key] = _REDACTED
        else:
            result[key] = _sanitize_value(item, secrets)
    return result


def _sanitize_value(value: object, secrets: tuple[str, ...]) -> object:
    """Redact secret-looking strings and cap over-long ones; recurse
    through dicts/lists/tuples. Non-string scalars pass through
    untouched, so benign numbers and short strings survive verbatim."""
    if isinstance(value, str):
        if _sensitive_text(value, secrets):
            return _REDACTED
        if len(value) > _MAX_VALUE_CHARS:
            return value[:_MAX_VALUE_CHARS] + "..."
        return value
    if isinstance(value, dict):
        return _sanitize_fields(value, secrets)
    if isinstance(value, (list, tuple)):
        return [_sanitize_value(v, secrets) for v in value]
    return value


def _json_record(level: str, event: str, fields: dict) -> str:
    record = {"ts": datetime.now(UTC).isoformat(), "level": level, "event": event}
    record.update(fields)
    secrets = _configured_secrets()
    record = _sanitize_value(record, secrets)
    # default=str keeps non-JSON fields honest rather than crashing the
    # run mid-log; their string form passes the same value gate, so a
    # secret echoed by an exception is redacted too.
    return json.dumps(record, default=lambda obj: _sanitize_value(str(obj), secrets))


def log_event(logger: logging.Logger, level: str, event: str, **fields) -> None:
    """Emit one structured event. Fields must be JSON-serializable
    (``default=str`` keeps errors/exceptions honest rather than crashing
    the run mid-log)."""
    getattr(logger, level)(_json_record(level, event, fields))


def setup_logging(log_file: Path | str | None = None) -> logging.Logger:
    """Configure the ops logger: JSONL lines appended to ``log_file``
    plus a human-readable stream on stderr.

    ``log_file=None`` means stderr only (useful for cron capture).
    """
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    # Re-configure cleanly if called twice (tests, daemon restarts).
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(message)s", style="%")
    )
    logger.addHandler(stream_handler)

    if log_file is not None:
        path = Path(log_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(path, mode="a", encoding="utf-8")
        file_handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(file_handler)

    return logger


__all__ = ["LOGGER_NAME", "log_event", "setup_logging"]
