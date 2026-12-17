# U16.4-fix01 diagnosis — cloud stale-wheel (forward correction)

## Trigger (post-push read-only cloud probe, evidence/U16.4-fix01/cloud-probe-before.json)
After pushing U16.4 (a61181b), a read-only no-capture probe of the authorized test app
https://macro-pulse-hl-test.streamlit.app/ (iframe-aware) found the app HEALTHY
(appReady true, httpStatus 200, pageErrors 0, a 6-trace comparison line rendered) but
serving the STALE U16.3 layout:
  legend.orientation = null   (U16.4 sets "h")
  layout.margin.b    = 40     (U16.4 sets 76)
  layout.height      = 450    (U16.4 sets CHART_HEIGHT 420)
  layout.autosize    = null   (U16.4 sets True)
Sentinel head c9af6b543047 (Neon production read-only identity; owner DATABASE_URL switch
still PAUSED — unchanged by this unit). Console resource noise (ERR_CONNECTION_CLOSED/403/404)
with pageErrors 0 and a rendered chart = healthy app, not a crash.

## Root cause
U16.4 MODIFIES runtime-imported package modules views/theme.py + views/charts.py (and adds
the test-only pure views/chart_spec.py) but left the package version at 0.1.2. requirements.txt
installs `.` (builds the wheel from pyproject). Streamlit Community Cloud caches the built
wheel keyed on version — the U16.2-fix01 incident empirically proved a package change without
a version bump does NOT reach the cached cloud wheel. So the cloud kept the U16.3 (0.1.2)
theme/charts: a silent visual regression on the public test app, exactly the cloud analog of
the local stale-sys.modules FAIL diagnosed during U16.4.

## Correction (forward; U16.4 tag a61181b PRESERVED, never moved)
Bump version 0.1.2 -> 0.1.3 in pyproject.toml + src/macropulse/__init__.py and add a
requirements.txt cache-bust comment (the documented fix01/U16.3 guard). No runtime import of
chart_spec exists (test-only), so NO import guard is needed — the bump alone ships the modified
modules. Packaging verified independently by building macropulse-0.1.3 wheel and confirming
chart_spec.py + modified theme.py (orientation h, b76) + charts.py + features + db_sentinel are
included (wheel-proof.txt). NO assertion lowered; NO logic change; NO schema/API/data change.

## Gates (fix01 final tree)
Full pytest re-run (executable __init__ changed); ruff check+format on __init__.py; CLI smoke
ok/database; version consistency 0.1.3; both apps restarted env-only (local pid 22208 :8130,
staging pid 22210 :8131, staging env preserved); staging+local browser re-run zero captures;
post-push cloud RE-probe must show orientation h / b76 / height420 / autosize true (fresh wheel).
