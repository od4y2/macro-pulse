"""Source-verified BIS policy-rate definitions (unit U15, view layer).

A per-country registry for the ``policy_rate_international`` pilot (BIS
WS_CBPOL, monthly M) plus PURE helpers for the dashboard: coverage rows,
convention distinction and definition notes. No streamlit/plotly, no I/O,
no clock reads - everything is a deterministic function of the registry
and the served observation records, like the rest of the view layer.

Provenance (how every value was verified):
- scripts/u15_bis_probe.py fetched, metadata FIRST (dataflow -> DSD ->
  codelist -> serieskeysonly coverage), the live MONTHLY series for all 10
  panel economies plus euro-area XM on 2026-12-16 (keyless, read-only).
- ``bis_attributes`` holds the VERBATIM public BIS series attributes
  (TITLE / COMPILATION / SOURCE_REF / UNIT_MEASURE / TIME_FORMAT /
  SUPP_INFO_BREAKS / DECIMALS) exactly as served - including the leading
  space in TITLE and the 'oank rate' [sic] typo in India's COMPILATION.
- The curated fields (instrument / target_or_effective / central_bank /
  breaks / source / jurisdiction) are TRANSCRIBED from those attributes;
  each entry's ``provenance`` string documents which attribute backs which
  field. Nothing is guessed; ``validate_rate_definitions()`` re-checks the
  convention against the verbatim TITLE.
- Evidence: evidence/U15/rates-definitions.md + rates-coverage.csv.

Key verified findings (never paper over them):
- ALL 10 panel TITLEs say "End of period" -> convention end_of_period for
  every economy. monthly_average stays in the closed vocabulary so a future
  definition change can never be silently mixed with month-end.
- DEU: the national DE series is DISCONTINUED at 1998-12 (verbatim
  COMPILATION: "From 1 Jan 1999 onwards: the series is discontinued as
  Germany joined the euro area"). The applicable jurisdiction from 1999-01
  is the EURO AREA (ECB, BIS XM series - EURO_AREA_DEFINITION below). The
  Bundesbank definition is NEVER spliced with the ECB rate; the DEU data
  line serves DE only and records the 1999+ gap honestly.
- USA: BIS is the Fed TARGET-range mid-point (since 1985-12-19), NOT the
  FRED FEDFUNDS effective rate (MacroPulse ``policy_rate``) - never
  interchangeable.
- UNIT_MEASURE/TIME_FORMAT attributes are empty in every response; values
  are percent per annum (catalog unit, corroborated by COMPILATION wording
  such as Japan's "around 1.25 percent"). DECIMALS id=4.
- Snapshot semantics: vintage = retrieval date; release_time is the frozen
  pipeline's documented retrieval proxy, NOT a claimed official release.
"""

from __future__ import annotations

from macropulse.scope import COUNTRIES

# Closed convention vocabulary. end_of_period (month-end) and monthly_average
# are DIFFERENT conventions and must never be treated as one measure.
CONVENTIONS: tuple[str, ...] = ("end_of_period", "monthly_average", "unclassified")

# Fields every registry entry must carry (the U15 acceptance definition set).
REQUIRED_FIELDS: tuple[str, ...] = (
    "instrument",
    "target_or_effective",
    "convention",
    "central_bank",
    "breaks",
    "source",
    "jurisdiction",
    "native_frequency",
    "ref_area",
)

_PANEL_ORDER: tuple[str, ...] = tuple(c.iso3 for c in COUNTRIES)
_PANEL_NAMES: dict[str, str] = {c.iso3: c.name for c in COUNTRIES}

# Static dashboard notes (verified findings; presentation may quote them).
PILOT_NOTES: tuple[str, ...] = (
    (
        "BIS WS_CBPOL collects each economy's national policy instrument: "
        "instruments, target-vs-effective and definition breaks differ by "
        "economy; cross-country comparisons are descriptive, not rankings."
    ),
    (
        "Every panel economy's monthly series is end-of-period (month-end) per "
        "its BIS TITLE; a monthly-average series would be a DIFFERENT convention "
        "and is never silently mixed with month-end values."
    ),
    (
        "Germany's national BIS series ends 1998-12 (euro adoption); from 1999 "
        "the applicable jurisdiction is the euro area (ECB). The two definitions "
        "are never spliced."
    ),
    (
        "BIS US is the Federal Reserve target-range mid-point, not the FEDFUNDS "
        "effective rate used by MacroPulse policy_rate; never interchangeable."
    ),
    (
        "Source: BIS WS_CBPOL 'Central bank policy rates' (cite BIS when "
        "reproduced; no implied BIS endorsement). Vintage = retrieval date "
        "(snapshot); release_time is a retrieval proxy, not an official release."
    ),
)

