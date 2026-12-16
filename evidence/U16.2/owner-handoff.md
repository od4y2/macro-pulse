# U16.2 owner-only handoff — test-app database switch (PAUSED)

Status: **PAUSED** until the owner performs the switch and a fresh process is
verified. No production change is requested or performed by this unit.

## Target facts (non-secret)
- Public test hostname: `macro-pulse-hl-test.streamlit.app`
- Staging alias (Neon branch name): `macropulse-u16-2-staging`
- Branch id: `br-icy-night-b5mplcsr` (project `blue-rice-74949654`)
- Parent: `br-green-leaf-b5prdn7n` (production root; NEVER written by U16.2)
- Created: 2026-12-16T17:14:02Z, non-default, owner-authorized.
- Staging schema head after the two additive migrations: `b7e3f1a9c2d4`
  (deployed U16 sits at `c9af6b543047`; migrations are additive-only).

## What the owner sets (single variable, read-only pooled)
- In the test app's Streamlit Secrets, set ONE of:
  - `DATABASE_URL`, or
  - `NEON_DATABASE_URL`
  to the **pooled, read-only** connection string of branch
  `macropulse-u16-2-staging` (Neon console: branch → connect → pooled;
  use the read-only role if available, otherwise the branch role with
  read-only intent — the app issues no writes).
- Precedence (src/macropulse/cloud_runtime.py:36,126-128): an explicit
  process-env `DATABASE_URL` always wins over secrets; otherwise secrets
  `DATABASE_URL` is used, else `NEON_DATABASE_URL` is bridged into
  `DATABASE_URL`. Ensure no stale env override exists on the test host.
- Never paste the secret into chat, evidence, or commits. This handoff
  deliberately contains no credential material.

## After the switch (fresh process required)
1. Reboot/redeploy the test app so a NEW process reads the secret.
2. Verify identity: Database sentinel panel (Provenance tab, bottom) shows
   alembic `b7e3f1a9c2d4`, normalized count 16065, dbname `neondb` and a
   Neon host tail; plus the Neon branch metadata above. The `alias`/`branch`
   fields are OPTIONAL operator labels (env `MACROPULSE_DB_ALIAS` /
   `MACROPULSE_NEON_BRANCH`): without them the cloud sentinel shows the
   defaults `local-dev` / `""` — that is expected, not a mismatch. The owner
   may set `MACROPULSE_DB_ALIAS=staging` (non-secret) for a clearer label.
   A matching data fingerprint alone is high consistency, NOT proof of
   branch identity.
3. Re-run the read-only site smoke (no captures) and record the receipt.

## Pre-switch checks recorded by this unit
- Redistribution: all exposed series come from the same public statistical
  providers already served by the deployed U16 test app; the union adds no
  new provider class and no invented observations.
- Compatibility: additive-only migrations; S03-pinned API schemas and U04.1
  display behavior unchanged.
- Paid providers: AI generation remains disabled in smoke; zero paid calls.