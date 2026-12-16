# U16.2 source adapter boundary (unit requirement 7)

## Boundary
- Fetch adapters live in `src/macropulse/connectors/` (one module per source
  system). They emit raw provider payloads; nothing downstream knows the
  endpoint, credentials or transport.
- Normalization (`src/macropulse/pipeline/`, locked S02 catalog in
  `src/macropulse/catalog.py`) maps raw payloads to the fixed identity
  `(indicator_id, country_iso3, period, vintage)` with exact Decimal values.
- Storage/reconciliation (`src/macropulse/ops/union_reconcile.py`,
  `src/macropulse/db/`) accepts a SQLAlchemy `Engine` only: no env vars, no
  Streamlit import, no endpoint-specific code path. The same tested procedure
  runs against the local docker original (read-only), the disposable restore,
  the disposable staging DB and the authorized Neon child.

## Independence proof (read-only)
- `scripts/u16_2_recheck.py`: identity maps collected through the same
  collector for both endpoints; shared identities compare equal by exact
  value string (0 conflicts), so normalized content does not depend on which
  endpoint served it.
- `scripts/u16_2_staging_union.py restore-verify`: disposable restore of the
  Neon backup reproduces the Neon identity map exactly (`keys_equal`), i.e.
  endpoint choice (Neon live vs restored copy) leaves normalized inputs
  unchanged.
- Union driver guards: cross-store logical source refs equal for every shared
  identity (`cross_store_ref_mismatch = 0` required before any insert).

## No architecture migration
U16.2 adds reconciliation tooling and evidence only. S03-pinned API schemas,
U04.1 display behavior and the connector/pipeline/db layering are unchanged.