RATE_DEFINITIONS: dict[str, dict] = {
    "USA": {
        "instrument": "Mid-point of the Federal Reserve target rate (from 1985-12-19); US Fed Funds effective rate (1954-07-01 to 1985-12-18)",
        "target_or_effective": "mixed (target since 1985-12-19; effective before)",
        "central_bank": "US Federal Reserve System",
        "breaks": "1985-12-19 definition change: effective Fed Funds rate -> target range mid-point (COMPILATION). NOT the FRED FEDFUNDS effective rate",
        "source": "BIS WS_CBPOL M; SOURCE_REF: US Federal Reserve System",
        "jurisdiction": "United States",
        "convention": "end_of_period",
        "native_frequency": "M",
        "available_frequencies": ("D", "M"),
        "ref_area": "US",
        "source_verified": True,
        "gap_reason": "",
        "source_coverage": {
            "first_period": "1954-07",
            "last_period": "2026-11",
            "n_obs": 869,
            "n_missing": 0,
            "as_of": "2026-12-16",
        },
        "bis_attributes": {
            "TITLE": " Central bank policy rates - United States - Monthly - End of period",
            "COMPILATION": "From 19 Dec 1985 onwards: mid-point of the Federal Reserve target rate; from 1 Jul 1954 to 18 Dec 1985: US Fed Funds effective rate.",
            "SOURCE_REF": "US Federal Reserve System",
            "UNIT_MEASURE": "",
            "TIME_FORMAT": "",
            "SUPP_INFO_BREAKS": "",
            "DECIMALS_ID": "4",
            "DECIMALS_NAME": "Four",
        },
        "provenance": "instrument/target_or_effective/breaks transcribed from COMPILATION; convention from TITLE ('End of period'); central_bank/source from SOURCE_REF; jurisdiction from COMPILATION; coverage from the live M series fetched 2026-12-16 (scripts/u15_bis_probe.py; evidence/U15/rates-definitions.md)",
    },
    "CHN": {
        "instrument": "Loan Prime Rate (1 year) (from 2019-08-20); official lending rate (1 year) (1996-01-01 to 2019-08-19)",
        "target_or_effective": "not stated by BIS (official lending rate, then LPR loan benchmark; COMPILATION uses neither 'target' nor 'effective')",
        "central_bank": "People's Bank of China",
        "breaks": "2019-08-20 instrument change: official 1-year lending rate -> 1-year Loan Prime Rate (COMPILATION)",
        "source": "BIS WS_CBPOL M; SOURCE_REF: People's Bank of China",
        "jurisdiction": "China",
        "convention": "end_of_period",
        "native_frequency": "M",
        "available_frequencies": ("D", "M"),
        "ref_area": "CN",
        "source_verified": True,
        "gap_reason": "",
        "source_coverage": {
            "first_period": "1996-01",
            "last_period": "2026-11",
            "n_obs": 371,
            "n_missing": 0,
            "as_of": "2026-12-16",
        },
        "bis_attributes": {
            "TITLE": " Central bank policy rates - China - Monthly - End of period",
            "COMPILATION": "From 20 Aug 2019 onwards: Loan Prime Rate  (1 year): from 1 Jan 1996 till 19 Aug 2019: Official lending rate (1 year).",
            "SOURCE_REF": "People's Bank of China",
            "UNIT_MEASURE": "",
            "TIME_FORMAT": "",
            "SUPP_INFO_BREAKS": "",
            "DECIMALS_ID": "4",
            "DECIMALS_NAME": "Four",
        },
        "provenance": "instrument/target_or_effective/breaks transcribed from COMPILATION; convention from TITLE ('End of period'); central_bank/source from SOURCE_REF; jurisdiction from COMPILATION; coverage from the live M series fetched 2026-12-16 (scripts/u15_bis_probe.py; evidence/U15/rates-definitions.md)",
    },
    "JPN": {
        "instrument": "BOJ operating guideline for the uncollateralized overnight call rate (current: around 1.25% from 2026-09-24); 2016-09-21 to 2024-03-20 short-term policy rate -0.1% plus 10-year JGB yield target around 0%; 2013-04-04 to 2016-09-20 'no policy rate' per COMPILATION; earlier segments verbatim in COMPILATION",
        "target_or_effective": "target (BOJ 'encourages' the overnight call rate to remain around the guideline level)",
        "central_bank": "Bank of Japan",
        "breaks": "Multiple guideline changes in COMPILATION (2008, 2010, 2013 'no policy rate', 2016 negative rate + YCC, 2024 exit, 2025-2026 hikes); SUPP_INFO_BREAKS links BOJ decision documents. The 2024-03-21 segment end '31 July' has no year in the BIS text",
        "source": "BIS WS_CBPOL M; SOURCE_REF: Bank of Japan",
        "jurisdiction": "Japan",
        "convention": "end_of_period",
        "native_frequency": "M",
        "available_frequencies": ("D", "M"),
        "ref_area": "JP",
        "source_verified": True,
        "gap_reason": "",
        "source_coverage": {
            "first_period": "1946-01",
            "last_period": "2026-11",
            "n_obs": 855,
            "n_missing": 0,
            "as_of": "2026-12-16",
        },
        "bis_attributes": {
            "TITLE": " Central bank policy rates - Japan - Monthly - End of period",
            "COMPILATION": "From 24 Sep 2026: the BOJ encourages the uncollateralized overnight call rate to remain at around 1.25 percent; From 17 Jun 2026 to 23 Sep 2026: the BOJ encourages the uncollateralized overnight call rate to remain at around 1.00 percent; From 22 Dec 2025 to 16 Jun 2026: the BOJ encourages the uncollateralized overnight call rate to remain at around 0.75 percent; From 27 Jan 2025 to 21 Dec 2025: the BOJ encourages the uncollateralized overnight call rate to remain at around 0.50 percent; From 1 Aug 2024 to 26 Jan 2025: the BOJ encouraged the UOCR to remain at around 0.25% ; From 21 Mar 2024 to 31 July: the BOJ encouraged the UOCR to remain at around 0 to 0.1 %; from 21 Sep 2016 to 20 Mar 2024: the BOJ set the guideline for market operations which specifies a short-term policy interest rate at minus 0.1% and a target level of 10-year JGB yields at around 0%. Short-term policy interest rate; from 4 Apr 2013 to 20 Sep 2016: no policy rate; from 5 Oct 2010 to 3 Apr 2013: the BOJ encouraged the UOCR to remain at around 0 to 0.1%; from 19 Dec 2008 to 4 Oct 2010: the BOJ encouraged the UOCR to remain at around 0. %; from 31 Oct 2008 to 18 Dec 2008: the BOJ encouraged the UOCR to remain at around 0.3%; before 30 Oct 2008, refer to https://data.bis.org/topics/CBPOL",
            "SOURCE_REF": "Bank of Japan",
            "UNIT_MEASURE": "",
            "TIME_FORMAT": "",
            "SUPP_INFO_BREAKS": "For details see: http://www.bis.org/statistics/cbpol/cbpol_doc.pdf  ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_1998/k980909c.htm ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_1999/k990212c.htm ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2000/k000811.htm ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2001/k010228a.htm ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2006/k060309.htm ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2006/k060714.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2007/k070221.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2008/k081031.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2008/k081219.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2010/k101005.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2016/k160921a.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2024/k240319a.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2024/mpr240731c.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2025/mpr250124a.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2025/k251219a.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2026/k260616a.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2026/k260918a.pdf",
            "DECIMALS_ID": "4",
            "DECIMALS_NAME": "Four",
        },
        "provenance": "instrument/target_or_effective/breaks transcribed from COMPILATION and SUPP_INFO_BREAKS; convention from TITLE ('End of period'); central_bank/source from SOURCE_REF; jurisdiction from COMPILATION; coverage from the live M series fetched 2026-12-16 (scripts/u15_bis_probe.py; evidence/U15/rates-definitions.md)",
    },
    "DEU": {
        "instrument": "Bundesbank discount rate (prior to 1979); Lombard rate (1979-01-01 to 1984-12-31); repo rate (1985-01-01 to 1998-12-31); series DISCONTINUED from 1999-01-01 (euro adoption). Post-1999 applicable rate: ECB euro-area series (BIS XM) - MRO fixed rate (1999-01-05 to 2000-06-27), MRO minimum bid rate (2000-06-28 to 2008-10-14), MRO fixed rate (2008-10-15 to 2024-09-17), deposit facility rate fixed rate (from 2024-09-18)",
        "target_or_effective": "official (Bundesbank discount/Lombard/repo rates)",
        "central_bank": "Deutsche Bundesbank (to 1998-12); European Central Bank (euro area, from 1999-01)",
        "breaks": "1999-01-01 euro adoption: DE series discontinued (verbatim COMPILATION); 1979 discount -> Lombard; 1985 Lombard -> repo; SUPP_INFO_BREAKS: shifting relevance of discount/Lombard/repo operations. Bundesbank and ECB definitions are NEVER spliced",
        "source": "BIS WS_CBPOL M DE; SOURCE_REF: Deutsche Bundesbank, Bank for International Settlements; XM SOURCE_REF: European Central Bank",
        "jurisdiction": "Germany (Bundesbank) to 1998-12; euro area (ECB) from 1999-01",
        "convention": "end_of_period",
        "native_frequency": "M",
        "available_frequencies": ("D", "M"),
        "ref_area": "DE",
        "source_verified": True,
        "gap_reason": "DE national series ends 1998-12 (discontinued at euro adoption); no DE observations 1999-01+. Post-1999 jurisdiction is the ECB euro-area series (XM) - documented, never spliced into DE",
        "source_coverage": {
            "first_period": "1948-07",
            "last_period": "1998-12",
            "n_obs": 606,
            "n_missing": 0,
            "as_of": "2026-12-16",
        },
        "bis_attributes": {
            "TITLE": " Central bank policy rates - Germany - Monthly - End of period",
            "COMPILATION": "From 1 Jan 1999 onwards: the series is discontinued as Germany joined the euro area; from 1 Jan 1985 to 31 Dec 1998: repo rate; from 1 Jan 1979 to 31 Dec 1984: Lombard rate; prior to 31 Dec 1978: discount rate.",
            "SOURCE_REF": "Deutsche Bundesbank, Bank for International Settlements",
            "UNIT_MEASURE": "",
            "TIME_FORMAT": "",
            "SUPP_INFO_BREAKS": "Until the end of 1998, the refinancing policy of the Deutsche Bundesbank was essentially based on discount and marginal lending (Lombard) operations as well as on open market operations in the form of repurchase (repo) transactions. Because of changes overtime in the relevance of these types of credit for steering money market rates, the series features several policy rates across time.",
            "DECIMALS_ID": "4",
            "DECIMALS_NAME": "Four",
        },
        "provenance": "instrument/target_or_effective/breaks transcribed from COMPILATION and SUPP_INFO_BREAKS; convention from TITLE ('End of period'); central_bank/source from SOURCE_REF; jurisdiction from COMPILATION; coverage from the live M series fetched 2026-12-16 (scripts/u15_bis_probe.py; evidence/U15/rates-definitions.md); post-1999 jurisdiction from the XM COMPILATION (ECB), never spliced",
    },
    "GBR": {
        "instrument": "Official bank rate (from 2006-08-03); repo rate (1997-05-06 to 2006-08-02); minimum Bank of England Band 1 dealing rate (1981-08-20 to 1997-05-05); minimum lending rate (1972-10-16 to 1981-08-19); bank rate (1946-01-01 to 1972-10-15)",
        "target_or_effective": "official (official bank rate since 2006-08-03)",
        "central_bank": "Bank of England",
        "breaks": "Instrument changes per COMPILATION: 1972-10-16, 1981-08-20, 1997-05-06, 2006-08-03",
        "source": "BIS WS_CBPOL M; SOURCE_REF: Bank of England",
        "jurisdiction": "United Kingdom",
        "convention": "end_of_period",
        "native_frequency": "M",
        "available_frequencies": ("D", "M"),
        "ref_area": "GB",
        "source_verified": True,
        "gap_reason": "",
        "source_coverage": {
            "first_period": "1946-01",
            "last_period": "2026-11",
            "n_obs": 971,
            "n_missing": 0,
            "as_of": "2026-12-16",
        },
        "bis_attributes": {
            "TITLE": " Central bank policy rates - United Kingdom - Monthly - End of period",
            "COMPILATION": "From 3 Aug 2006 onwards: official bank rate; from 6 May 1997 to 2 Aug 2006: repo rate; from 20 Aug 1981 to 5 May 1997: minimum Bank of England Band 1 dealing rate; from 16 Oct 1972 to 19 Aug 1981: minimum lending rate; from 1 Jan 1946 to 15 Oct 1972: bank rate.",
            "SOURCE_REF": "Bank of England",
            "UNIT_MEASURE": "",
            "TIME_FORMAT": "",
            "SUPP_INFO_BREAKS": "",
            "DECIMALS_ID": "4",
            "DECIMALS_NAME": "Four",
        },
        "provenance": "instrument/target_or_effective/breaks transcribed from COMPILATION; convention from TITLE ('End of period'); central_bank/source from SOURCE_REF; jurisdiction from COMPILATION; coverage from the live M series fetched 2026-12-16 (scripts/u15_bis_probe.py; evidence/U15/rates-definitions.md)",
    },
    "IND": {
        "instrument": "Official repo overnight rate (from 2001-04-03); 'oank rate' [sic - verbatim BIS text] (1946-01-01 to 2001-04-02)",
        "target_or_effective": "official (official repo overnight rate since 2001-04-03)",
        "central_bank": "Reserve Bank of India",
        "breaks": "SUPP_INFO_BREAKS: RBI had no single policy rate prior to 2001; official policy rate only from 2001-04-03 (COMPILATION)",
        "source": "BIS WS_CBPOL M; SOURCE_REF: Reserve Bank of India",
        "jurisdiction": "India",
        "convention": "end_of_period",
        "native_frequency": "M",
        "available_frequencies": ("D", "M"),
        "ref_area": "IN",
        "source_verified": True,
        "gap_reason": "Series ends 2026-09 at probe time (2026-10/11 not yet published); pre-2001 segment is not a single official policy rate (BIS breaks note)",
        "source_coverage": {
            "first_period": "1946-01",
            "last_period": "2026-09",
            "n_obs": 969,
            "n_missing": 0,
            "as_of": "2026-12-16",
        },
        "bis_attributes": {
            "TITLE": " Central bank policy rates - India - Monthly - End of period",
            "COMPILATION": "From 3 Apr 2001 onwards: official repo overnight rate; from 1 Jan 1946 to 2 Apr 2001: oank rate.",
            "SOURCE_REF": "Reserve Bank of India",
            "UNIT_MEASURE": "",
            "TIME_FORMAT": "",
            "SUPP_INFO_BREAKS": "This rate can be considered the official policy rate as from 2001. The Reserve Bank of India (RBI) did not have a single policy rate prior to 2001. ",
            "DECIMALS_ID": "4",
            "DECIMALS_NAME": "Four",
        },
        "provenance": "instrument/target_or_effective/breaks transcribed from COMPILATION and SUPP_INFO_BREAKS; convention from TITLE ('End of period'); central_bank/source from SOURCE_REF; jurisdiction from COMPILATION; coverage from the live M series fetched 2026-12-16 (scripts/u15_bis_probe.py; evidence/U15/rates-definitions.md)",
    },
    "BRA": {
        "instrument": "Central Bank target for the SELIC overnight money-market rate (from 1999-03-05); official rediscount rate (1996-07-01 to 1999-03-04); official market intervention rate, representative rate (1986-06-04 to 1996-06-30)",
        "target_or_effective": "target (SELIC target since 1999-03-05)",
        "central_bank": "Central Bank of Brazil",
        "breaks": "SUPP_INFO_BREAKS: TBC (basic interest rate) 1996-07 to 1999-03-04; SELIC TARGET from 1999-03-05; earlier intervention-rate segment. COMPILATION boundaries 1996-07-01 and 1999-03-05",
        "source": "BIS WS_CBPOL M; SOURCE_REF: Central Bank of Brazil",
        "jurisdiction": "Brazil",
        "convention": "end_of_period",
        "native_frequency": "M",
        "available_frequencies": ("D", "M"),
        "ref_area": "BR",
        "source_verified": True,
        "gap_reason": "",
        "source_coverage": {
            "first_period": "1986-06",
            "last_period": "2026-11",
            "n_obs": 486,
            "n_missing": 0,
            "as_of": "2026-12-16",
        },
        "bis_attributes": {
            "TITLE": " Central bank policy rates - Brazil - Monthly - End of period",
            "COMPILATION": "From 5 Mar 1999 onwards Central Bank target, money market (SELIC) overnight rate; from 1 Jul 1996 to 4 Mar 1999: Central Bank official rediscount rate; from 4 Jun 1986 to 30 Jun 1996: official market intervention rate, representative rate.",
            "SOURCE_REF": "Central Bank of Brazil",
            "UNIT_MEASURE": "",
            "TIME_FORMAT": "",
            "SUPP_INFO_BREAKS": "This rate can be considered the official policy rate as from 5 Mar 1999. From Jul 1996 to 4 Mar 1999, the TBC rate (basic interest rate) was used; from Mar 1999 onwards, the TARGET for the SELIC rate was used, which defines a threshold for the open market operations. The SELIC rate is a daily interest rate for overnight interbank loans collateralised by government bonds (overnight federal funds) registered and traded at the SELIC (Sistema Especial de Liquidação e Custódia - Special System for Settlement and Custody).",
            "DECIMALS_ID": "4",
            "DECIMALS_NAME": "Four",
        },
        "provenance": "instrument/target_or_effective/breaks transcribed from COMPILATION and SUPP_INFO_BREAKS; convention from TITLE ('End of period'); central_bank/source from SOURCE_REF; jurisdiction from COMPILATION; coverage from the live M series fetched 2026-12-16 (scripts/u15_bis_probe.py; evidence/U15/rates-definitions.md)",
    },
    "KOR": {
        "instrument": "Bank of Korea base rate (from 2008-03-07); target overnight call rate (base rate) (1999-05-06 to 2008-03-06)",
        "target_or_effective": "target (base rate; overnight call target to 2008-03-06)",
        "central_bank": "Bank of Korea",
        "breaks": "SUPP_INFO_BREAKS: base rate instrument changed from overnight call rate to 7-day repurchase agreements rate since Feb 2008; COMPILATION boundary 2008-03-07",
        "source": "BIS WS_CBPOL M; SOURCE_REF: Bank of Korea",
        "jurisdiction": "South Korea (BIS codelist name: Korea)",
        "convention": "end_of_period",
        "native_frequency": "M",
        "available_frequencies": ("D", "M"),
        "ref_area": "KR",
        "source_verified": True,
        "gap_reason": "",
        "source_coverage": {
            "first_period": "1999-05",
            "last_period": "2026-11",
            "n_obs": 331,
            "n_missing": 0,
            "as_of": "2026-12-16",
        },
        "bis_attributes": {
            "TITLE": " Central bank policy rates - Korea - Monthly - End of period",
            "COMPILATION": "From 7 Mar 2008 onwards: Bank of Korea base rate; from 6 May 1999 to 6 Mar 2008: target overnight call rate(base rate). ",
            "SOURCE_REF": "Bank of Korea",
            "UNIT_MEASURE": "",
            "TIME_FORMAT": "",
            "SUPP_INFO_BREAKS": "The Bank of Korea base rate has been changed from the overnight call rate to 7 day repurchase agreements rate since Feb 2008.",
            "DECIMALS_ID": "4",
            "DECIMALS_NAME": "Four",
        },
        "provenance": "instrument/target_or_effective/breaks transcribed from COMPILATION and SUPP_INFO_BREAKS; convention from TITLE ('End of period'); central_bank/source from SOURCE_REF; jurisdiction from COMPILATION; coverage from the live M series fetched 2026-12-16 (scripts/u15_bis_probe.py; evidence/U15/rates-definitions.md)",
    },
    "ZAF": {
        "instrument": "Official repo rate",
        "target_or_effective": "official (official repo rate)",
        "central_bank": "South African Reserve Bank",
        "breaks": "None stated in COMPILATION/SUPP_INFO_BREAKS",
        "source": "BIS WS_CBPOL M; SOURCE_REF: South African Reserve Bank",
        "jurisdiction": "South Africa",
        "convention": "end_of_period",
        "native_frequency": "M",
        "available_frequencies": ("D", "M"),
        "ref_area": "ZA",
        "source_verified": True,
        "gap_reason": "",
        "source_coverage": {
            "first_period": "1980-12",
            "last_period": "2026-11",
            "n_obs": 552,
            "n_missing": 0,
            "as_of": "2026-12-16",
        },
        "bis_attributes": {
            "TITLE": " Central bank policy rates - South Africa - Monthly - End of period",
            "COMPILATION": "Official repo rate.",
            "SOURCE_REF": "South African Reserve Bank",
            "UNIT_MEASURE": "",
            "TIME_FORMAT": "",
            "SUPP_INFO_BREAKS": "",
            "DECIMALS_ID": "4",
            "DECIMALS_NAME": "Four",
        },
        "provenance": "instrument/target_or_effective/breaks transcribed from COMPILATION; convention from TITLE ('End of period'); central_bank/source from SOURCE_REF; jurisdiction from COMPILATION; coverage from the live M series fetched 2026-12-16 (scripts/u15_bis_probe.py; evidence/U15/rates-definitions.md)",
    },
    "MEX": {
        "instrument": "Central Bank target, money-market overnight rate (from 2008-01-21); bank funding rate (1998-11-03 to 2008-01-20)",
        "target_or_effective": "target (overnight money-market target since 2008-01-21)",
        "central_bank": "Bank of Mexico",
        "breaks": "SUPP_INFO_BREAKS: bank funding rate to 2008-01-20; central bank target rate (official policy rate) from 2008-01-21",
        "source": "BIS WS_CBPOL M; SOURCE_REF: Bank of Mexico",
        "jurisdiction": "Mexico",
        "convention": "end_of_period",
        "native_frequency": "M",
        "available_frequencies": ("D", "M"),
        "ref_area": "MX",
        "source_verified": True,
        "gap_reason": "",
        "source_coverage": {
            "first_period": "1998-11",
            "last_period": "2026-11",
            "n_obs": 337,
            "n_missing": 0,
            "as_of": "2026-12-16",
        },
        "bis_attributes": {
            "TITLE": " Central bank policy rates - Mexico - Monthly - End of period",
            "COMPILATION": "From 21 Jan 2008 onwards: Central Bank target, money-market overnight rate; from 3 Nov 1998 to 20 Jan 2008: bank funding rate.",
            "SOURCE_REF": "Bank of Mexico",
            "UNIT_MEASURE": "",
            "TIME_FORMAT": "",
            "SUPP_INFO_BREAKS": "As from 21 Jan 2008, the central bank target rate is used, which can be considered the official policy rate. From 3 Nov 1998 until 20 Jan 2008: the bank funding rate. ",
            "DECIMALS_ID": "4",
            "DECIMALS_NAME": "Four",
        },
        "provenance": "instrument/target_or_effective/breaks transcribed from COMPILATION and SUPP_INFO_BREAKS; convention from TITLE ('End of period'); central_bank/source from SOURCE_REF; jurisdiction from COMPILATION; coverage from the live M series fetched 2026-12-16 (scripts/u15_bis_probe.py; evidence/U15/rates-definitions.md)",
    },
}

