# MacroPulse BigBang Project System

## Project identity
MacroPulse is a global macroeconomic monitoring and statistical-blind-spot analysis platform. It combines traceable public macroeconomic data, transparent derived metrics, structured AI briefings, and explicit methodology/limitations.

## MacroPulse 3.0 local candidate

See the [verification and recovery record](docs/MP3_HANDOFF.md), [local walkthrough](web/README.md) and [anonymous trial form](docs/MP3_TRIAL.md). The policy prototype uses synthetic regions only.

## Current development guide

The integrated package is **0.1.11**. Start with the [system map](docs/Architecture.md),
[configuration guide](docs/R11C_Start.md), [extension guide](docs/FeatureExtension.md)
and [database contract](docs/DatabaseContract.md). Interactive research, the offline Daily reader
and the six Streamlit pages share one Python package.
The [React workspace](web/README.md) uses the same Python package and queries the local API on port 8001. Use `Start-MacroPulse.command` (5190) for React and /classic/. The separate fallback `Start-Classic.command` opens Streamlit on 8161.
The schedule and starter instructions below describe the original teaching project.

Run `python scripts/check.py` for lint and dependency boundaries, then select tests for the behavior you changed. `python scripts/check.py --full` includes PostgreSQL and the Python workspace tests. Run `cd web && npm ci && npm test && npm run build` when changing the frontend. The API requires migrations through `ae410005`. The default briefing endpoint uses the free template.

Use Python 3.12+ in a virtual environment. The regular suite skips PostgreSQL
integration tests. The full suite creates its own temporary cluster using a
local Docker daemon and a locally available image. It needs no application URL.

```bash
python -m pip install -e '.[dev]'
# For daily development
python scripts/check.py
```

For an integration or release candidate, use the full check instead.

```bash
docker pull postgres:16-alpine  # only if the image is missing
python scripts/check.py --full
```

Keep `MACROPULSE_TEST_DB_URL` and `PGSERVICE` unset for the full suite.
The [dependency checks](tests/test_architecture.py) run in both modes.

## Locked schedule
- Vibe Coding environment setup: **2 hours**, separate from core instruction.
- Core tutoring and implementation: **20 sessions x 60 minutes**.
- Software contingency: **2 hours**, used only for integration, API, deployment, or recovery work.
- Total planned envelope: **24 hours**.

## Prepared-starter route
The repository in this pack is already initialized. **Do not rerun INIT.**

1. Extract `MacroPulse_Starter_Repository.zip`.
2. Open a terminal in the extracted folder.
3. Create a baseline Git commit.
4. Paste `prompts/WORKSPACE_AUDIT.md` into the coding assistant once.
5. Execute `prompts/S01_Research_Scope_and_Claims.md` only.
6. After acceptance, update evidence and state files, commit, and stop.

## Delivery boundaries
- No fabricated macroeconomic values, release dates, citations, or test results.
- AI generates prose only from validated structured inputs.
- No investment advice, price targets, or causal claims unsupported by evidence.
- Real, synthetic, mocked, cached, and externally sourced data must be labelled separately.

## Local service smoke check

Run against an isolated local database. See the [local configuration
guide](docs/R11C_Start.md). Compose requires `MACROPULSE_DB_PASSWORD_FILE`
outside the checkout. Online migration requires `DATABASE_URL`.
Unset `NEON_DATABASE_URL` for local work. Verify the database target first.

```bash
docker compose up -d db
alembic upgrade head
python -m macropulse.smoke
```
