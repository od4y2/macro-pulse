# U15 BIS WS_CBPOL - source-verified rate definitions (sanitized)

Probe date: 2026-12-16. All requests anonymous
read-only GETs to stats.bis.org (keyless; no key sent, no DB writes).
Raw provider responses cached in /tmp/u15_probe/ ONLY (never committed).
License (data.bis.org/help/legal): unrestricted WITH citation; no
implied BIS endorsement. Source: BIS WS_CBPOL 'Central bank policy rates'.

## 1. Metadata verification (fetched BEFORE any data)

- Dataflow: WS_CBPOL 1.0 'Central bank policy rates' -
  description: The interest rate which best captures the monetary authorities' policy intentions.
- DSD BIS_CBPOL(1.0) attributes: ['TIME_FORMAT', 'OBS_STATUS', 'OBS_CONF', 'OBS_PRE_BREAK', 'COMPILATION', 'DECIMALS', 'SOURCE_REF', 'SUPP_INFO_BREAKS', 'TITLE', 'UNIT_MEASURE', 'UNIT_MULT']
- Codelist CL_BIS_GL_REF_AREA(1.0): 239 codes
  (items under `codes`, NOT `items` - SDMX-JSON 2.0)
- All 10 panel ISO3->REF_AREA mappings verified against codelist names
  AND serieskeysonly coverage (D+M each): True
  (KR is named 'Korea' in the BIS codelist = Republic of Korea; the
  scope display name 'South Korea' is a naming difference, not a gap)
- Coverage: 98 series over
  49 economies; euro-area XM present: ['D', 'M']

| ISO3 | REF_AREA | codelist name | frequencies |
| --- | --- | --- | --- |
| USA | US | United States | D,M |
| CHN | CN | China | D,M |
| JPN | JP | Japan | D,M |
| DEU | DE | Germany | D,M |
| GBR | GB | United Kingdom | D,M |
| IND | IN | India | D,M |
| BRA | BR | Brazil | D,M |
| KOR | KR | Korea | D,M |
| ZAF | ZA | South Africa | D,M |
| MEX | MX | Mexico | D,M |

## 2. Curated definitions table (transcribed from the attributes below)