EURO_AREA_DEFINITION: dict = {
    "instrument": "ECB official central bank steering rate: deposit facility rate, fixed rate (from 2024-09-18); main refinancing operations fixed rate (2008-10-15 to 2024-09-17); MRO minimum bid rate (2000-06-28 to 2008-10-14); MRO fixed rate (1999-01-05 to 2000-06-27)",
    "target_or_effective": "official (fixed-rate tender / steering rate)",
    "central_bank": "European Central Bank",
    "breaks": "Steering-rate changes per COMPILATION: 2000-06-28 (fixed -> minimum bid), 2008-10-15 (minimum bid -> fixed), 2024-09-18 (MRO -> deposit facility)",
    "source": "BIS WS_CBPOL M XM; SOURCE_REF: European Central Bank",
    "jurisdiction": "Euro area (applicable to Germany from 1999-01)",
    "convention": "end_of_period",
    "native_frequency": "M",
    "available_frequencies": ("D", "M"),
    "ref_area": "XM",
    "source_verified": True,
    "source_coverage": {
        "first_period": "1999-01",
        "last_period": "2026-11",
        "n_obs": 335,
        "n_missing": 0,
        "as_of": "2026-12-16",
    },
    "bis_attributes": {
        "TITLE": " Central bank policy rates - Euro area - Monthly - End of period",
        "COMPILATION": "From 18 Sep 2024 onwards: official central bank steering rate is the deposit facility rate, fixed rate; from 15 Oct 2008 to 17 Sep 2024: official central bank liquidity providing, main refinancing operations, fixed rate; from 28 Jun 2000 to 14 Oct 2008: official central bank liquidity providing, main refinancing operations, minimum bid rate; from 5 Jan 1999 to 27 Jun 2000: official central bank liquidity providing, main refinancing operations, fixed rate.",
        "SOURCE_REF": "European Central Bank",
        "UNIT_MEASURE": "",
        "TIME_FORMAT": "",
        "SUPP_INFO_BREAKS": "",
        "DECIMALS_ID": "4",
        "DECIMALS_NAME": "Four",
    },
    "provenance": "transcribed from the live XM series attributes fetched 2026-12-16 (COMPILATION/TITLE/SOURCE_REF); the applicable jurisdiction for Germany from 1999-01",
}


