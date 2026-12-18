# Architecture and Runbook

## 1. System architecture

```text
Official APIs / approved files
        |
        v
Connector layer (FRED, World Bank, ILOSTAT, BIS; later IMF/OECD/ITU)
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

Provider dispatch (R07, audit A5): `ops.refresh` binds each source system in
ONE explicit table — `connectors/adapters.py::PROVIDER_BINDINGS` — pairing a
lazy connector factory with an adapter `fetch(connector, target) -> FetchedSeries`.
`default_connector_factory` and `_do_fetch` are thin delegations to that table;
adding a provider means one new binding (plus its connector and catalog/schema
governance), never an edit to existing providers or macros. Targets satisfy a
structural `FetchTarget` protocol, so connectors/adapters never import `ops`.
Retry and persistence orchestration plus the FRED no-API-key guard stay in
`ops.refresh`; provider-specific parsing, timeout/retry classification and
raw-payload preservation stay in the connectors. No dynamic plugin discovery.

## 2. Baseline technology
- Python 3.12+
- FastAPI + Pydantic
- PostgreSQL in Docker; do not install PostgreSQL directly unless Docker fails
- SQLAlchemy + Alembic
- pandas/numpy/httpx
- Streamlit + Plotly
- pytest + Ruff
- APScheduler or platform cron

## 3. Data model
Core entities: `countries`, `indicators`, `source_catalog`, `release_calendar`, `raw_observations`, `normalized_observations`, `derived_metrics`, `metric_versions`, `data_quality_flags`, `briefing_runs`, and `briefing_claims`.

Every normalized observation must preserve period, release time, retrieval time, vintage/version, unit, frequency, seasonal adjustment, source, and quality grade.

## 4. Scientific and statistical rules
All formulas in student-facing and research documents must use proper display mathematics. Linear fallback notation is prohibited. Formula implementation must have deterministic tests covering normal, boundary, missing-data, and invalid-input cases.

## 5. AI boundary
The LLM may summarize validated facts, compare periods, describe cross-indicator context, and state limitations. It may not calculate source-of-truth metrics, invent causes, hide missingness, or produce financial advice.

## 6. Local runbook
```bash
cp .env.example .env
docker compose up -d db
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
alembic upgrade head
python -m pytest
uvicorn macropulse.api.main:app --reload
streamlit run app/dashboard.py
```

## R09 · Synthetic asset identity and information sets

The current normalized identity in `src/macropulse/db/models.py` is appropriate for macro observations. Two equities can share indicator, economy, session date, vintage and provider. Their prices must still occupy different series. The R09 test uses two issuers, instruments and listings with one fictional ticker on different venues. Symbol lookup without venue would lose a price. A relisting or a change of quote basis needs explicit identity mapping before a storage design is proposed.

    Synthetic issuer → instrument → listing + venue → quoted series
    Ordered currency pair + fixing venue             → quoted series
    Series + observation date → eligible revision → FeatureResult
    Instrument + independent action event → adjusted view of raw observations

Series metadata includes provider, unit, currency and basis. FX has an ordered numerator and denominator. A revision has its own event identity and ordinal. An ambiguous top ordinal fails closed for that leg. Raw prices are never rewritten by the action ledger. At a later information cutoff a user can inspect a specific historical observation date. Carrying that price to a date with no observation would change sample membership and is forbidden.

The fixture uses a fictional eastern venue close as the common information cutoff. All times are timezone-aware and compared in UTC. A trusted release, first knowledge and effectiveness must all be at or before the cutoff. Retrieval records an archive operation and cannot establish publication. A separately observed closing print published five minutes after close cannot enter that close. Missing publication or knowledge is unavailable. Session calendar gaps and ambiguous rows are reported, with no imputation.

Production paths are unchanged. The existing Provenance tab still uses the releases timeline and UTC-day replay. Only tests import the synthetic model, which depends on the shared feature envelope, registries and session alignment. A6 persistent market identity and E1 production intraday research remain open. Production adoption needs licensed source provenance, authoritative exchange calendars, point-in-time symbology and action history, explicit cache/export identities and separate storage review.