| ISO3 | instrument | target/effective | convention | central bank | breaks | source | jurisdiction | native freq | REF_AREA |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| USA | Mid-point of the Federal Reserve target rate (from 1985-12-19); US Fed Funds effective rate (1954-07-01 to 1985-12-18) | mixed (target since 1985-12-19; effective before) | end_of_period | US Federal Reserve System | 1985-12-19 definition change: effective Fed Funds rate -> target range mid-point (COMPILATION). NOT the FRED FEDFUNDS effective rate | BIS WS_CBPOL M; SOURCE_REF: US Federal Reserve System | United States | M (D also published) | US |
| CHN | Loan Prime Rate (1 year) (from 2019-08-20); official lending rate (1 year) (1996-01-01 to 2019-08-19) | not stated by BIS (official lending rate, then LPR loan benchmark; COMPILATION uses neither 'target' nor 'effective') | end_of_period | People's Bank of China | 2019-08-20 instrument change: official 1-year lending rate -> 1-year Loan Prime Rate (COMPILATION) | BIS WS_CBPOL M; SOURCE_REF: People's Bank of China | China | M (D also published) | CN |
| JPN | BOJ operating guideline for the uncollateralized overnight call rate (current: around 1.25% from 2026-09-24); 2016-09-21 to 2024-03-20 short-term policy rate -0.1% plus 10-year JGB yield target around 0%; 2013-04-04 to 2016-09-20 'no policy rate' per COMPILATION; earlier segments verbatim in COMPILATION | target (BOJ 'encourages' the overnight call rate to remain around the guideline level) | end_of_period | Bank of Japan | Multiple guideline changes in COMPILATION (2008, 2010, 2013 'no policy rate', 2016 negative rate + YCC, 2024 exit, 2025-2026 hikes); SUPP_INFO_BREAKS links BOJ decision documents. The 2024-03-21 segment end '31 July' has no year in the BIS text | BIS WS_CBPOL M; SOURCE_REF: Bank of Japan | Japan | M (D also published) | JP |
| DEU | Bundesbank discount rate (prior to 1979); Lombard rate (1979-01-01 to 1984-12-31); repo rate (1985-01-01 to 1998-12-31); series DISCONTINUED from 1999-01-01 (euro adoption). Post-1999 applicable rate: ECB euro-area series (BIS XM) - MRO fixed rate (1999-01-05 to 2000-06-27), MRO minimum bid rate (2000-06-28 to 2008-10-14), MRO fixed rate (2008-10-15 to 2024-09-17), deposit facility rate fixed rate (from 2024-09-18) | official (Bundesbank discount/Lombard/repo rates) | end_of_period | Deutsche Bundesbank (to 1998-12); European Central Bank (euro area, from 1999-01) | 1999-01-01 euro adoption: DE series discontinued (verbatim COMPILATION); 1979 discount -> Lombard; 1985 Lombard -> repo; SUPP_INFO_BREAKS: shifting relevance of discount/Lombard/repo operations. Bundesbank and ECB definitions are NEVER spliced | BIS WS_CBPOL M DE; SOURCE_REF: Deutsche Bundesbank, Bank for International Settlements; XM SOURCE_REF: European Central Bank | Germany (Bundesbank) to 1998-12; euro area (ECB) from 1999-01 | M (D also published) | DE |
| GBR | Official bank rate (from 2006-08-03); repo rate (1997-05-06 to 2006-08-02); minimum Bank of England Band 1 dealing rate (1981-08-20 to 1997-05-05); minimum lending rate (1972-10-16 to 1981-08-19); bank rate (1946-01-01 to 1972-10-15) | official (official bank rate since 2006-08-03) | end_of_period | Bank of England | Instrument changes per COMPILATION: 1972-10-16, 1981-08-20, 1997-05-06, 2006-08-03 | BIS WS_CBPOL M; SOURCE_REF: Bank of England | United Kingdom | M (D also published) | GB |
| IND | Official repo overnight rate (from 2001-04-03); 'oank rate' [sic - verbatim BIS text] (1946-01-01 to 2001-04-02) | official (official repo overnight rate since 2001-04-03) | end_of_period | Reserve Bank of India | SUPP_INFO_BREAKS: RBI had no single policy rate prior to 2001; official policy rate only from 2001-04-03 (COMPILATION) | BIS WS_CBPOL M; SOURCE_REF: Reserve Bank of India | India | M (D also published) | IN |
| BRA | Central Bank target for the SELIC overnight money-market rate (from 1999-03-05); official rediscount rate (1996-07-01 to 1999-03-04); official market intervention rate, representative rate (1986-06-04 to 1996-06-30) | target (SELIC target since 1999-03-05) | end_of_period | Central Bank of Brazil | SUPP_INFO_BREAKS: TBC (basic interest rate) 1996-07 to 1999-03-04; SELIC TARGET from 1999-03-05; earlier intervention-rate segment. COMPILATION boundaries 1996-07-01 and 1999-03-05 | BIS WS_CBPOL M; SOURCE_REF: Central Bank of Brazil | Brazil | M (D also published) | BR |
| KOR | Bank of Korea base rate (from 2008-03-07); target overnight call rate (base rate) (1999-05-06 to 2008-03-06) | target (base rate; overnight call target to 2008-03-06) | end_of_period | Bank of Korea | SUPP_INFO_BREAKS: base rate instrument changed from overnight call rate to 7-day repurchase agreements rate since Feb 2008; COMPILATION boundary 2008-03-07 | BIS WS_CBPOL M; SOURCE_REF: Bank of Korea | South Korea (BIS codelist name: Korea) | M (D also published) | KR |
| ZAF | Official repo rate | official (official repo rate) | end_of_period | South African Reserve Bank | None stated in COMPILATION/SUPP_INFO_BREAKS | BIS WS_CBPOL M; SOURCE_REF: South African Reserve Bank | South Africa | M (D also published) | ZA |
| MEX | Central Bank target, money-market overnight rate (from 2008-01-21); bank funding rate (1998-11-03 to 2008-01-20) | target (overnight money-market target since 2008-01-21) | end_of_period | Bank of Mexico | SUPP_INFO_BREAKS: bank funding rate to 2008-01-20; central bank target rate (official policy rate) from 2008-01-21 | BIS WS_CBPOL M; SOURCE_REF: Bank of Mexico | Mexico | M (D also published) | MX |

## 3. Per-economy BIS attribute provenance (verbatim public metadata)

### USA - United States (REF_AREA US, FREQ M)

- Coverage: 869 monthly observations, 869 non-null,
  0 missing; 1954-07 .. 2026-11
