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
- Timeout: the read timeout defaults to ``LLM_TIMEOUT_SECONDS`` (240 s)
  and is overridable per deployment via the ``LLM_TIMEOUT_SECONDS``
  environment variable (read at call time, validated against
  ``LLM_TIMEOUT_MIN`` / ``LLM_TIMEOUT_MAX``). R03 (S1) lowered the cap
  to 250 s and bounded the connect/write/pool waits (10/10/5 s), so the
  nominal worst-case budget (250 + 10 + 10 + 5 = 275 s) stays nested
  inside the dashboard client's ``BRIEFING_TIMEOUT`` (300 s) with a
  25 s margin for persistence and the deterministic fallback to render
  in-request.
- Secret hygiene (R03/S2): the API key lives in a ``SecretStr``; every
  transport/response error message carries ONLY a stable closed phrase
  (``HTTP {status}``, ``malformed JSON``, ``empty prose``,
  ``unreachable``) plus a per-failure correlation ID token
  ``corr=<uuid4().hex>`` - never the endpoint URL, never the response
  body, never the raw upstream exception text, never the key.
"""

from __future__ import annotations

import json
import os
from typing import Any, Protocol
from urllib.parse import urlparse
from uuid import uuid4

import httpx
from pydantic import BaseModel, Field, SecretStr

from macropulse.briefing.claims import Claim
from macropulse.briefing.facts import BriefingFacts
from macropulse.briefing.guard import PaidPolicy

# Nested timeout budget (see plan D11): the LLM call must fail before the
# dashboard-side client timeout (views/client.py BRIEFING_TIMEOUT, 300 s)
# so the deterministic fallback still renders inside the API request.
# Default sized against the real cross-border cloud path: 45 s and 90 s
# both timed out from the US-hosted cloud runtime to the project's
# Beijing endpoint (fallback runs observed live 2026-10-29), and the
# llm-v2 prompt trim cuts the prefill ~90% but cannot bound a slow
# network's decode. 240 s leaves headroom under the R03 override cap of
# 250 s: the nominal worst case (read 250 + connect 10 + write 10 +
# pool 5 = 275 s) stays 25 s below the client's 300 s so persistence
# and the fallback still fit inside the request.
# Per-deployment override: the LLM_TIMEOUT_SECONDS environment variable,
# read at call time like every other LLM_* key.
LLM_TIMEOUT_SECONDS = 240.0

# Sanity bounds for the environment override, in seconds. R03 (S1): the
# cap dropped from 600 to 250 so the server's nominal worst-case budget
# (275 s with the bounded connect/write/pool waits) can never outlive
# the dashboard client's fixed 300 s BRIEFING_TIMEOUT (the old 600 s
# path let the client time out while the server kept completing - and
# billing). 600/601/270, and anything above 250, are now out of range.
LLM_TIMEOUT_MIN = 1.0
LLM_TIMEOUT_MAX = 250.0

# Recorded in briefing_runs.prompt_version (String(32)). v2: the prompt
# carries statement claims verbatim and compresses the per-observation
# availability claims to a per-indicator summary (see build_prompt).
# v3 (2026-10-29 readability redesign): the draft must open with a
# short "## Overview" section followed by "## Statements" - the machine
# frame (Headlines, Key figures, Availability, Limitations) is composed
# around it, and the draft is forbidden from emitting frame headings.
LLM_PROMPT_VERSION = "llm-v3"

# Closed vocabulary of supported wire formats.
SUPPORTED_PROVIDERS = ("openai-compatible",)

# Same rationale as views/client.py: loopback destinations must bypass
# OS-level proxies (the macOS system proxy answers loopback with 502);
# non-loopback URLs keep environment-driven proxy behavior.
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def _is_loopback(url: str) -> bool:
    return (urlparse(url).hostname or "") in _LOOPBACK_HOSTS


def _correlation_token() -> str:
    """Mint the per-failure correlation ID token (R03/S2).

    Sanitized exception messages carry only a stable closed phrase plus
    this ``corr=<32-hex>`` token, so a fallback warning can be correlated
    with the server-side failure without any upstream detail (URL, body,
    raw exception text, key) crossing into the external surface.
    """
    return f"corr={uuid4().hex}"


class LLMError(RuntimeError):
    """Base class for LLM prose-source failures (always fallback-safe)."""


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
            raise LLMConfigError(
                f"LLM configuration incomplete: missing {', '.join(missing)}"
            )
        if provider not in SUPPORTED_PROVIDERS:
            raise LLMConfigError(
                f"unsupported LLM_PROVIDER {provider!r}; "
                f"supported: {', '.join(SUPPORTED_PROVIDERS)}"
            )
        if len(model) > 128:
            raise LLMConfigError(
                "LLM_MODEL exceeds the 128-char briefing_runs.model column"
            )
        extra_body = _parse_extra_body(os.environ.get("LLM_EXTRA_BODY", ""))
        timeout_seconds = _parse_timeout(os.environ.get("LLM_TIMEOUT_SECONDS", ""))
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
    except ValueError as exc:
        raise LLMConfigError("LLM_EXTRA_BODY is not valid JSON") from exc
    if not isinstance(parsed, dict):
        raise LLMConfigError("LLM_EXTRA_BODY must be a JSON object")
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
    except ValueError as exc:
        raise LLMConfigError("LLM_TIMEOUT_SECONDS is not a number") from exc
    if not LLM_TIMEOUT_MIN <= value <= LLM_TIMEOUT_MAX:
        raise LLMConfigError(
            f"LLM_TIMEOUT_SECONDS out of range "
            f"[{LLM_TIMEOUT_MIN:g}, {LLM_TIMEOUT_MAX:g}]"
        )
    return value


def build_system_prompt() -> str:
    """Standing instructions for the LLM prose source (llm-v3)."""
    return (
        "You write two sections of a structured macroeconomic briefing: "
        "'## Overview' then '## Statements'. Rules, enforced mechanically "
        "on your output:\n"
        "- Structure: begin with the heading '## Overview' and write 2-3 "
        "sentences summarizing the current picture in the validated "
        "claims. Then write the heading '## Statements' and cover the "
        "claims in short bullet points grouped by theme, with the "
        "indicator name in bold at the start of each bullet.\n"
        "- Emit ONLY those two headings. Never emit any other heading - "
        "in particular never 'Headlines', 'Key figures', 'Availability', "
        "'Limitations', 'Scope', or a document title; a machine-composed "
        "frame carries those sections.\n"
        "- State ONLY what the provided validated claims state. Copy every "
        "number, unit, period, and source exactly as given - never "
        "round, convert, compute, or introduce any other number (writing "
        "counts as words is safest). This applies to the Overview too.\n"
        "- No causal phrasing (because, due to, driven by, leads to).\n"
        "- No investment advice or recommendations.\n"
        "- No forecasts or forward-looking statements (will rise, expected "
        "to, outlook).\n"
        "- No merit rankings (best, worst, strongest, outperforms).\n"
        "- Name missing observations as missing; never imply a value.\n"
        "- Do not state scope counts or totals; a machine-composed footer "
        "carries them.\n"
        "- Plain markdown, no links, no tables. Short paragraphs or "
        "bullet lists only."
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
    statements = [c for c in validated_claims if c.kind in ("level", "change")]
    availability = [c for c in validated_claims if c.kind == "availability"]

    lines: list[str] = []
    lines.append(
        "Draft the '## Overview' and '## Statements' sections for a "
        "single-country briefing from these validated claims only:"
    )
    lines.append("")
    for claim in statements:
        lines.append(f"[{claim.kind}] {claim.text}")
    lines.append("")
    if availability:
        missing_ids = sorted({c.indicator_id for c in availability})
        summary = "; ".join(f"{facts.indicator_label(i)} [{i}]" for i in missing_ids)
        lines.append(
            "Recorded missing - name the missingness in general terms "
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
        paid_policy: PaidPolicy | None = None,
        timeout: float | None = None,
    ) -> None:
        self._settings = settings
        self._paid_policy = paid_policy
        self._transport = transport
        # An explicit timeout wins (tests); otherwise the configured
        # per-deployment value from settings, which from_env resolves
        # from LLM_TIMEOUT_SECONDS with the module default behind it.
        self._timeout = timeout if timeout is not None else settings.timeout_seconds

    @classmethod
    def from_env(cls) -> HttpLlmSource:
        return cls(LLMSettings.from_env())

    @property
    def model(self) -> str:
        return self._settings.model

    @property
    def prompt_version(self) -> str:
        return LLM_PROMPT_VERSION

    def _bound_paid_payload(self, payload: dict) -> None:
        policy = self._paid_policy
        if policy is None and isinstance(self._transport, httpx.MockTransport):
            return  # existing offline protocol tests, never a real HTTP transport
        contract = policy.billing if policy else None
        if (
            not policy
            or not policy.is_paid_enabled()
            or not contract
            or self._settings.provider != "openai-compatible"
            or not contract.base_url.startswith("https://")
            or contract.base_url != self._settings.base_url
            or contract.model != self.model
            or self.model not in policy.approved_policies
            or contract.input_price_per_mtok_minor != policy.input_price_per_mtok_minor
            or contract.output_price_per_mtok_minor
            != policy.output_price_per_mtok_minor
            or contract.output_field not in ("max_tokens", "max_completion_tokens")
            or self._settings.extra_body
        ):
            raise LLMConfigError("unverified billing contract")
        payload[contract.output_field] = policy.output_bound_tokens
        try:
            policy.worst_case_cost_minor()
            # Count a copy so even a mutating counter cannot change the wire limit.
            count = contract.count_input(json.loads(json.dumps(payload)))
        except Exception:  # noqa: BLE001 - fail closed on any external counter error
            raise LLMConfigError("unverified request cost") from None
        if type(count) is not int or not 0 < count <= policy.input_bound_tokens:
            raise LLMConfigError("input outside approved budget")

    def generate(self, prompt: str) -> str:
        url = f"{self._settings.base_url}/chat/completions"
        # extra_body merged UNDER the fixed keys: provider knobs (e.g.
        # enable_thinking) travel along, but model/messages/temperature
        # are never overridden by configuration.
        payload = {
            **self._settings.extra_body,
            "model": self._settings.model,
            "messages": [
                {"role": "system", "content": build_system_prompt()},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
        }
        self._bound_paid_payload(payload)
        headers = {
            "Authorization": f"Bearer {self._settings.api_key.get_secret_value()}",
            "Content-Type": "application/json",
        }
        with httpx.Client(
            transport=self._transport,
            # R03 (S1): bound every transport wait, not just read. The
            # read window keeps the configured value (the wire assertion
            # is request.extensions["timeout"]["read"]); connect/write/
            # pool are capped so the nominal worst case (read <=250 +
            # 10 + 10 + 5 = 275 s) nests under the client's 300 s with a
            # 25 s margin. Residual: httpx resets the read timeout per
            # chunk, so a slow-drip server can stretch total wall time -
            # a total-deadline watchdog is deferred R08 debt.
            timeout=httpx.Timeout(
                connect=10.0, read=self._timeout, write=10.0, pool=5.0
            ),
            trust_env=not _is_loopback(url),
        ) as client:
            try:
                response = client.post(url, json=payload, headers=headers)
            except httpx.HTTPError as exc:
                # R03 (S2): closed phrase + correlation ID only - never
                # the URL, never raw str(exc), never the key. The cause
                # chain stays internal for debugging; str(exc) does not
                # include it.
                raise LLMTransportError(
                    f"LLM endpoint unreachable {_correlation_token()}"
                ) from exc
        if response.status_code != 200:
            # R03 (S2): the status is the stable closed phrase; the
            # response body echo is gone - a gateway may echo secrets.
            raise LLMResponseError(
                f"LLM endpoint returned HTTP {response.status_code} "
                f"{_correlation_token()}"
            )
        try:
            body = response.json()
        except ValueError as exc:
            raise LLMResponseError(
                f"LLM endpoint returned malformed JSON {_correlation_token()}"
            ) from exc
        content = _extract_content(body)
        if not content:
            raise LLMResponseError(
                f"LLM endpoint returned empty prose {_correlation_token()}"
            )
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
