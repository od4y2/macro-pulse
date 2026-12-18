# R09 · Synthetic point-in-time proof

PREV a806178f356df9c1070bf16b25cf371e36523233. All observations, calendars and events below are fictional. No production files changed.

| Contract | Independent expected result, confirmed by tests/test_r09_point_in_time.py | Test |
|---|---|---|
| Collision | Same country, symbol, day and source. list-a and list-b retain 100 and 73 USD/share alongside 0 percent growth. Defaults remain isolated. | test_same_country_same_symbol_distinct_identities_and_real_registries |
| UTC sessions | March 6 opens 14:30 and closes 21:00. March 9 opens 13:30 and closes 20:00. March 11 closes 17:00. March 12 is absent. | test_calendar_dst_early_close_holiday_and_next_session |
| Release | March 9 local 15:59 and 16:00 enter, 16:01 does not. A 20:05Z close publication must wait. | test_local_publication_boundary, test_post_close_print_never_joins_same_close |
| Vintage | Explicit Monday lookup on Tuesday admits 102 instead of 100. Tuesday-only query excludes all four missing legs. Delayed knowledge separately defers 97. | test_no_carry_no_backfill_and_explicit_revision, test_delayed_revision_preserves_previously_known_value |
| Source | Unknown, naive or untrusted release is unavailable. Late retrieval cannot establish or disprove independently documented prior knowledge. Tied conflicting top revisions are excluded regardless of order. | test_fail_closed, test_knowledge_is_not_retrieval, test_no_mixed_sources_or_ambiguous_winner |
| Split | Only announced and effective 2-for-1 divides the earlier 100 by 2. The later 50 is already post-split. Raw prices do not change. | test_split_is_separate_and_both_gates_matter |
| FX | Synthetic 16:00 London fixing at 1.25 USD per EUR gives 1 / 1.25 = 0.8 EUR per USD. An earlier fixing fails. | test_fixing_direction_and_time |

A separate 27-case probe varied each of publication, knowledge and effectiveness at minus one, zero and plus one microsecond around 20:00 UTC, presented in Tokyo time. All matched the inclusive hand oracle. Exact Decimal comparisons use no price tolerance.

Call path: dictionary rows → test loader → exact series and observation date → eligible revision → FeatureResult and text fallback. Session.alignment calls features/releases_timeline.py:1058 with an explicit close. The unchanged country and macro paths have no import of these tests. No new production cycles. Cold imports in both pairing/regression orders passed.

Limitations: one fictional calendar slice, one corporate action, trusted synthetic stamps and exact-day matching. No persisted identity, real calendar validation, production intraday replay, cross-asset estimation, market UI or claims of tradability. A6 and E1 remain open for production.