- TITLE:  Central bank policy rates - United States - Monthly - End of period
- COMPILATION: From 19 Dec 1985 onwards: mid-point of the Federal Reserve target rate; from 1 Jul 1954 to 18 Dec 1985: US Fed Funds effective rate.
- SOURCE_REF: US Federal Reserve System
- UNIT_MEASURE: ; DECIMALS: Four;
  TIME_FORMAT: 
- OBS_STATUS (series level): (none)
- SUPP_INFO_BREAKS: (none)
- Observation-level attribute value counts: {'OBS_STATUS': {'Normal value': 869}, 'OBS_CONF': {'Free': 869}}
- Derived convention (TITLE/COMPILATION keywords): end_of_period
- Derived target/effective hint (COMPILATION keywords): mixed (definition changed over time; see COMPILATION)

### CHN - China (REF_AREA CN, FREQ M)

- Coverage: 371 monthly observations, 371 non-null,
  0 missing; 1996-01 .. 2026-11
- TITLE:  Central bank policy rates - China - Monthly - End of period
- COMPILATION: From 20 Aug 2019 onwards: Loan Prime Rate  (1 year): from 1 Jan 1996 till 19 Aug 2019: Official lending rate (1 year).
- SOURCE_REF: People's Bank of China
- UNIT_MEASURE: ; DECIMALS: Four;
  TIME_FORMAT: 
- OBS_STATUS (series level): (none)
- SUPP_INFO_BREAKS: (none)
- Observation-level attribute value counts: {'OBS_STATUS': {'Normal value': 371}, 'OBS_CONF': {'Free': 371}}
- Derived convention (TITLE/COMPILATION keywords): end_of_period
- Derived target/effective hint (COMPILATION keywords): unclassified

### JPN - Japan (REF_AREA JP, FREQ M)

- Coverage: 855 monthly observations, 855 non-null,
  0 missing; 1946-01 .. 2026-11
- TITLE:  Central bank policy rates - Japan - Monthly - End of period
- COMPILATION: From 24 Sep 2026: the BOJ encourages the uncollateralized overnight call rate to remain at around 1.25 percent; From 17 Jun 2026 to 23 Sep 2026: the BOJ encourages the uncollateralized overnight call rate to remain at around 1.00 percent; From 22 Dec 2025 to 16 Jun 2026: the BOJ encourages the uncollateralized overnight call rate to remain at around 0.75 percent; From 27 Jan 2025 to 21 Dec 2025: the BOJ encourages the uncollateralized overnight call rate to remain at around 0.50 percent; From 1 Aug 2024 to 26 Jan 2025: the BOJ encouraged the UOCR to remain at around 0.25% ; From 21 Mar 2024 to 31 July: the BOJ encouraged the UOCR to remain at around 0 to 0.1 %; from 21 Sep 2016 to 20 Mar 2024: the BOJ set the guideline for market operations which specifies a short-term policy interest rate at minus 0.1% and a target level of 10-year JGB yields at around 0%. Short-term policy interest rate; from 4 Apr 2013 to 20 Sep 2016: no policy rate; from 5 Oct 2010 to 3 Apr 2013: the BOJ encouraged the UOCR to remain at around 0 to 0.1%; from 19 Dec 2008 to 4 Oct 2010: the BOJ encouraged the UOCR to remain at around 0. %; from 31 Oct 2008 to 18 Dec 2008: the BOJ encouraged the UOCR to remain at around 0.3%; before 30 Oct 2008, refer to https://data.bis.org/topics/CBPOL
- SOURCE_REF: Bank of Japan
- UNIT_MEASURE: ; DECIMALS: Four;
  TIME_FORMAT: 
- OBS_STATUS (series level): (none)
- SUPP_INFO_BREAKS: For details see: http://www.bis.org/statistics/cbpol/cbpol_doc.pdf  ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_1998/k980909c.htm ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_1999/k990212c.htm ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2000/k000811.htm ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2001/k010228a.htm ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2006/k060309.htm ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2006/k060714.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2007/k070221.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2008/k081031.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2008/k081219.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2010/k101005.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2016/k160921a.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2024/k240319a.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2024/mpr240731c.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2025/mpr250124a.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2025/k251219a.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2026/k260616a.pdf ; https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2026/k260918a.pdf
- Observation-level attribute value counts: {'OBS_STATUS': {'Normal value': 855}, 'OBS_CONF': {'Free': 855}}
- Derived convention (TITLE/COMPILATION keywords): end_of_period
- Derived target/effective hint (COMPILATION keywords): target

### DEU - Germany (REF_AREA DE, FREQ M)

- Coverage: 606 monthly observations, 606 non-null,
  0 missing; 1948-07 .. 1998-12
