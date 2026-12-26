#!/usr/bin/env node
/* Reproducible palette validation for MacroPulse (unit S18 governance).

Re-created in-repo on 2026-11-02: the original script referenced by
evidence/S18/palette-validation.txt was lost with the curriculum repo
state; this file re-implements the RECORDED method so every hex in
views/theme.py can be re-checked by anyone, anywhere:

  node scripts/validate_palette.js "#9d2244,#0e95a6,..." --mode light --surface "#fdfdfc"
  node scripts/validate_palette.js --chrome

Method (documented, deterministic, no dependencies):

- Color space: hex -> sRGB -> linear RGB. Lightness and chroma are
  OKLab L and C (C = sqrt(a^2 + b^2)); perceptual distances are OKLab
  DeltaE scaled x100 (Euclidean in L,a,b).
- Colorblind separation: each hex is simulated through the Machado et
  al. (2009) severity-1.0 matrices for protanopia, deuteranopia and
  tritanopia (applied in linear RGB, clamped to [0,1]), and adjacent
  pairs IN PANEL ORDER are compared by simulated DeltaE. Adjacent-only
  is the recorded pairlist: the panel renders as a sequence, and the
  worst adjacent pair is the binding constraint.
- Contrast: WCAG 2.x relative-luminance ratio against the plot surface.

Thresholds (as recorded in evidence/S18/palette-validation.txt):

- lightness band: OKLab L in [0.43, 0.77]          (else FAIL)
- chroma floor:   OKLab C >= 0.10                   (else FAIL)
- cvd separation: worst adjacent DeltaE >= 8 PASS; 6-8 WARN (legal only
  with a documented hue-independent secondary encoding); < 6 FAIL
- normal-vision floor: worst adjacent DeltaE >= 10 PASS; 7-10 WARN; < 7 FAIL
- contrast vs surface: >= 3:1 PASS; 2.5-3 WARN (relief required); < 2.5 FAIL

--chrome checks the chrome tokens of views/theme.py as text/graphic
pairs (WCAG: normal text >= 4.5:1, graphics/UI >= 3:1); decorative
hairlines (GRID/BORDER) are listed as exempt, not passed.

Exit code 0 when no FAIL (WARNs allowed but printed), 1 otherwise.
*/
"use strict";

// --- color math -----------------------------------------------------------------

function hexToLinearRgb(hex) {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex.trim());
  if (!m) throw new Error(`not a hex color: ${hex}`);
  const n = parseInt(m[1], 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((c) => {
    const s = c / 255;
    return s <= 0.04045 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  });
}

