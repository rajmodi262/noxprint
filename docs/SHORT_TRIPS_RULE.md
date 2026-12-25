# Short trips, second exam: rules written before the results

Written 25 December 2026, before any fault was added to these recordings and before any alarm was computed on them.

**Why again.** On 24 December the method for short trips [missed one rule by one recording](EXPECTED_NOX.md): 14 of 21 with a 10-point loss, and 15 were needed. That result stands. A sister version, frozen the same day, uses only the features that the app already has. It was reported without a rule and found 17 of 21. A version picked after its result needs a new exam, and this is it.

**What stays the same.** The model and its limit, as frozen on 24 December. Nothing is trained or tuned again. The three rules are the old ones, E3, E4 and E5, with the same numbers.

**Exam, once.** All 46 recordings from eight EPA workbooks of 2011 to 2015, eight engine families. Version A judges the ones that are long enough, as today. The short version judges only the rest.

| | Rule |
|---|---|
| P1 | Both together judge at least 75% of the recordings |
| P2 | Among unchanged recordings, the short version's share with an alarm is not higher than A's |
| P3 | The short version raises an alarm on at least 70% of its recordings with a 10-point loss |

It is a candidate for the app only if all three pass.

**What was known before**

- **P1 is nearly settled.** The number of usable recordings was counted first: 23 for A, 14 for the short version, together 37 of 46.
- **14 recordings is a small exam.** On 34 seen short recordings the version found 27 with a 10-point loss and raised 2 false alarms. If that is its true level, it still fails P2 or P3 in roughly four of ten cases by chance.
- **The recordings are not fully fresh.** They were opened today for the [Same Road score](SAME_ROAD.md), which looked at their NOx level, never at faults or alarms.
- **One of 47 recordings is missing,** because two trips of one truck carry the same name.
- All faults are simulated.
- The other failed rules (E1 and four Same Road rules) are not tested again. No change was found that gives a reason to expect more.