def _complete(d: dict | None) -> bool:
    """A definition is COMPLETE iff source-verified with all required fields."""
    if not d or d.get("source_verified") is not True:
        return False
    return all(isinstance(d.get(f), str) and d.get(f).strip() for f in REQUIRED_FIELDS)


def source_verified_countries() -> tuple[str, ...]:
    """Panel-order ISO3s with a complete, source-verified definition."""
    return tuple(iso3 for iso3 in _PANEL_ORDER if _complete(RATE_DEFINITIONS.get(iso3)))


def convention_label(convention: str) -> str:
    """Human label for a time convention; unknown stays explicit, never guessed."""
    if convention == "end_of_period":
        return "Month-end (end of period)"
    if convention == "monthly_average":
        return "Monthly average"
    return "Convention not stated by BIS (unclassified)"


def convention_groups(
    country_order: list[str], definitions: dict | None = None
) -> dict[str, list[str]]:
    """Group the selected economies by time convention (panel order kept).

    Economies without a registry definition land in an explicit "unverified"
    group - never silently dropped, never assumed to share a convention.
    ``definitions`` is injectable for tests; defaults to RATE_DEFINITIONS.
    """
    defs = RATE_DEFINITIONS if definitions is None else definitions
    groups: dict[str, list[str]] = {}
    for iso3 in country_order:
        d = defs.get(iso3)
        convention = d["convention"] if d else "unverified"
        groups.setdefault(convention, []).append(iso3)
    return groups


