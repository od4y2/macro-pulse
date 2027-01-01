"""LLM prose source for the briefing layer (the S16 extension point).

docs/AIBriefing.md: an LLM plugs in as *another prose source* - whatever
it produces must survive the same claim adjudication and banned-phrase
check, and its identifier replaces ``deterministic-template`` in
``briefing_runs.model``. This module implements the caller side of that
contract:

- Configuration is read from the environment **at call time**
  (``LLMSettings.from_env``), never at import: the FastAPI app object is
  created at module import, and the cloud runtime bridges secrets into
  ``os.environ`` before boot - call-time reads work with both.
- Wire format: OpenAI-compatible ``POST {LLM_BASE_URL}/chat/completions``
  over raw httpx (the house HTTP style - no SDK dependency).
  ``LLM_PROVIDER`` accepts ``openai-compatible`` (the default); anything
  else is a typed configuration error, never a silent guess.
- Provider interop: the optional ``LLM_EXTRA_BODY`` environment variable
  carries a JSON object merged UNDER the fixed request keys (model,
  messages, temperature always win) - e.g. ``{"enable_thinking": false}``
  for reasoning models whose thinking pass over a panel-scale prompt
  exceeds the timeout budget. Unset, the body is exactly the
  OpenAI-compatible minimum.
- The prompt is built ONLY from validated claim texts and partition
  counts (``build_prompt``) - the LLM never sees raw database rows, and
  its output is gated downstream by ``check_prose`` and
  ``check_numeric_fidelity`` before it may render.
- Timeout: the read timeout defaults to ``LLM_TIMEOUT_SECONDS`` and is
  overridable per deployment via the ``LLM_TIMEOUT_SECONDS`` environment
  variable (read at call time, validated against ``LLM_TIMEOUT_MIN`` /
  ``LLM_TIMEOUT_MAX``). It is nested inside the dashboard client's
  ``BRIEFING_TIMEOUT`` so the deterministic fallback renders in-request.
- Secret hygiene: only fixed local diagnostics and HTTP status codes
  are safe for display. Response bodies and request URLs stay private.
"""

from __future__ import annotations

import json
import os
from typing import Any, Protocol, Self
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, Field, SecretStr

from macropulse.briefing.claims import Claim, statement_ref
from macropulse.briefing.facts import BriefingFacts

# Nested timeout budget (see plan D11): the LLM call must fail before the
# dashboard-side client timeout (views/client.py BRIEFING_TIMEOUT, 660 s)
# so the deterministic fallback still renders inside the API request.
# Default sized against the real cross-border cloud path: 45 s and 90 s
# both timed out from the US-hosted cloud runtime to the project's
# Beijing endpoint (fallback runs observed live 2026-10-29), and the
# llm-v2 prompt trim cuts the prefill ~90% but cannot bound a slow
# network's decode. 240 s leaves headroom under the 600 s override cap.
# Per-deployment override: the LLM_TIMEOUT_SECONDS environment variable,
# read at call time like every other LLM_* key.
LLM_TIMEOUT_SECONDS = 240.0

# Sanity bounds for the environment override, in seconds.
LLM_TIMEOUT_MIN = 1.0
LLM_TIMEOUT_MAX = 600.0

# Recorded in briefing_runs.prompt_version (String(32)). v2: the prompt
# carries statement claims verbatim and compresses the per-observation
# availability claims to a per-indicator summary (see build_prompt).
# v3 (2026-10-29 readability redesign): the draft must open with a
# short "## Overview" section followed by "## Statements" - the machine
# frame (Headlines, Key figures, Availability, Limitations) is composed
# around it, and the draft is forbidden from emitting frame headings.
# v4 accepts only references to adjudicated statements.
LLM_PROMPT_VERSION = "llm-v4"

# Closed vocabulary of supported wire formats.
SUPPORTED_PROVIDERS = ("openai-compatible",)

# Same rationale as views/client.py: loopback destinations must bypass
# OS-level proxies (the macOS system proxy answers loopback with 502);
# non-loopback URLs keep environment-driven proxy behavior.
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def _is_loopback(url: str) -> bool:
    return (urlparse(url).hostname or "") in _LOOPBACK_HOSTS


class LLMError(RuntimeError):
    """Base class for LLM prose-source failures (always fallback-safe)."""

    public_detail: str | None = None

    @classmethod
    def for_display(cls, message: str) -> Self:
        """Opt in only for locally authored messages without provider text."""
        error = cls(message)
        error.public_detail = message
        return error


class LLMConfigError(LLMError):
    """LLM_* environment configuration is missing or unsupported."""


class LLMTransportError(LLMError):
    """The LLM endpoint could not be reached."""


class LLMResponseError(LLMError):
    """The LLM endpoint answered, but not with usable prose."""


