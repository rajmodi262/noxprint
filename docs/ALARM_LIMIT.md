# A calmer alarm: no result

24 December 2026. The new alarm (three checks in a row above 0.96) was to be tested on EPA's 2017 recordings under [rules locked before opening them](ALARM_LIMIT_RULE.md). **Only 13 of 33 recordings could be judged, and the rules asked for 15. So there is no result, and the app keeps its alarm.** All faults are simulated.

| Recordings with an alarm, of 13 | Today | New |
|---|---:|---:|
| Nothing added | 1 | 1 |
| Catalyst loses 5 points | 11 | 10 |
| Catalyst loses 10 points | 12 | 12 |
| Sensor drifts 10 ppm per hour | 12 | 10 |
| Sensor stuck | 13 | 12 |

These numbers are shown for completeness. On these engines today's alarm was already calm, so they give no reason to change it. They come from model years 2012 to 2016 and say little about the older engines that raised too many alarms.

## Why 20 recordings were refused

| Reason | Recordings |
|---|---:|
| Too little warm driving or too few readings | 9 |
| The clock is not exactly one row per second | 6 |
| Gaps leave no 30-window check within 45 minutes | 5 |

The six clock refusals come from one to three jumps in recordings of 25,000 to 44,000 rows. The app then refuses the whole recording. That is a weakness of the app, not of the recordings.

## Afterwards

- **The clock is fixed in version 3.0.3.** Seconds missing after a forward jump become blank rows, as in the CSV import. A clock that runs backwards is still refused. In all 313 recordings, 25 had been refused for the clock. Of these, 18 are now accepted, 14 can be judged and 3 of them raise an alarm ([list](../experiments/clock_jumps.txt)).
- **This does not turn the test into a result.** With the fix, 17 of the 2017 recordings can be judged, more than the 15 needed. But the fix came after the exam had been seen. Running the script again therefore gives other counts than the table above.
- **Correction.** The rule file says that version 1.4 flagged 21 of 71 older recordings. The app itself flagged 18 of 64 ([why](EXPECTED_NOX.md)). The rule file stays as it was locked.

Code: [alarm_limit.py](../experiments/alarm_limit.py). Output: [alarm_limit.txt](../experiments/alarm_limit.txt). Fingerprints: [alarm_limit_hashes.txt](../experiments/alarm_limit_hashes.txt).
