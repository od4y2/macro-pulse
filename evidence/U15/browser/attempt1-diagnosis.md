# U15 browser smoke — attempt 1 FAIL (environment, not application)

Run log: `run-2026-12-16T09-10-58-674Z.log`. Report: `attempt1-smoke-report-FAIL.json`
(passed:false, 0 sessions). The FIRST session `cold-1` timed out (60s) waiting for
`getByRole('tab', {name:'Country view'})` — the tab bar never rendered.

## Root cause (diagnosed, not an assertion failure)
The long-running Streamlit :8130 process (pid 32185, started 15:22 for U14) held a
STALE `macropulse.catalog` module in `sys.modules` (the pre-U15 13-indicator CATALOG).
Streamlit re-executes `app/dashboard.py` from disk each session, but already-imported
modules stay cached in the process. The NEW `views/gdp_levels.py` (first imported now)
does `from macropulse.catalog import CATALOG` → resolved to the STALE cached catalog →
`_GDP_INDICATOR = next(i for i in CATALOG if i.indicator_id == "gdp_real_level")`
raised `StopIteration` → "Uncaught app execution" → no tab bar.

Streamlit log evidence (attempt 1):
```
File ".../app/dashboard.py", line 103, in <module>
    from macropulse.views.gdp_levels import (
File ".../src/macropulse/views/gdp_levels.py", line 46, in <module>
    _GDP_INDICATOR = next(i for i in CATALOG if i.indicator_id == GDP_INDICATOR_ID)
StopIteration
```

## Why the code is correct (no change needed)
- Disk `catalog.py` has 15 indicators incl. `gdp_real_level` + `policy_rate_international`
  (verified: `CATALOG size: 15`, both present).
- Full pytest **2229 passed** (incl. the 8 new `test_u15_dashboard.py` AppTest tests) —
  pytest imports catalog FRESH from disk, so AppTest renders correctly.
- `scripts/u15_acceptance.py` 10/10 PASS against the running API.

## Fix (the documented "RESTART :8130 after a view change" requirement)
Killed stale pid 32185; started a fresh Streamlit :8130 (pid 96861) with
`MACROPULSE_API_URL=http://127.0.0.1:8000 PYTHONPATH=src`, NEON/DATABASE_URL unset,
log `/tmp/u15_streamlit_8130.log`. The fresh process imports the 15-indicator catalog.
Quick headless probe (real Chrome): TAB BAR VISIBLE true, all 6 tabs, stException 0,
pageErrors 0, no StopIteration. NO application code changed; NO assertion weakened.
Full 18-session re-run follows (attempt 2).

---

# Attempt 2 FAIL (second stale-process layer: the API source_system enum)

Run log: `run-2026-12-16T09-16-58-486Z.log`. Report: `attempt2-smoke-report-FAIL.json`.
After the Streamlit restart, `cold-1` rendered the tab bar but clicking **Country view**
surfaced an `stException`. The Country view fetches ALL indicators for the selected
country (`indicator_id=None`); the API returned **HTTP 500** for the `bis` series.

## Root cause
The API process (uvicorn :8000, pid 59501) had been running since **Dec 15 21:49** —
it predates U14/U15 and cached `db/models.py`'s `Enum(*SOURCE_SYSTEMS)` built from the
OLD 3-value tuple. U15 is the FIRST unit to add a `source_system` enum value (`bis`),
so the stale process could not deserialize a `source_catalog` row with `system='bis'`:

```
LookupError: 'bis' is not among the defined enum values.
Enum name: source_system. Possible values: fred, world_bank, ilostat
```

(`SourceOut.system` is a plain `str`; the failure is SQLAlchemy's DB-enum processor in
the stale ORM model, not the response schema.) `world_bank`/`fred` indicators serialized
fine (200); only `bis` 500'd. The disk `catalog.py` SOURCE_SYSTEMS already includes `bis`
and the alembic migration `b7e3f1a9c2d4` added it to the DB enum — the running process
was simply stale.