class LLMSettings(BaseModel):
    """Resolved LLM configuration. ``api_key`` never appears in reprs."""

    provider: str = "openai-compatible"
    base_url: str
    model: str
    api_key: SecretStr
    # Provider-interop knobs merged UNDER the fixed request keys (the
    # client never lets this override model/messages/temperature).
    extra_body: dict[str, Any] = Field(default_factory=dict)
    # Read timeout for the /chat/completions call; env-overridable
    # (LLM_TIMEOUT_SECONDS), validated at parse time.
    timeout_seconds: float = LLM_TIMEOUT_SECONDS

    @classmethod
    def from_env(cls) -> LLMSettings:
        """Read ``LLM_*`` from the environment at call time.

        Raises ``LLMConfigError`` naming the missing VARIABLES (names
        only, never values), an unsupported provider, an over-long
        model identifier (``briefing_runs.model`` is String(128)), or a
        malformed ``LLM_EXTRA_BODY``.
        """
        provider = os.environ.get("LLM_PROVIDER", "openai-compatible").strip()
        base_url = os.environ.get("LLM_BASE_URL", "").strip()
        model = os.environ.get("LLM_MODEL", "").strip()
        api_key = os.environ.get("LLM_API_KEY", "").strip()

        missing = [
            name
            for name, value in (
                ("LLM_BASE_URL", base_url),
                ("LLM_MODEL", model),
                ("LLM_API_KEY", api_key),
            )
            if not value
        ]
        if missing:
            raise LLMConfigError.for_display(
                f"LLM configuration incomplete: missing {', '.join(missing)}"
            )
        if provider not in SUPPORTED_PROVIDERS:
            raise LLMConfigError.for_display(
                f"unsupported LLM_PROVIDER. Expected one of {', '.join(SUPPORTED_PROVIDERS)}"
            )
        if len(model) > 128:
            raise LLMConfigError.for_display(
                "LLM_MODEL exceeds the 128-char briefing_runs.model column"
            )
        extra_body = _parse_extra_body(os.environ.get("LLM_EXTRA_BODY", ""))
        timeout_seconds = _parse_timeout(
            os.environ.get("LLM_TIMEOUT_SECONDS", "")
        )
        return cls(
            provider=provider,
            base_url=base_url.rstrip("/"),
            model=model,
            api_key=SecretStr(api_key),
            extra_body=extra_body,
            timeout_seconds=timeout_seconds,
        )


def _parse_extra_body(raw: str) -> dict[str, Any]:
    """Parse ``LLM_EXTRA_BODY`` (a JSON object) for provider interop.

    Empty means no extra keys - the request body stays the
    OpenAI-compatible minimum. Anything malformed is a typed
    configuration error naming the variable (never its value), so the
    fallback path reports it honestly.
    """
    raw = raw.strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except ValueError:
        raise LLMConfigError.for_display("LLM_EXTRA_BODY is not valid JSON") from None
    if not isinstance(parsed, dict):
        raise LLMConfigError.for_display("LLM_EXTRA_BODY must be a JSON object")
    return parsed


def _parse_timeout(raw: str) -> float:
    """Parse the ``LLM_TIMEOUT_SECONDS`` read-timeout override.

    Empty means the default (``LLM_TIMEOUT_SECONDS``). A non-numeric or
    out-of-bounds value is a typed configuration error naming the
    variable (never its value), so the fallback path reports it honestly
    rather than silently clamping.
    """
    raw = raw.strip()
    if not raw:
        return LLM_TIMEOUT_SECONDS
    try:
        value = float(raw)
    except ValueError:
        raise LLMConfigError.for_display("LLM_TIMEOUT_SECONDS is not a number") from None
    if not LLM_TIMEOUT_MIN <= value <= LLM_TIMEOUT_MAX:
        raise LLMConfigError.for_display(
            f"LLM_TIMEOUT_SECONDS out of range "
            f"[{LLM_TIMEOUT_MIN:g}, {LLM_TIMEOUT_MAX:g}]"
        )
    return value


def build_system_prompt() -> str:
    """Choose the order of cited statements. Only the renderer writes values."""
    return (
        "Use exactly two headings in order, '## Overview' then '## Statements'. "
        "Under each heading copy one or more distinct bracketed statement IDs, "
        "one per line, such as [level:example]. Choose key items for the overview. "
        "Use only IDs from this request. Write no other text, numbers or bullets. "
        "The renderer supplies Headlines, Key figures, Availability, Limitations and Scope. "
        "No causal claims, advice, forecasts or rankings."
    )


