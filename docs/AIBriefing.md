# Structured AI Briefing (S16)

The briefing layer generates prose **only from validated JSON with
citations, under rejection tests**. Package: `src/macropulse/briefing/`.

## Pipeline

```
S13 query service  →  BriefingFacts (validated JSON)  →  build_claims
                       (real / missing / excluded         (deterministic templates)
                        partition)                              ↓
briefing_runs +  ←  record_briefing_run  ←  adjudicate_all  ←  Claim
briefing_claims       (persistence)        (accept / REJECT     (atomic, cited)
                                            with closed reasons)
                                                 ↓
                            render_briefing  +  check_prose
                            (document,          (banned-phrase
                             rejection report)   rejection layer)
```

1. **Facts** (`facts.py`): `BriefingFacts.from_observations()` consumes
   observation dicts exactly as served by the query service
   (`ObservationOut` shape; fetch with `latest_vintage=True`) and
   partitions them: real-evidence values are `facts` (the only things a
   briefing may state), real-evidence NULLs are `missing` (surfaced as
   availability statements, never hidden), and anything not
   `evidence_label="real"` (mocked/synthetic/cached/external) is
   `excluded` — counted and named under Limitations, never stated as
   observed. Construction rejects ambiguous sources, inconsistent units
   or frequencies, duplicate periods and unknown evidence labels.
2. **Claims** (`claims.py`): every statement is an atomic `Claim`
   (`level` / `change` / `availability`) carrying the observations it
   cites (`refs`, the S03 observation identity). Claims are built by
   deterministic templates — one level claim per (country, indicator)
   at its latest observed period, one change claim when the two latest
   observed periods are exactly one frequency step apart (no
   comparison across gaps: a "rose from" sentence across a gap would
   mislead about timing), one availability claim per recorded missing
   observation.
3. **Adjudication** (`adjudicate`): every claim is validated against
   the facts JSON — exact value match, citation resolution — and
   rejected with a reason from a closed vocabulary:
   `fact_not_found`, `value_mismatch`, `evidence_not_real`,
   `missing_value_claimed`, `citation_missing`, `citation_mismatch`,
   `availability_contradicted`, `reason_mismatch`.
4. **Prose** (`prose.py`): `render_briefing()` assembles the document
   from **validated claims only** (rejected text never renders; a count
   of rejections appears under Limitations). The document is markdown
   with a machine-composed readability frame — `## Headlines`
   (deterministic bullets from validated claim fields), `## Key figures`
   (a table), `## Statements` (the validated claim texts verbatim),
   `## Availability` (compacted to per-indicator counts), and
   `## Limitations` — described under *Document structure* below.
   `check_prose()` is the banned-phrase rejection layer — causal
   phrasing, investment advice, forecasting, and merit rankings (closed,
   named regex vocabulary) — which the rendered document must itself
   pass.
5. **Persistence** (`run.py`): `record_briefing_run()` writes one
   `briefing_runs` row (generator identity + prompt version + status)
   and one `briefing_claims` row per attempt — **including rejected
   claims with `validated=False`** — so the audit trail records what
   was refused, not only what passed.
6. **Orchestration** in `generate.py` builds facts, adjudicates claims
   and renders a document for one country. Public requests use the
   template by default. The optional simulator can select claim IDs.
   `generate_briefing()` returns a `BriefingOutcome` and records one
   audit row unless the caller specifies `record_run=False`. Direct
   callers should specify `template_only=True` to prevent automatic
   resolution of the low-level model adapter from the environment.

## Document structure

Both document paths — the LLM path (`compose_document`) and the
deterministic fallback (`render_briefing`) — open with the same
machine-composed frame (`frame_head_lines`), so the readability never
drifts between them:

```markdown
# MacroPulse briefing — Germany (DEU)

Scope: 1 economies, 11 indicator(s), 372 validated observations …        ← scope_line(), counts from the facts

## Headlines
- **Consumer price inflation [cpi_inflation_pct]**: **2.17** percent_per_year
  in 2025-01-01, down from 2.26 in 2024-01-01.                            ← first 4 series, sorted (never merit-based)
- Recorded missing: 354 observation(s) across 11 indicator(s) — itemized under Availability.

## Key figures
| Indicator | Latest period | Value | Change | Source |                   ← exhaustive (one row per series)
|---|---|---|---|---|
| Consumer price inflation [cpi_inflation_pct] | 2025-01-01 | **2.17** percent_per_year | down from **2.26** (2024-01-01) | world_bank FP.CPI.TOTL.ZG |

_Values in Headlines and Key figures are rounded for display (2 decimals); Statements carry full precision exactly as served._   ← ROUNDING_NOTE, only when rows exist

## Overview            ← appears only with a valid selection
<validated claim texts rendered in selection order>

## Statements
- <validated claim texts verbatim, full precision, full citations>        ← rendered from claims on both paths

## Availability        ← compacted on BOTH paths
- account_ownership_pct: 34 observation(s) recorded missing (reasons: …).
- The full per-observation list is persisted with this run's claims (audit trail).

## Limitations
- <limitation_lines(): excluded/rejected counts, the NON_CLAIMS boundary line>
```

The frame is machine text: Headlines and Key figures round for display
(`display_value`, ROUND_HALF_UP over `repr`, 2 decimals, trailing zeros
stripped, a nonzero that would round to zero shown as `<0.01`/`>-0.01`
rather than flattened to `0`) and say so via the ROUNDING_NOTE; the
`## Statements` section and the persisted claims carry the served
precision exactly. Multi-country payloads (the fallback's
`render_briefing` only — generation is one country per run) gain an
Economy column and an `(ISO3)` suffix per headline. The document never
computes a comparison the claims layer refused: a change clause appears
only when a validated change claim exists (consecutive periods). The
Availability section names every indicator with recorded-missing counts
and points at the audit trail; the 354-bullet per-observation wall is
gone from the document but fully retained in the persisted claims.

## AI boundary

The public `POST /briefing` endpoint uses the deterministic template. A model key in the environment does not enable paid generation on this endpoint. A stable dataset pin is checked before building facts. Ambiguous series fail before dispatch. The response keeps its original evidence references and each completed generation is audited.

The v4 selection protocol accepts two sections, `## Overview` and `## Statements`. Under each, the simulator may choose validated IDs such as `[change:gdp_real_growth]`. The application renders their exact claim text. It checks the country, period, measurement basis and citations before allowing a comparison. Arbitrary prose, a swapped comparison or an unrecognized ID produces a fallback. Existing runs retain their original prompt versions.

## Offline generation and recovery

`create_app` accepts a simulator factory with an explicit `OfflinePolicy`. Use only trusted, isolated test code. The server supplies the principal and model policy. The request supplies an `Idempotency-Key`. Identical requests reuse the stored result. A changed country, dataset revision, model, prompt version or fixed cost under the same key conflicts. The application makes no automatic POST retries.

`briefing/guard.py` serializes the short reservation transaction, including daily unit and concurrent-slot checks. The simulated call runs after commit. A transport failure or unknown outcome holds the reservation. A crash leaves a reserved row which becomes eligible for reconciliation after 30 minutes. Only the offline operator helper `reconcile` accepts a previously verified receipt with matching reservation ID and digest. A confirmed charge consumes the reserved units and a confirmed unsent request releases them. Repeating the same receipt has no additional effect. There is no public settlement endpoint.

The simulator measures fixed units. Authentication, production policy, real provider billing and spending enforcement are outside this proof. The low-level `HttpLlmSource` adapter and its mock-transport tests remain available separately. Do not expose that adapter as a public generation path.

| Reason | Template fallback |
| --- | --- |
| `llm_not_configured` | Free template mode or invalid model configuration |
| `llm_transport_error`, `llm_response_error` | Provider outcome unavailable |
| `banned_phrase`, `fabricated_number` | Prohibited wording or an unsupported numeric token |
| `frame_conflict`, `empty_llm_prose` | Invalid structure or empty selection |
| `unverified_statement` | A line is not a unique allowed statement ID for this request |
| `no_validated_statements` | No eligible value claim |

## Values and wording conventions

- **Statements and persisted claims render at full precision (`repr`)** —
  the briefing states exactly what the service served. The
  machine-composed **Headlines / Key figures frame rounds for display**
  (`display_value`: ROUND_HALF_UP over `repr`, 2 decimals, trailing
  zeros stripped) under the visible `ROUNDING_NOTE`; rounding is
  presentation of a validated value, never a restatement of the record,
  and the exact value always survives in the Statements section and the
  audit trail. A nonzero value that would round to zero shows as
  `<0.01`/`>-0.01`, never a fabricated `0`.