def convention_warning(
    country_order: list[str], definitions: dict | None = None
) -> str | None:
    """None when one established convention covers the selection; otherwise
    an explicit warning naming each convention group.

    Month-end and monthly-average are NEVER the same convention: a mixed
    selection must surface the distinction, and an unestablished convention
    must surface as unverified - silence is only allowed when every selected
    economy shares one stated convention.
    """
    groups = convention_groups(country_order, definitions)
    if not groups:
        return None
    if len(groups) == 1:
        only = next(iter(groups))
        if only in ("unclassified", "unverified"):
            return (
                "The time convention is not established for "
                f"{', '.join(groups[only])}; month-end and monthly-average rates "
                "must never be assumed identical."
            )
        return None
    parts = [
        f"{convention_label(c)} [{c}]: {', '.join(iso3s)}"
        for c, iso3s in sorted(groups.items())
    ]
    return (
        "Selected economies use DIFFERENT time conventions - "
        + "; ".join(parts)
        + ". Month-end (end_of_period) and monthly_average are never the same "
        "convention; do not compare or combine their levels as one measure."
    )


def rate_coverage_rows(
    observations: list[dict] | None = None,
    country_order: list[str] | None = None,
) -> list[dict]:
    """Coverage-table rows for the rate pilot (one per selected economy).

    Combines the static source-verified registry (instrument, convention,
    jurisdiction, source-side span as of the probe date) with OPTIONAL served
    observation coverage (``observations``: normalized-row dicts with
    country_iso3/period/value). ``observations=None`` -> registry-only rows
    (served stats None, ``served_coverage`` False); an empty list IS a
    measurement (every economy gets a 'no observations served' gap). Unknown
    economies get an explicit unverified row - never silently dropped.
    ``gap_reason`` merges the registry gap (e.g. DEU discontinuation) with
    served-data gaps; None when there is no gap. Pure: inputs never mutated.
    """
    order = list(country_order) if country_order is not None else list(_PANEL_ORDER)
    served: dict[str, list[dict]] | None = None
    if observations is not None:
        served = {}
        for o in observations:
            served.setdefault(o["country_iso3"], []).append(o)
    rows: list[dict] = []
    for iso3 in order:
        d = RATE_DEFINITIONS.get(iso3)
        cov = (d or {}).get("source_coverage") or {}
        row: dict = {
            "country_iso3": iso3,
            "country_name": _PANEL_NAMES.get(iso3, iso3),
            "ref_area": d["ref_area"] if d else "",
            "instrument": d["instrument"] if d else "",
            "target_or_effective": d["target_or_effective"] if d else "",
            "convention": d["convention"] if d else "unverified",
            "convention_label": (
                convention_label(d["convention"])
                if d
                else "Definition not source-verified"
            ),
            "central_bank": d["central_bank"] if d else "",
            "jurisdiction": d["jurisdiction"] if d else "",
            "source": d["source"] if d else "",
            "source_verified": bool(d and d.get("source_verified")),
            "native_frequency": d["native_frequency"] if d else "",
            "source_first_period": cov.get("first_period"),
            "source_last_period": cov.get("last_period"),
            "source_n_obs": cov.get("n_obs"),
            "source_n_missing": cov.get("n_missing"),
            "source_as_of": cov.get("as_of"),
            "served_coverage": served is not None,
            "n_observed": None,
            "n_missing": None,
            "first_period": None,
            "last_period": None,
            "gap_reason": None,
        }
        if d is None:
            row["gap_reason"] = f"no source-verified BIS definition for {iso3}"
        else:
            gaps: list[str] = []
            if d.get("gap_reason"):
                gaps.append(d["gap_reason"])
            if served is not None:
                orows = served.get(iso3, [])
                if not orows:
                    gaps.append("no observations served for this economy")
                else:
                    observed = [o for o in orows if o["value"] is not None]
                    periods = sorted(o["period"] for o in orows)
                    row["n_observed"] = len(observed)
                    row["n_missing"] = len(orows) - len(observed)
                    row["first_period"] = periods[0]
                    row["last_period"] = periods[-1]
            row["gap_reason"] = "; ".join(gaps) if gaps else None
        rows.append(row)
    return rows