def build_prompt(facts: BriefingFacts, validated_claims: list[Claim]) -> str:
    """The user message: statement claims verbatim, missingness compressed
    to a per-indicator summary (the llm-v2 trim; v3 changes only the
    system prompt's draft structure).

    The LLM sees only what a statement may be derived from. At panel
    scale the measured split (2026-10-29) is 91-93% availability claims -
    one ~180-char line per recorded missing observation, ~16 K prompt
    tokens per country - none of it statement material, since the LLM
    may never state a missing value anyway. v2 therefore keeps the
    level/change claims verbatim (the only statement sources, cited
    exactly) and compresses the availability claims to the distinct
    indicators they cover, with the missingness rules inline. The
    numeric-fidelity gate is unaffected: it checks the prose against ALL
    validated claims, not against the prompt. Raw rows, excluded
    observations' values, and anything unvalidated never appear.
    """
    statements = [
        c for c in validated_claims if c.kind in ("level", "change")
    ]
    availability = [c for c in validated_claims if c.kind == "availability"]

    lines: list[str] = []
    lines.append(
        "Draft the '## Overview' and '## Statements' sections for a "
        "single-country briefing from these validated claims only:"
    )
    lines.append("")
    for claim in statements:
        lines.append(f"{statement_ref(claim)} {claim.text}")
    lines.append("")
    if availability:
        missing_ids = sorted({c.indicator_id for c in availability})
        summary = "; ".join(
            f"{facts.indicator_label(i)} [{i}]" for i in missing_ids
        )
        lines.append(
            "Recorded missing - the renderer will state missingness in general terms "
            "only, never a value, never an enumeration of periods or "
            f"counts: {summary}."
        )
        lines.append("")
    lines.append(
        f"Partition context (do not restate as counts): "
        f"{len(facts.facts)} validated observation(s), "
        f"{len(facts.missing)} recorded missing, "
        f"{len(facts.excluded)} excluded (not real evidence - never state "
        "them as observed)."
    )
    return "\n".join(lines)


class LlmSource(Protocol):
    """A prose source with its recorded identity (D5).

    ``record_briefing_run`` persists the generator identity beside the
    claims, so identity and caller travel together.
    """

    @property
    def model(self) -> str: ...

    @property
    def prompt_version(self) -> str: ...

    def generate(self, prompt: str) -> str:
        """Return prose for ``prompt``; raise an ``LLMError`` subclass."""
        ...


class HttpLlmSource:
    """OpenAI-compatible ``/chat/completions`` source over raw httpx."""

    def __init__(
        self,
        settings: LLMSettings,
        *,
        transport: httpx.BaseTransport | None = None,
        timeout: float | None = None,
    ) -> None:
        self._settings = settings
        self._transport = transport
        # An explicit timeout wins (tests); otherwise the configured
        # per-deployment value from settings, which from_env resolves
        # from LLM_TIMEOUT_SECONDS with the module default behind it.
        self._timeout = (
            timeout if timeout is not None else settings.timeout_seconds
        )

    @classmethod
    def from_env(cls) -> HttpLlmSource:
        return cls(LLMSettings.from_env())

    @property
    def model(self) -> str:
        return self._settings.model

    @property
    def prompt_version(self) -> str:
        return LLM_PROMPT_VERSION

    def generate(self, prompt: str) -> str:
        return self.interpret(prompt, system=build_system_prompt())

    def interpret(self, prompt: str, *, system: str) -> str:
        """Use the same bounded transport with a separate server-owned contract."""
        url = f"{self._settings.base_url}/chat/completions"
        # extra_body merged UNDER the fixed keys: provider knobs (e.g.
        # enable_thinking) travel along, but model/messages/temperature
        # are never overridden by configuration.
        payload = {
            **self._settings.extra_body,
            "model": self._settings.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
        }
        headers = {
            "Authorization": f"Bearer {self._settings.api_key.get_secret_value()}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(
                transport=self._transport,
                timeout=self._timeout,
                trust_env=not _is_loopback(url),
            ) as client:
                response = client.post(url, json=payload, headers=headers)
        except (httpx.InvalidURL, ValueError):
            raise LLMConfigError.for_display(
                "Invalid LLM request configuration"
            ) from None
        except httpx.TimeoutException:
            raise LLMTransportError.for_display("LLM endpoint timed out") from None
        except httpx.HTTPError:
            raise LLMTransportError.for_display("LLM endpoint unreachable") from None
        if response.status_code != 200:
            raise LLMResponseError.for_display(
                f"LLM endpoint returned HTTP {response.status_code}"
            )
        try:
            body = response.json()
        except ValueError:
            raise LLMResponseError.for_display(
                "LLM endpoint returned malformed JSON"
            ) from None
        content = _extract_content(body)
        if not content:
            raise LLMResponseError.for_display("LLM endpoint returned empty prose")
        return content


def _extract_content(body: object) -> str | None:
    """``choices[0].message.content`` from an OpenAI-compatible body.

    Returns None for any shape deviation - a malformed answer is a
    response error, never a guess at where prose might hide.
    """
    if not isinstance(body, dict):
        return None
    choices = body.get("choices")
    if not isinstance(choices, list) or not choices:
        return None
    message = choices[0].get("message") if isinstance(choices[0], dict) else None
    if not isinstance(message, dict):
        return None
    content = message.get("content")
    if not isinstance(content, str):
        return None
    return content.strip() or None
