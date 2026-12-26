"""Explicit desktop requests for brief highlights or a separate topic interpretation."""

import threading
from pathlib import Path

from macropulse.briefing.llm import (
    HttpLlmSource,
    LLMError,
    LLMSettings,
    LLMTransportError,
)
from macropulse.briefing.prose import selection_refs
from web.brief_analysis import interpret
from web.briefing_key import KEY_FILE, load_key


def _select(audit: dict, source: HttpLlmSource) -> dict:
    # Prefer a consecutive change when available. Its citation includes both values.
    # Only the server's checked claims are eligible, never browser text or full rows.
    choices = {}
    for claim in audit["claims"]:
        if "difference" in claim or claim["indicator"] not in choices:
            choices[claim["indicator"]] = claim
    refs = {}
    for metric, claim in choices.items():
        kind = "change" if "difference" in claim else "level"
        refs[f"[{kind}:{metric}]"] = claim
    prompt = (
        f"Select the highlights of this {audit['country']} macro briefing. "
        "Choose up to three distinct indicators covering different themes. "
        "Prefer timely changes. Put their IDs in ## Overview and repeat the "
        "same IDs in ## Statements, one ID per line, no other text.\n\n"
    ) + "\n".join(f"{ref} {claim['claim']}" for ref, claim in refs.items())
    if not refs or len(prompt.encode()) > 16_384:
        return {"state": "failed", "reason": "validation"}
    try:
        draft = source.generate(prompt)
    except LLMError as error:
        reason = "provider"
        if error.public_detail in (
            "LLM endpoint returned HTTP 401",
            "LLM endpoint returned HTTP 403",
        ):
            reason = "auth"
        elif (
            isinstance(error, LLMTransportError)
            and error.public_detail == "LLM endpoint timed out"
        ):
            reason = "timeout"
        return {"state": "failed", "reason": reason}
    selected = selection_refs(draft, set(refs))
    if not selected or len(selected[0]) > 3 or selected[0] != selected[1]:
        return {"state": "failed", "reason": "validation"}
    return {"state": "completed", "focus": [refs[k]["claim_id"] for k in selected[0]]}


class BriefingAI:
    """Local process only. No implicit retries, even after an uncertain outcome."""

    def __init__(self, key_file: Path = KEY_FILE):
        self.key_file = key_file
        self._lock = threading.Lock()
        self._results: dict[str, dict] = {}

    def status(
        self, audit: dict, *, generate: bool = False, analysis: dict | None = None
    ) -> dict:
        if not self._lock.acquire(blocking=False):
            return {"state": "busy"}
        try:
            report = audit["report_id"]
            if report in self._results:
                return self._results[report]
            try:
                key = load_key(self.key_file)
            except FileNotFoundError:
                return {"state": "unconfigured"}
            except (ValueError, OSError):
                return {"state": "invalid"}
            if not generate:
                return {"state": "ready"}

            # Reserve before dispatch. Keep the reservation if the outcome is unknown.
            self._results[report] = {"state": "failed", "reason": "provider"}
            source = HttpLlmSource(
                LLMSettings(
                    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
                    model="qwen4-max",
                    api_key=key,
                    extra_body={
                        "enable_thinking": False,
                        "max_completion_tokens": 768 if analysis else 256,
                    },
                    timeout_seconds=30,
                )
            )
            self._results[report] = (
                interpret(analysis, source) if analysis else _select(audit, source)
            )
            return self._results[report]
        finally:
            self._lock.release()