## Fix
Restarted uvicorn :8000 (killed pid 59501 → fresh pid 10402) with NEON_DATABASE_URL /
DATABASE_URL UNSET (→ local docker default), PYTHONPATH=src, log /tmp/u15_uvicorn_8000.log.
Verified: API X-Total-Count 15771 == local DB normalized 15771 (LOCAL, Neon untouched);
`policy_rate_international` USA → 200 (system "bis"); all-indicator USA fetch → 200;
/indicators serves 15 incl. both U15 series. NO application code changed; NO assertion
weakened. Both services (API + Streamlit) now import the current 4-value SOURCE_SYSTEMS.

## Lesson (U15-specific, recorded for reuse)
"uvicorn reads the DB live, no restart for new DATA" is true for observations, but a NEW
`source_system` ENUM VALUE is a CODE change (`db/models.py` builds `Enum(*SOURCE_SYSTEMS)`
at import). U15 adds `bis` → BOTH the API and Streamlit long-running processes must be
restarted to rebuild the enum / re-import the catalog. U14 added only `fred`-sourced
indicators (enum unchanged) so it needed no API restart; U15 is the first that does.
Full 18-session re-run follows (attempt 3).

---

# Attempt 3 FAIL (harness selector ambiguity — NOT a stale process, NOT a product defect)

Run log: `/tmp/u15_browser_attempt3.log`. Report: `attempt3-smoke-report-FAIL.json`
(passed:false). With BOTH services fresh, all SIXTEEN regression sessions through
`u12-integration` passed (steps complete, consoleErrors=0 pageErrors=0 failedRequests=0,
asset-block 27/1 intentional). The run aborted in the **u14-gdpc1** session:

```
provenance provenance-indicator -> Real GDP level
SMOKE FAILURE: Error: u14 disclosure missing: "release 53, Gross Domestic Product"
    at runU14Session (scripts/smoke_browser.js:4591)
```

Because u14-gdpc1 threw, the 18th session `u15-gdp-rates` never ran (u15GdpRatesFlow:false).

## Root cause (a U15-induced harness selector ambiguity)
`selectProvenance` matches options by SUBSTRING + `.first()`:
`options.filter({ hasText: matchText }).first()`. The u14 session passed the bare prefix
`"Real GDP level"`. In U14 that matched ONE option (`gdp_real_level_usa` =
"Real GDP level (US)"). U15 added a SECOND indicator `gdp_real_level` =
"Real GDP level (constant LCU)" — so the prefix now matches TWO options and `.first()`
resolved to the WB constant-LCU levels, which have NO confirmed release-53 calendar, so
the CONFIRMED_RELEASE_NOTE ("release 53, Gross Domestic Product") never rendered.

The PRODUCT is correct: the two indicators have DISTINCT full display names
("Real GDP level (US)" vs "Real GDP level (constant LCU)"), the U14 confirmed-release
section is byte-unchanged and still renders for `gdp_real_level_usa` (proven by the
18/18 U14 acceptance + the full pytest suite). Only the harness's ambiguous prefix
became non-unique when U15 added a same-prefix indicator.

## Fix (selector disambiguation — NO product change, NO assertion weakened)
`scripts/smoke_browser.js` line 4576: select the EXACT U14 GDPC1 display name
`"Real GDP level (US)"` instead of the prefix `"Real GDP level"`. All five disclosure
needles + confirmedCount>0 + archive!=unavailable + nMulti>0 still run on the CORRECT
GDPC1 indicator. The u15 session already used the full unambiguous name
`"Real GDP level (constant LCU)"` (lines 4767/4867), so it needed no change.
`node --check` OK. Full 18-session re-run follows (attempt 4).