def definition_note(country_iso3: str) -> str:
    """The full dashboard definition note for one economy (pure text).

    Transcribed registry fields + the verbatim BIS COMPILATION citation.
    DEU additionally documents the euro-area (ECB) jurisdiction and the XM
    reference definition - explicitly never spliced. An unknown ISO3 gets an
    honest 'no source-verified definition' note, never a guess.
    """
    d = RATE_DEFINITIONS.get(country_iso3)
    if d is None:
        return (
            f"No source-verified BIS WS_CBPOL definition for {country_iso3!r}; "
            "definitions are never guessed."
        )
    name = _PANEL_NAMES.get(country_iso3, country_iso3)
    lines = [
        (
            f"{name} ({country_iso3}) - BIS WS_CBPOL, REF_AREA {d['ref_area']}, "
            f"monthly (M), {convention_label(d['convention'])}."
        ),
        f"Instrument: {d['instrument']}",
        f"Target vs effective: {d['target_or_effective']}",
        f"Central bank: {d['central_bank']}",
        f"Jurisdiction: {d['jurisdiction']}",
        f"Breaks: {d['breaks']}",
        f"Source: {d['source']} (cite BIS when reproduced).",
    ]
    if d.get("gap_reason"):
        lines.append(f"Coverage gap: {d['gap_reason']}")
    if country_iso3 == "DEU":
        xa = EURO_AREA_DEFINITION
        lines.append(
            "Euro-area reference (BIS XM, applicable jurisdiction from 1999-01; "
            "NEVER spliced into the DE series): "
            f"{xa['instrument']} Source: {xa['source']}."
        )
    if country_iso3 == "USA":
        lines.append(
            "Distinct from MacroPulse policy_rate (FRED FEDFUNDS effective "
            "rate): BIS US is the target-range mid-point since 1985-12-19 - "
            "never interchangeable."
        )
    lines.append("Verbatim BIS COMPILATION: " + d["bis_attributes"]["COMPILATION"])
    return "\n".join(lines)