- Numeric scanning rejects unsupported tokens early. The selector accepts
  only IDs from the validated claim set. The renderer inserts the values
  and references, including the direction of any comparison.
- Direction wording is descriptive comparison only: `up from` /
  `down from` / `unchanged from`.
- The document is pure: no clock reads, no I/O. The run row records
  the time; the document does not.

## Live demo

```bash
# service running on :8000, then:
PYTHONPATH=src .venv/bin/python evidence/S16/live-demo-script.py
```

Fetches the latest-vintage real-WB panel, builds and adjudicates
claims, renders and phrase-checks the document, demonstrates both
rejection paths on deliberately bad input (a tampered value and a
causal sentence), persists the run to the dev database, and re-reads
the rows. Output: `evidence/S16/live-demo-output.txt`.

## Verification

- `tests/test_briefing.py` covers facts partition and construction
  gates; claim building incl. boundary cases (quarterly step,
  no-change-across-gap, unknown frequency); every rejection reason
  exercised; the rendered document passing `check_prose`; citations
  and full precision in prose; excluded observations named in
  limitations; persistence round-trip with validated flags and
  evidence-ref JSON; `status` kwarg validation; the numeric-fidelity
  guard (`numeric_tokens`, `check_numeric_fidelity`: decimal equality,
  comma grouping, fabrication flagged, dedup); the readability frame —
  section order, ROUNDING_NOTE placement, `display_value` rounding
  (incl. `<0.01`/`>-0.01`, banker's-rounding traps, extremes), Key
  figures rows (single/level-only/multi-country Economy column, pipe
  escaping), Headlines 4-bullet cap vs exhaustive table, compacted
  Availability, `title_line` country naming and iso3 fallback, and the
  `check_frame_conflict` guard (accepted two-section shape, missing/forbidden
  headings, inline mentions never trip it).
- `tests/test_briefing_llm.py` covers `LLMSettings.from_env`
  (success, trailing-slash strip, missing-var names-only messages,
  unsupported provider, overlong model, `LLM_EXTRA_BODY` parsing and
  malformed-value errors); system/user prompt contents (validated
  claims only, rejected excluded, no secret in any prompt) incl. the
  v4 statement selection contract (`## Overview` before `## Statements`,
  frame headings forbidden, `LLM_PROMPT_VERSION == "llm-v4"`, the
  user-message first line); request shape over `httpx.MockTransport`
  (path, Bearer header, body, extra keys merged under the fixed ones);
  4xx/5xx, malformed JSON, bad response shapes, transport failure —
  each with the API key absent from every raised message; call-time env
  read.
- `tests/test_briefing_generate.py` covers the orchestration and
  fallback matrix over a FakeSource — LLM success (completed row, full
  section order Headlines→Key figures→Overview→Statements→Availability→
  Limitations, ROUNDING_NOTE present), every warning path (banned
  phrase, fabricated number, transport/response error, empty prose,
  unconfigured env, no validated statements with the LLM never called),
  the frame gate (echoed frame heading, missing Overview; banned-phrase
  and fabricated-number win over frame-conflict), both document paths
  passing `check_prose`, foreign-country rejection, append-only runs,
  `record_run=False`, warning truncation, config warnings naming
  variables not values, and the closed nine-reason warning vocabulary.
- `tests/test_api_briefing.py` covers the free endpoint, the offline
  simulator, empty scope, unknown or invalid country, run lookup,
  retry handling and reservation ownership across connections.
- `tests/test_views.py` covers client POST body/path and the
  nested briefing timeout, error text naming the method, GET run
  path, the D11 timeout-nesting invariant, and `briefing_highlights`
  (latest + consecutive prior selection with up/down/unchanged/None
  direction, no comparison across a gap, non-real and NULL-value rows
  skipped, deterministic sorted order, empty input → `[]`).
- `tests/test_cloud_runtime.py` covers the secrets bridge —
  values land verbatim, env-explicit wins, missing/raising secrets
  skip silently, non-str stringified, the bridged-key vocabulary,
  scheme normalization.

No test anywhere calls a live LLM; every generation is served by a
fake source or a mocked transport.