## Lesson (recorded for reuse)
When a unit adds an indicator whose display name shares a PREFIX with an existing one,
every harness selector that matched the old name by substring/prefix must be tightened
to the EXACT full name — a `.first()` substring match silently resolves to the wrong
option. This is the selector analogue of the U14 rendered-markdown caption-needle
lesson: assert against the precise rendered option text, never an ambiguous prefix.
A regression session failing on a newly-ambiguous selector is a HARNESS precision bug,
not a product regression and not a reason to weaken a product assertion.

---

# Attempt 4 FAIL (u14 fixed; u15 expander visibility-probe bug — NOT a product defect)

Run log: `/tmp/u15_browser_attempt4.log`. Report: `attempt4-smoke-report-FAIL.json`.
The attempt-3 selector fix WORKED: **u14-gdpc1 passed** (7 steps, 81850ms, 0 errors,
u14Gdpc1Flow:true) and all sixteen regression sessions stayed green. The run then
reached the 18th session `u15-gdp-rates`, which completed the GDP indicator switch +
USA/CHN selection + Indexed mode, then timed out opening the GDP coverage expander:

```
SMOKE FAILURE: locator.waitFor: Timeout 60000ms exceeded.
  waiting for locator('[data-testid="stExpander"]').filter({ hasText: 'GDP-level coverage' })
    .first().locator('[role="grid"]').first() to be visible
  117 × locator resolved to hidden <table role="grid" aria-rowcount="3" aria-colcount="9">
    at openExpanderByTitle (scripts/smoke_browser.js:4740)
```

## Root cause (a harness visibility-probe bug, verified by probe)
`openExpanderByTitle` waited for the expander's `[role="grid"]` to become VISIBLE.
But `st.dataframe` (glide-data-grid) renders a VISIBLE `<canvas>` grid PLUS a
permanently sr-only `<table role="grid">` ACCESSIBILITY table that stays HIDDEN even
when the expander is fully open. A focused headless probe
(`/tmp/u15_expander_probe.js`, real Chrome) confirmed it directly:

```
[BEFORE click] stDataFrame.visible=false role=grid.visible=false canvasCount=0
[AFTER click]  stDataFrame.visible=true  role=grid.visible=false aria-rowcount=4 canvasCount=2
```

So the grid attribute (`aria-rowcount`) is readable, but the accessibility TABLE is
never visible — waiting for its visibility can never succeed. The U14 session avoided
this by probing the KEYED container `.st-key-provenance-release-evidence` (visible when
open) and reading `aria-rowcount` as an ATTRIBUTE; the U15 coverage dataframes are
UNKEYED, so the helper must probe the `[data-testid="stDataFrame"]` CONTAINER instead.
The expander is a DIV wrapper with no `open` attribute, so container visibility is the
reliable open signal. The PRODUCT is correct (the coverage table renders, AppTest
`test_u15_dashboard.py` reads it by column, acceptance 10/10); only the harness probe
targeted the wrong element.

## Fix (harness-only — NO product change, NO assertion weakened)
`openExpanderByTitle` now probes `exp.locator('[data-testid="stDataFrame"]').first()`
for visibility (click summary + waitFor visible on the CONTAINER). The subsequent
`aria-rowcount` assertions (3 for USA+CHN, 11 for all-10) still read the attribute via
`getAttribute` on the `[role="grid"]` table — unchanged, still authoritative. Only the
u15 session uses this helper (4 call sites), so no regression session is affected.
`node --check` OK. Full 18-session re-run follows (attempt 5).

## Lesson (recorded for reuse)
glide-data-grid's `[role="grid"]` is an sr-only ACCESSIBILITY table — ALWAYS hidden,
even inside an open expander. Never wait for its VISIBILITY; probe the visible
`[data-testid="stDataFrame"]` canvas container (or a keyed `.st-key-<key>` wrapper) for
the open state, and read `aria-rowcount`/cell text as ATTRIBUTES (readable on hidden
elements). This is the dataframe analogue of the U05 `ensureExpanderOpen` plot-probe
and the U14 keyed-container probe: assert against the element that actually becomes
visible, not the accessibility mirror.