def definition_notes(country_order: list[str] | None = None) -> list[dict]:
    """Per-economy note rows for the dashboard (panel order by default)."""
    order = list(country_order) if country_order is not None else list(_PANEL_ORDER)
    notes: list[dict] = []
    for iso3 in order:
        d = RATE_DEFINITIONS.get(iso3)
        notes.append(
            {
                "country_iso3": iso3,
                "country_name": _PANEL_NAMES.get(iso3, iso3),
                "convention": d["convention"] if d else "unverified",
                "convention_label": (
                    convention_label(d["convention"])
                    if d
                    else "Definition not source-verified"
                ),
                "source_verified": bool(d and d.get("source_verified")),
                "note": definition_note(iso3),
            }
        )
    return notes


def validate_rate_definitions() -> list[str]:
    """Registry invariants; empty list = valid (same pattern as validate_scope).

    Checks: exact panel coverage, required fields non-empty, closed convention
    vocabulary, REF_AREA consistency with the connector's probe-verified map,
    verbatim attribute presence, convention backed by the verbatim TITLE,
    >= 2 COMPLETE non-US definitions, and the DEU euro-area jurisdiction +
    discontinuation gap.
    """
    from macropulse.connectors.bis import ISO3_TO_REF_AREA  # lazy: keep views light

    problems: list[str] = []
    if set(RATE_DEFINITIONS) != set(_PANEL_ORDER):
        problems.append("registry keys must be exactly the 10 panel ISO3 codes")
    for iso3, d in RATE_DEFINITIONS.items():
        for f in REQUIRED_FIELDS:
            v = d.get(f)
            if not isinstance(v, str) or not v.strip():
                problems.append(f"{iso3}: required field {f!r} missing or empty")
        if d.get("convention") not in CONVENTIONS:
            problems.append(f"{iso3}: convention outside the closed vocabulary")
        if d.get("ref_area") != ISO3_TO_REF_AREA.get(iso3):
            problems.append(f"{iso3}: ref_area inconsistent with the connector map")
        attrs = d.get("bis_attributes") or {}
        for a in ("TITLE", "COMPILATION", "SOURCE_REF"):
            if not attrs.get(a):
                problems.append(f"{iso3}: verbatim BIS {a} attribute missing")
        title = str(attrs.get("TITLE", "")).lower()
        if d.get("convention") == "end_of_period" and "end of period" not in title:
            problems.append(f"{iso3}: end_of_period convention not backed by TITLE")
        if d.get("convention") == "monthly_average" and "end of period" in title:
            problems.append(f"{iso3}: monthly_average contradicts the verbatim TITLE")
        if d.get("source_verified") is not True:
            problems.append(f"{iso3}: definition not source-verified")
        if not d.get("provenance"):
            problems.append(f"{iso3}: attribute provenance note missing")
    non_us_complete = [
        iso3
        for iso3 in _PANEL_ORDER
        if iso3 != "USA" and _complete(RATE_DEFINITIONS.get(iso3))
    ]
    if len(non_us_complete) < 2:
        problems.append("fewer than 2 non-US economies have COMPLETE definitions")
    deu = RATE_DEFINITIONS.get("DEU", {})
    jur = str(deu.get("jurisdiction", "")).lower()
    if "euro area" not in jur or "ecb" not in jur:
        problems.append("DEU jurisdiction must label the euro area (ECB) from 1999")
    if not deu.get("gap_reason"):
        problems.append("DEU discontinuation gap must be recorded honestly")
    if EURO_AREA_DEFINITION.get("ref_area") != "XM":
        problems.append("euro-area reference must use REF_AREA XM")
    if EURO_AREA_DEFINITION.get("central_bank") != "European Central Bank":
        problems.append("euro-area reference central bank must be the ECB")
    return problems


__all__ = [
    "CONVENTIONS",
    "EURO_AREA_DEFINITION",
    "PILOT_NOTES",
    "RATE_DEFINITIONS",
    "REQUIRED_FIELDS",
    "convention_groups",
    "convention_label",
    "convention_warning",
    "definition_note",
    "definition_notes",
    "rate_coverage_rows",
    "source_verified_countries",
    "validate_rate_definitions",
]
