# U16.2 preserved blockers (owner-controlled; local work continues)

## B1 — RESOLVED 2026-12-16 (owner re-authenticated Neon CLI)
- Owner restored CLI auth mid-batch and confirmed project blue-rice-74949654.
- Child branch created under owner authorization: `macropulse-u16-2-staging`
  = br-icy-night-b5mplcsr, parent br-green-leaf-b5prdn7n (production root),
  created 2026-12-16T17:14:02Z, non-default. No production writes.
- Historical record of the expired-session blocker retained below.

### B1 (historical) — Neon CLI session expired (blocks Neon child branch creation)
- Observed 2026-12-16T16:4xZ: `neon me` (CLI v5.0.0, profile DEFAULT, oauth)
  rejected the stored session: authorization-server error class
  `invalid_grant` (expired/revoked refresh grant). No secret values printed.
- Consequence: branch metadata reads and creation of the isolated child
  `macropulse-u16-2-staging` via CLI/API are unavailable until the owner
  re-authenticates (`neon auth`) or creates the child in the Neon console.
- Database-level reads/writes are NOT affected: the connection strings in
  .env.local remain valid; read-only Neon measurement and pg_dump proceed.
- Owner authorization for the child exists (batch directive 2026-12-17);
  only the credential/session step is owner-controlled.
- Per owner batch directive: preserve this blocker and continue independent
  local development on verified isolated data. U16.2 cloud parity remains
  PARTIAL / PAUSED at this sub-gate; resume without reimport once the child
  exists (unit requirement 4).

## B2 — test-app database switch is owner-only (unit requirement 5)
- The public test app's Streamlit Secrets are owner-controlled. Handoff
  (hostname, staging alias, required variable name, precedence note) is
  delivered in evidence/U16.2/owner-handoff.md; until the owner switches and
  a fresh process is verified, cloud parity is NOT claimed.