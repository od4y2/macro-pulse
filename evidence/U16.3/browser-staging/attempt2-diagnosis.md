# U16.3 staging browser attempt 2 — failure diagnosis (2026-12-17)

Run: `run-2026-12-16T22-12-40-013Z.log`, report `attempt2-smoke-report-FAIL.json`
(17 sessions passed, then fail-fast abort). Console: `attempt2-run.txt`,
`STAGING_BROWSER_EXIT=1`.

## Failure (real product regression, not a stale pin)

`u16-dashboard-ux`: `u16 fold: 2/4 metrics above the 900px fold (need 4)` —
row-2 metric boxes top=902/bottom=963, their date captions 971–991 vs the
900px fold at 1440×900. Attempt 1's heatmap-pin sync was correct (u05 passed
this time); the DESIGN 16px root + 28px tabular metric values + the new
status caption pushed the card block ~125px lower than U16 (bottoms 678/821).

## Live DOM budget (playwright probe at 1440×900, staging :8131)

subheader 343–376 (h34) · Economy picker 384–452 (h68) · status caption
460–481 · preamble 489–509 · text summary 517–734 · card row 1 742–894
(metric 61 + 8 gap + caption 20 + 8 + spark 20 + 8 + link 26) · row 2
902–1053. Row-2 date caption bottom 991 → need ≥91px.

## Fix (product-side; assertions never lowered)

1. Remove the unpinned `st.subheader("Headline overview")` (−42px; the
   Overview tab label already names the section).
2. Economy picker + status caption side-by-side in columns (−28px; stacks
   on mobile via the existing ≤480px rule).
3. Wrap the 2×2 grid in `st.container(key="overview-cards")`; merge each
   card's sparkline caption + source link into ONE nested horizontal row
   (EQUAL halves — a 3:2 split wrapped the long "World Bank
   NY.GDP.MKTP.KD.ZG" label and cost 25px); add-only CSS tightens ONLY
   that container's vertical rhythm to 0.25rem. Sparkline stays a
   pure-glyph caption (u16 pin); source link stays visible on the card
   face (u04 pin); date captions unchanged (exact-text pins).
4. Sparkline width 24 → 14 glyphs: measured 14px/glyph (Source Sans),
   footer column 239px at 1440 / 221px at 1366, so 14×14 = 196px fits one
   line at both targets. The pinned pure sparkline function downsamples
   deterministically (first and last positions always kept; annual cards
   have ≤11 points and are unchanged).

## Verified final geometry (live DOM probe, staging :8131, 1440×900)

Picker+status row 343–411 · preamble 419–439 · native summary 447–664 ·
card container 672–906: row 1 672–787 (h115), row 2 791–906 (h115);
row-2 metric 791–852, date captions 856–877 → **bottom 877 ≤ 900, 23px
margin**; all four metric + date-caption boxes above the fold at
scrollTop 0. Policy sparkline one line (footer h26).

## Spec alignment of the NEW u163 session (not a pinned check)

The prompt requires "all four headlines and dates inside 1440×900 without
scrolling, **no clipping** at 1366×768". B's new step (4) over-specified a
full fold at 768, which is impossible while keeping the pinned legend,
group map, tab bar and native summary (~680px above the cards). Step (4)
is aligned to the prompt: 4-card presence + no clipping + no horizontal
overflow at 1366×768. The 1440×900 fold assertions (u16 + u163 steps 1/6)
stay at full strength. Recorded in docs/decisions.md.