function wcagLuminance(hex) {
  const [r, g, b] = hexToLinearRgb(hex);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrastRatio(hexA, hexB) {
  const ya = wcagLuminance(hexA);
  const yb = wcagLuminance(hexB);
  const [hi, lo] = ya >= yb ? [ya, yb] : [yb, ya];
  return (hi + 0.05) / (lo + 0.05);
}

function linearRgbToOklab([r, g, b]) {
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [
    0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    1.9779478925 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
  ];
}

function oklab(hex) {
  return linearRgbToOklab(hexToLinearRgb(hex));
}

function deltaE(hexA, hexB) {
  const a = oklab(hexA);
  const b = oklab(hexB);
  return 100 * Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
}

// Machado et al. (2009) dichromacy simulation, severity 1.0, linear RGB.
const CVD_MATRICES = {
  protan: [
    [0.152286, 1.052583, -0.204868],
    [0.114503, 0.786281, 0.099216],
    [-0.003882, -0.048116, 1.051998],
  ],
  deutan: [
    [0.367322, 0.860646, -0.227968],
    [0.280085, 0.672501, 0.047413],
    [-0.01182, 0.04294, 0.968881],
  ],
  tritan: [
    [1.255528, -0.076749, -0.178779],
    [-0.078411, 0.930809, 0.147602],
    [0.004733, 0.691367, 0.3039],
  ],
};

function simulate(hex, kind) {
  const rgb = hexToLinearRgb(hex);
  const mat = CVD_MATRICES[kind];
  const out = mat.map((row) =>
    Math.min(1, Math.max(0, row[0] * rgb[0] + row[1] * rgb[1] + row[2] * rgb[2]))
  );
  // back to a hex so simulated colors go through the same DeltaE path
  const to8 = (v) => {
    const s = v <= 0.0031308 ? 12.92 * v : 1.055 * Math.pow(v, 1 / 2.4) - 0.055;
    return Math.round(Math.min(1, Math.max(0, s)) * 255);
  };
  return (
    "#" + out.map(to8).map((c) => c.toString(16).padStart(2, "0")).join("")
  );
}

function adjacentPairs(hexes) {
  const pairs = [];
  for (let i = 0; i + 1 < hexes.length; i++) pairs.push([i, i + 1]);
  return pairs;
}

function worstAdjacent(hexes, dist) {
  let worst = null;
  for (const [i, j] of adjacentPairs(hexes)) {
    const d = dist(hexes[i], hexes[j]);
    if (worst === null || d < worst.d) worst = { i, j, d };
  }
  return worst;
}

// --- checks ---------------------------------------------------------------------

const LIGHTNESS_BAND = [0.43, 0.77];
const CHROMA_FLOOR = 0.1;

function validatePalette(hexes, surface) {
  const lines = [];
  let fails = 0;
  let warns = 0;
  const row = (verdict, text) => {
    if (verdict === "FAIL") fails++;
    if (verdict === "WARN") warns++;
    lines.push(`${verdict} ${text}`);
  };

  const labs = hexes.map(oklab);
  const lmin = labs.reduce((a, l) => (l[0] < a[0] ? l : a));
  const lmax = labs.reduce((a, l) => (l[0] > a[0] ? l : a));
  const lOk = labs.every((l) => l[0] >= LIGHTNESS_BAND[0] && l[0] <= LIGHTNESS_BAND[1]);
  row(
    lOk ? "PASS" : "FAIL",
    `lightness band L ${LIGHTNESS_BAND[0]}-${LIGHTNESS_BAND[1]}: ` +
      `min ${lmin[0].toFixed(2)} (${hexes[labs.indexOf(lmin)]}) ` +
      `max ${lmax[0].toFixed(2)} (${hexes[labs.indexOf(lmax)]})`
  );

  const cmin = labs.reduce((a, l) => (Math.hypot(l[1], l[2]) < Math.hypot(a[1], a[2]) ? l : a));
  const cVal = Math.hypot(cmin[1], cmin[2]);
  row(
    cVal >= CHROMA_FLOOR ? "PASS" : "FAIL",
    `chroma floor >= ${CHROMA_FLOOR}: worst ${cVal.toFixed(2)} (${hexes[labs.indexOf(cmin)]})`
  );

  for (const kind of ["protan", "deutan", "tritan"]) {
    const sim = hexes.map((h) => simulate(h, kind));
    const w = worstAdjacent(sim, deltaE);
    const verdict = w.d >= 8 ? "PASS" : w.d >= 6 ? "WARN" : "FAIL";
    row(
      verdict,
      `cvd separation ${kind}: worst adjacent ${hexes[w.i]}<->${hexes[w.j]} ` +
        `DeltaE ${w.d.toFixed(1)}` +
        (verdict === "WARN" ? " (floor band 6-8; hue-independent relief required)" : "")
    );
  }

  const wn = worstAdjacent(hexes, deltaE);
  row(
    wn.d >= 10 ? "PASS" : wn.d >= 7 ? "WARN" : "FAIL",
    `normal-vision floor: worst adjacent ${hexes[wn.i]}<->${hexes[wn.j]} ` +
      `DeltaE ${wn.d.toFixed(1)}`
  );

  const cw = hexes
    .map((h) => ({ h, r: contrastRatio(h, surface) }))
    .reduce((a, c) => (c.r < a.r ? c : a));
  row(
    cw.r >= 3 ? "PASS" : cw.r >= 2.5 ? "WARN" : "FAIL",
    `contrast vs surface ${surface}: worst ${cw.h} ${cw.r.toFixed(2)}:1` +
      (cw.r < 3 ? " (below 3:1; relief required)" : "")
  );

  const lowContrast = hexes.filter((h) => contrastRatio(h, surface) < 3);
  if (lowContrast.length) {
    lines.push(
      `NOTE sub-3:1 hexes: ${lowContrast
        .map((h) => `${h} (${contrastRatio(h, surface).toFixed(2)})`)
        .join(", ")}`
    );
  }
  return { lines, fails, warns };
}

// Chrome tokens of views/theme.py, as (foreground, background, minimum ratio).
// WCAG 2.x: 4.5:1 normal text, 3:1 graphics and UI components.
const CHROME_PAIRS = [
  ["#17212F", "#F8FAFC", 4.5, "INK on PAGE (body text)"],
  ["#17212F", "#FFFFFF", 4.5, "INK on SURFACE (body text)"],
  ["#526174", "#F8FAFC", 4.5, "INK_SECONDARY on PAGE (captions)"],
  ["#526174", "#FFFFFF", 4.5, "INK_SECONDARY on SURFACE (captions)"],
  ["#17212F", "#EAF0FA", 4.5, "INK on SELECTED (tag/row text)"],
  ["#2457A7", "#FFFFFF", 3.0, "ACCENT on SURFACE (buttons, focus line)"],
  ["#2457A7", "#F8FAFC", 3.0, "ACCENT on PAGE (active tab)"],
  ["#1D4687", "#FFFFFF", 3.0, "ACCENT_HOVER on SURFACE"],
  ["#DCE2EA", "#FFFFFF", 1.5, "BASELINE axis on SURFACE (graphic, 1.5 exempt band)"],
];
const CHROME_EXEMPT = [
  "#E7EBF0 GRID (decorative hairline gridlines - exempt by WCAG 1.4.11)",
  "#DCE2EA BORDER (decorative chrome hairline - exempt)",
];

function validateChrome() {
  const lines = [];
  let fails = 0;
  let warns = 0;
  for (const [fg, bg, min, label] of CHROME_PAIRS) {
    const r = contrastRatio(fg, bg);
    const verdict = r >= min ? "PASS" : r >= min * 0.9 ? "WARN" : "FAIL";
    if (verdict === "FAIL") fails++;
    if (verdict === "WARN") warns++;
    lines.push(
      `${verdict} chrome ${label}: ${r.toFixed(2)}:1 (needs ${min}:1)`
    );
  }
  for (const note of CHROME_EXEMPT) lines.push(`EXEMPT ${note}`);
  return { lines, fails, warns };
}

// --- CLI --------------------------------------------------------------------------

function main(argv) {
  if (argv.includes("--chrome")) {
    const { lines, fails, warns } = validateChrome();
    console.log("chrome tokens (views/theme.py), WCAG contrast");
    lines.forEach((l) => console.log(l));
    console.log(`verdict: ${fails ? "FAIL" : "PASS"} (${warns} WARN)`);
    process.exit(fails ? 1 : 0);
  }
  const surfaceIdx = argv.indexOf("--surface");
  const surface = surfaceIdx >= 0 ? argv[surfaceIdx + 1] : "#fdfdfc";
  const modeIdx = argv.indexOf("--mode");
  const mode = modeIdx >= 0 ? argv[modeIdx + 1] : "light";
  const hexArg = argv.find((a) => a.startsWith("#") || a.includes(",#"));
  if (!hexArg) {
    console.error(
      'usage: validate_palette.js "#hex,#hex,..." [--mode light] [--surface "#fdfdfc"] | --chrome'
    );
    process.exit(2);
  }
  const hexes = hexArg.split(",").map((s) => s.trim().toLowerCase());
  const { lines, fails, warns } = validatePalette(hexes, surface.toLowerCase());
  console.log(`palette: ${hexes.length} hexes, mode ${mode}, surface ${surface}`);
  console.log(hexes.join(" "));
  lines.forEach((l) => console.log(l));
  console.log(`verdict: ${fails ? "FAIL" : "PASS"} (${warns} WARN)`);
  process.exit(fails ? 1 : 0);
}

if (require.main === module) main(process.argv.slice(2));

module.exports = {
  contrastRatio,
  deltaE,
  oklab,
  simulate,
  validatePalette,
  validateChrome,
};