- TITLE:  Central bank policy rates - Germany - Monthly - End of period
- COMPILATION: From 1 Jan 1999 onwards: the series is discontinued as Germany joined the euro area; from 1 Jan 1985 to 31 Dec 1998: repo rate; from 1 Jan 1979 to 31 Dec 1984: Lombard rate; prior to 31 Dec 1978: discount rate.
- SOURCE_REF: Deutsche Bundesbank, Bank for International Settlements
- UNIT_MEASURE: ; DECIMALS: Four;
  TIME_FORMAT: 
- OBS_STATUS (series level): (none)
- SUPP_INFO_BREAKS: Until the end of 1998, the refinancing policy of the Deutsche Bundesbank was essentially based on discount and marginal lending (Lombard) operations as well as on open market operations in the form of repurchase (repo) transactions. Because of changes overtime in the relevance of these types of credit for steering money market rates, the series features several policy rates across time.
- Observation-level attribute value counts: {'OBS_STATUS': {'Normal value': 606}, 'OBS_CONF': {'Free': 606}}
- Derived convention (TITLE/COMPILATION keywords): end_of_period
- Derived target/effective hint (COMPILATION keywords): unclassified

### GBR - United Kingdom (REF_AREA GB, FREQ M)

- Coverage: 971 monthly observations, 971 non-null,
  0 missing; 1946-01 .. 2026-11
- TITLE:  Central bank policy rates - United Kingdom - Monthly - End of period
- COMPILATION: From 3 Aug 2006 onwards: official bank rate; from 6 May 1997 to 2 Aug 2006: repo rate; from 20 Aug 1981 to 5 May 1997: minimum Bank of England Band 1 dealing rate; from 16 Oct 1972 to 19 Aug 1981: minimum lending rate; from 1 Jan 1946 to 15 Oct 1972: bank rate.
- SOURCE_REF: Bank of England
- UNIT_MEASURE: ; DECIMALS: Four;
  TIME_FORMAT: 
- OBS_STATUS (series level): (none)
- SUPP_INFO_BREAKS: (none)
- Observation-level attribute value counts: {'OBS_STATUS': {'Normal value': 971}, 'OBS_CONF': {'Free': 971}}
- Derived convention (TITLE/COMPILATION keywords): end_of_period
- Derived target/effective hint (COMPILATION keywords): unclassified

### IND - India (REF_AREA IN, FREQ M)

- Coverage: 969 monthly observations, 969 non-null,
  0 missing; 1946-01 .. 2026-09
- TITLE:  Central bank policy rates - India - Monthly - End of period
- COMPILATION: From 3 Apr 2001 onwards: official repo overnight rate; from 1 Jan 1946 to 2 Apr 2001: oank rate.
- SOURCE_REF: Reserve Bank of India
- UNIT_MEASURE: ; DECIMALS: Four;
  TIME_FORMAT: 
- OBS_STATUS (series level): (none)
- SUPP_INFO_BREAKS: This rate can be considered the official policy rate as from 2001. The Reserve Bank of India (RBI) did not have a single policy rate prior to 2001. 
- Observation-level attribute value counts: {'OBS_STATUS': {'Normal value': 969}, 'OBS_CONF': {'Free': 969}}
- Derived convention (TITLE/COMPILATION keywords): end_of_period
- Derived target/effective hint (COMPILATION keywords): unclassified

### BRA - Brazil (REF_AREA BR, FREQ M)

- Coverage: 486 monthly observations, 486 non-null,
  0 missing; 1986-06 .. 2026-11
- TITLE:  Central bank policy rates - Brazil - Monthly - End of period
- COMPILATION: From 5 Mar 1999 onwards Central Bank target, money market (SELIC) overnight rate; from 1 Jul 1996 to 4 Mar 1999: Central Bank official rediscount rate; from 4 Jun 1986 to 30 Jun 1996: official market intervention rate, representative rate.
- SOURCE_REF: Central Bank of Brazil
- UNIT_MEASURE: ; DECIMALS: Four;
  TIME_FORMAT: 
