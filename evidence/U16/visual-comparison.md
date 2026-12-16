# U16 before / after visual comparison (1440×900 desktop + 390×844 mobile)

Rendered-browser screenshots inspected by the main agent (directive §5:
"Inspect actual rendered browser screenshots and correct visible layout
defects before accepting U16"). BEFORE = the U15 accepted tree; AFTER = the
U16 tree (same live local API + dev DB, same real observations). No
U16-introduced layout defect was found; the fold, clipping, zoom and
failure-recovery checks all pass (see browser-summary.md).

## Desktop 1440×900 — Overview first screen

| | BEFORE (U15) | AFTER (U16) |
| --- | --- | --- |
| Shot | `evidence/U15/browser/u04-overview-overview-usa.png` | `evidence/U16/browser/u16-dashboard-ux-overview-desktop-after.png` |
| Intro | 2-line verbose methodology paragraph above the cards | 1-line compact lead; full methodology moved into a collapsed "Methodology & reading guide" expander |
| Per-card technical line | `annual · vintage … · evidence … · quality ◌ ungraded` under EVERY card (4 repeated lines) | moved into ONE collapsed "Card details — frequency, vintage, evidence, quality" expander; a decorative unicode sparkline (TEXT, not a 5th Plotly figure) takes the slot |
| Metric value size | large display face | compact 1.375rem, still clearly legible; label/caption density tightened |
| Second card row | values near ~870px; dates + metadata + source BELOW the 900px fold | ALL FOUR cards AND their date/change captions above the 900px fold (measured: `u16 overview fold: 4 cards + dates above 900px`) |
| Reading guide | 3-line caption below the grid (pushes trends down) | collapsed expander (one click away, text preserved verbatim) |
| Chart-mode entry | sidebar selectbox ONLY | sidebar selectbox PLUS an obvious in-page "Chart display mode" expander above the tabs (two-way synced) |
| Native fallback | plain-text summary before the metrics | UNCHANGED — still before the metrics (U02 accessibility contract) |

Net effect: the four headline values, their periods and changes are readable
on the desktop first screen WITHOUT expanding anything; long decimals, raw
codes and repeated technical text are one click away, not removed.

## Mobile 390×844 — Overview / chart-mode entry

| | BEFORE (U15) | AFTER (U16) |
| --- | --- | --- |
| Shot | `evidence/U15/browser/u04-overview-mobile-390x844.png` | `evidence/U16/browser/u16-dashboard-ux-overview-mobile-after.png` |
| Chart-mode control | NONE in-page; only the collapsed sidebar selectbox (hard to reach on a phone) | obvious "Chart display mode" expander above the tabs; three radio options stack vertically with ≥2.25rem tap targets; default Continuous Segments |
| Horizontal overflow | none | none (`scrollWidth == innerWidth == 390`); long text/sparkline/URLs wrap (`overflow-wrap:anywhere`) |
| Native fallback | present | present (asserted on mobile) |

## Missing-rate honesty (real data, BRA)

`evidence/U16/browser/u16-dashboard-ux-overview-bra-unavailable.png`: the
Short-term policy rate card reads **Unavailable** with the explicit reason
"No observations served for this economy. The catalog covers USA only." —
never a placeholder or zero; the native summary names it too. The other three
BRA cards keep value + date + change + sparkline + source.

## What was NOT changed (preserved)

- The three U04.1 display modes (Observed Points / Continuous Segments /
  Connect All Observations) and their exact trace/bridge semantics.
- Country state, raw CSV/JSON exports, metadata, keyboard navigation.
- The four ten-year trend charts (exactly four; the sparkline added NO figure).
- The component-free native text fallback on every tab (still first).
- All frozen view-models and the pinned S03 API/schemas (0-diff).