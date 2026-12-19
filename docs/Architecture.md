# Architecture and Runbook

The [0.1.8 rollout notes](ArchitectureDelivery.md) cover source selection, dataset revision headers, trigger installation, publication history, refresh ownership and the offline briefing simulator. Review the [schema additions](DatabaseContract.md) before starting the integrated version 0.1.11. The [local configuration guide](R11C_Start.md) documents required database settings.

## 1. System architecture

```text
Official APIs / approved files
        |
        v
Connector layer (FRED, World Bank, ILOSTAT, BIS)
        |
        v
Raw observation store -> validation -> normalized observations
        |                              |
        |                              v
        +----------------------> derived metric engine
                                       |
                                       v
                              FastAPI service layer
                                       |
                  +--------------------+------------------+
                  v                                       v
          Streamlit dashboard                    Structured AI briefing
```

The Streamlit entry point is `app/dashboard.py`. It builds one
`DashboardContext` per rerun and calls `dashboard/navigation.py`. Each
registered page owns its controls and presentation. Shared state transitions
live in `dashboard/state.py`. Code paths below are relative to `src/macropulse/`.

```text
web and dashboard -> features (results) -> views and analysis
views and analysis -> selection (logical series, source roles and vintages)
dashboard and web -> daily (offline edition archive)
dashboard renderers -> views/fetch -> views/client -> query API
ops/refresh + ops/snapshot_import -> ops/providers -> connectors
ops/alfred_history + ops/snapshot_import -> ops/import_batches
```

See the [review](ArchitectureReview.md) for the boundaries, diagnostic
exception, regression checks and outstanding risks. The dependency diagram
shows call paths. The six page modules are listed in `dashboard/navigation.py`.

## 2. Baseline technology
- Python 3.12+
- FastAPI + Pydantic
- PostgreSQL in Docker; do not install PostgreSQL directly unless Docker fails
- SQLAlchemy + Alembic
- httpx
- Streamlit + Plotly
- pytest + Ruff

## 3. Data model
Core entities: `countries`, `indicators`, `source_catalog`, `release_calendar`, `raw_observations`, `normalized_observations`, `derived_metrics`, `metric_versions`, `data_quality_flags`, `briefing_runs`, and `briefing_claims`.

Every normalized observation must preserve period, release time, retrieval time, vintage/version, unit, frequency, seasonal adjustment, source, and quality grade.

## 4. Scientific and statistical rules
All formulas in student-facing and research documents must use proper display mathematics. Linear fallback notation is prohibited. Formula implementation must have deterministic tests covering normal, boundary, missing-data, and invalid-input cases.

## 5. AI boundary
Public briefing requests use a free template. The offline test simulator
can select validated statement IDs. The application renders amounts and
references. See [the briefing contract](AIBriefing.md).

## 6. Local runbook

Use an isolated development shell. Configure `MACROPULSE_DB_PASSWORD_FILE`
and `DATABASE_URL` as described in the [configuration guide](R11C_Start.md).
Clear `NEON_DATABASE_URL` for local use. Verify the target before migrating.
The API and dashboard need separate terminals.

```bash
docker compose up -d db
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
alembic upgrade head
python scripts/check.py  # lint and import checks
docker pull postgres:16-alpine  # only if missing locally
python scripts/check.py --full  # integration candidates only
uvicorn macropulse.api.main:app --reload
MACROPULSE_API_URL=http://127.0.0.1:8000 streamlit run app/dashboard.py
```