- OBS_STATUS (series level): (none)
- SUPP_INFO_BREAKS: This rate can be considered the official policy rate as from 5 Mar 1999. From Jul 1996 to 4 Mar 1999, the TBC rate (basic interest rate) was used; from Mar 1999 onwards, the TARGET for the SELIC rate was used, which defines a threshold for the open market operations. The SELIC rate is a daily interest rate for overnight interbank loans collateralised by government bonds (overnight federal funds) registered and traded at the SELIC (Sistema Especial de Liquidação e Custódia - Special System for Settlement and Custody).
- Observation-level attribute value counts: {'OBS_STATUS': {'Normal value': 486}, 'OBS_CONF': {'Free': 486}}
- Derived convention (TITLE/COMPILATION keywords): end_of_period
- Derived target/effective hint (COMPILATION keywords): target

### KOR - South Korea (REF_AREA KR, FREQ M)

- Coverage: 331 monthly observations, 331 non-null,
  0 missing; 1999-05 .. 2026-11
- TITLE:  Central bank policy rates - Korea - Monthly - End of period
- COMPILATION: From 7 Mar 2008 onwards: Bank of Korea base rate; from 6 May 1999 to 6 Mar 2008: target overnight call rate(base rate). 
- SOURCE_REF: Bank of Korea
- UNIT_MEASURE: ; DECIMALS: Four;
  TIME_FORMAT: 
- OBS_STATUS (series level): (none)
- SUPP_INFO_BREAKS: The Bank of Korea base rate has been changed from the overnight call rate to 7 day repurchase agreements rate since Feb 2008.
- Observation-level attribute value counts: {'OBS_STATUS': {'Normal value': 331}, 'OBS_CONF': {'Free': 331}}
- Derived convention (TITLE/COMPILATION keywords): end_of_period
- Derived target/effective hint (COMPILATION keywords): target

### ZAF - South Africa (REF_AREA ZA, FREQ M)

- Coverage: 552 monthly observations, 552 non-null,
  0 missing; 1980-12 .. 2026-11
- TITLE:  Central bank policy rates - South Africa - Monthly - End of period
- COMPILATION: Official repo rate.
- SOURCE_REF: South African Reserve Bank
- UNIT_MEASURE: ; DECIMALS: Four;
  TIME_FORMAT: 
- OBS_STATUS (series level): (none)
- SUPP_INFO_BREAKS: (none)
- Observation-level attribute value counts: {'OBS_STATUS': {'Normal value': 552}, 'OBS_CONF': {'Free': 552}}
- Derived convention (TITLE/COMPILATION keywords): end_of_period
- Derived target/effective hint (COMPILATION keywords): unclassified

### MEX - Mexico (REF_AREA MX, FREQ M)

- Coverage: 337 monthly observations, 337 non-null,
  0 missing; 1998-11 .. 2026-11
- TITLE:  Central bank policy rates - Mexico - Monthly - End of period
- COMPILATION: From 21 Jan 2008 onwards: Central Bank target, money-market overnight rate; from 3 Nov 1998 to 20 Jan 2008: bank funding rate.
- SOURCE_REF: Bank of Mexico
- UNIT_MEASURE: ; DECIMALS: Four;
  TIME_FORMAT: 
- OBS_STATUS (series level): (none)
- SUPP_INFO_BREAKS: As from 21 Jan 2008, the central bank target rate is used, which can be considered the official policy rate. From 3 Nov 1998 until 20 Jan 2008: the bank funding rate. 
- Observation-level attribute value counts: {'OBS_STATUS': {'Normal value': 337}, 'OBS_CONF': {'Free': 337}}
- Derived convention (TITLE/COMPILATION keywords): end_of_period
- Derived target/effective hint (COMPILATION keywords): target

### XM - Euro area (non-panel reference) (REF_AREA XM, FREQ M)

- Coverage: 335 monthly observations, 335 non-null,
  0 missing; 1999-01 .. 2026-11
- TITLE:  Central bank policy rates - Euro area - Monthly - End of period
- COMPILATION: From 18 Sep 2024 onwards: official central bank steering rate is the deposit facility rate, fixed rate; from 15 Oct 2008 to 17 Sep 2024: official central bank liquidity providing, main refinancing operations, fixed rate; from 28 Jun 2000 to 14 Oct 2008: official central bank liquidity providing, main refinancing operations, minimum bid rate; from 5 Jan 1999 to 27 Jun 2000: official central bank liquidity providing, main refinancing operations, fixed rate.
- SOURCE_REF: European Central Bank
- UNIT_MEASURE: ; DECIMALS: Four;
  TIME_FORMAT: 
- OBS_STATUS (series level): (none)
- SUPP_INFO_BREAKS: (none)
- Observation-level attribute value counts: {'OBS_STATUS': {'Normal value': 335}, 'OBS_CONF': {'Free': 335}}
- Derived convention (TITLE/COMPILATION keywords): end_of_period
- Derived target/effective hint (COMPILATION keywords): unclassified

