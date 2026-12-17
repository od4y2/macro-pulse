# AI Briefing configuration audit (sanitized — boolean presence only)

## Symptom
`POST /briefing` returns `llm_not_configured` — missing LLM_BASE_URL, LLM_MODEL, LLM_API_KEY.

## Root cause
Briefing generation runs in the **API process**, not the Streamlit app:
`POST /briefing` → `api/briefing.py:143 generate_briefing` → `briefing/generate.py`
→ `briefing/llm.py LLMSettings.from_env()` reads `os.environ` at call time.
Both running API processes were launched as bare `uvicorn macropulse.api.main:app`
WITHOUT `.env.local` sourced into their environment, so `from_env()` finds the LLM
keys empty → `generate.py:226/231` returns the `llm_not_configured` fallback.
The keys exist in `.env.local`; nothing loads them into the API process.

## Configuration presence (boolean only — no credential values)
| Location | PROVIDER | BASE_URL | MODEL | API_KEY | EXTRA_BODY |
|---|---|---|---|---|---|
| .env.local (file) | true | true | true | true | true |
| Local API :8000 (reads here) | false | false | false | false | false |
| Staging API :8001 (reads here) | false | false | false | false | false |
| Local Streamlit :8130 | true | true | true | true | true |
| Staging Streamlit :8131 | false | false | false | false | false |

Validity of .env.local values (boolean): provider supported true; model <=128 chars
true; base URL http(s) true; extra-body valid JSON object true.

## Why Streamlit-side keys do not help
Generation is in the API process; local Streamlit having LLM_* is irrelevant.
The cloud secrets bridge (cloud_runtime._bridge_secrets, BRIDGED_LLM_KEYS) is invoked
only from boot() in app/dashboard.py (Streamlit/cloud side, cloud_runtime.py:271);
the FastAPI process never calls it, and .streamlit/secrets.toml is absent locally
(only config.toml exists). No dotenv auto-load in the API. Staging Streamlit/API
correctly have none (staging isolation).

## Exact configuration required to enable real AI Briefing
The API process environment must contain non-empty LLM_BASE_URL, LLM_MODEL,
LLM_API_KEY (plus LLM_PROVIDER, default openai-compatible; optional LLM_EXTRA_BODY,
LLM_TIMEOUT_SECONDS) at the moment /briefing is called. Launch the API with
.env.local sourced into its env, e.g.:
  set -a; source .env.local; set +a; uvicorn macropulse.api.main:app --port 8000
Values already exist in .env.local; no credential change needed — only the process
environment that reads them. Wire format: OpenAI-compatible POST {LLM_BASE_URL}/chat/completions.

## Token Plan separation
Claude Code session carries ANTHROPIC_BASE_URL / ANTHROPIC_AUTH_TOKEN (Token Plan).
These are NOT the app LLM provider and were not used, bridged, or copied into app
config. The app uses its own LLM_* provider keys from .env.local.

## Constraints honored
No paid API call; no credential modified; no secret value printed (presence booleans
only); staging isolation intact; upgrade sequence uninterrupted. Briefing NOT enabled
here (would risk a paid call, forbidden by the batch); enabling is a launch-environment
change for the operator.