## 4. DEU jurisdiction resolution (DE vs XM)

**Finding (live attributes, 2026-12-16): the BIS DE national series is
DISCONTINUED at 1998-12.** DE COMPILATION (verbatim): 'From 1 Jan 1999
onwards: the series is discontinued as Germany joined the euro area;
from 1 Jan 1985 to 31 Dec 1998: repo rate; from 1 Jan 1979 to 31 Dec
1984: Lombard rate; prior to 31 Dec 1978: discount rate.' DE coverage:
1948-07 .. 1998-12 (606 monthly observations, 0 missing).

The applicable jurisdiction for Germany from 1999-01 is the EURO AREA
(XM, SOURCE_REF: European Central Bank). XM COMPILATION (verbatim;
middle segments abridged with '...' - full text in section 3):
'From 18 Sep 2024 onwards: official central bank steering rate is the
deposit facility rate, fixed rate; from 15 Oct 2008 to 17 Sep 2024:
official central bank liquidity providing, main refinancing operations,
fixed rate; from 28 Jun 2000 to 14 Oct 2008: ... minimum bid rate; from
5 Jan 1999 to 27 Jun 2000: ... fixed rate.' XM coverage: 1999-01 ..
2026-11 (335 monthly observations). Note: since 2024-09-18 the ECB
steering rate is the DEPOSIT FACILITY rate, not the MRO rate.

Resolution: the DEU data line fetches the national DE series ONLY
(1948-07..1998-12) and records the 1999+ gap honestly; the registry
labels the post-1999 jurisdiction euro area (ECB) and documents the XM
definition. A Bundesbank definition is NEVER spliced with the ECB rate.

Curated XM (euro-area reference) definition:

| field | value |
| --- | --- |
| instrument | ECB official central bank steering rate: deposit facility rate, fixed rate (from 2024-09-18); main refinancing operations fixed rate (2008-10-15 to 2024-09-17); MRO minimum bid rate (2000-06-28 to 2008-10-14); MRO fixed rate (1999-01-05 to 2000-06-27) |
| target_or_effective | official (fixed-rate tender / steering rate) |
| central_bank | European Central Bank |
| breaks | Steering-rate changes per COMPILATION: 2000-06-28 (fixed -> minimum bid), 2008-10-15 (minimum bid -> fixed), 2024-09-18 (MRO -> deposit facility) |
| source | BIS WS_CBPOL M XM; SOURCE_REF: European Central Bank |
| jurisdiction | Euro area (applicable to Germany from 1999-01) |

## 5. Convention distinction (never mixed)

- end_of_period: USA, CHN, JPN, DEU, GBR, IND, BRA, KOR, ZAF, MEX

Month-end (end_of_period) and monthly_average are DIFFERENT conventions;
the dashboard labels each economy's convention and never treats them as
one measure. Unclassified/unavailable stays explicit, never guessed.

## 6. Gaps and limitations

- BIS US = mid-point of the Fed TARGET range (since 19 Dec 1985); it is
  NOT the FRED FEDFUNDS effective rate (MacroPulse policy_rate). Never
  interchangeable.
- Snapshot semantics: vintage = retrieval date; release_time = the
  documented S06 retrieval proxy, NOT a claimed official release date.
- Missing observations stay None with a reason; never zero-filled.
- Cross-country comparability is limited: national instruments differ
  (target vs effective, corridor vs floor); comparisons are descriptive.
- UNIT_MEASURE and TIME_FORMAT attributes are EMPTY in every WS_CBPOL
  series response (verified live); DECIMALS id=4 ('Four'). Values are
  percent per annum (catalog unit; corroborated by COMPILATION wording
  such as Japan's 'around 1.25 percent'). Recorded honestly, not guessed.
- Series-level OBS_STATUS is empty; observation-level OBS_STATUS is
  'Normal value' and OBS_CONF 'Free' for every fetched observation;
  no OBS_PRE_BREAK values were present. Definition breaks are carried
  by COMPILATION and SUPP_INFO_BREAKS instead.
- Coverage gaps at probe time (2026-12-16): DEU national series ends
  1998-12 (discontinued, euro adoption); India ends 2026-09 (2026-10/11
  not yet published). All other panel series run through 2026-11.
- No panel economy uses a monthly-average convention: every TITLE says
  'End of period'. The monthly_average vocabulary stays supported so a
  future definition change can never be silently mixed with month-end.
