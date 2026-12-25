# A calmer alarm: rules written before the results

Written 24 December 2026. EPA's six 2017 workbooks were downloaded, and none had been opened.

**Why.** With nothing added, version 1.4 flagged 21 of 71 recordings from 2011 to 2015 ([result](EXPECTED_NOX.md)).

**The change.** The model stays the same. Today one check above 0.936 raises an alarm. The new rule needs **three checks in a row above 0.96**. It was chosen on the 2011 to 2015 recordings, where it flags 11 of 71 instead of 21 and finds the 10-point loss on 80% of them instead of 90%. On the 47 judged recordings of 2019 and 2021 it flags 1 instead of 3 and finds the 10-point loss on 40 instead of 46. All of these had been opened before, so they prove nothing.

**Exam.** The 2017 recordings, once, through the app's own analysis. A recording that is already in the project under any name is left out. All faults are simulated.

| | Rule for the new alarm |
|---|---|
| N1 | Alarm on at most 15% of unchanged recordings |
| N2 | 10-point loss found on at least 70% of recordings |
| N3 | 10-point loss found on at most 15 points fewer recordings than today |
| N4 | Stuck sensor found on at least 80% of recordings |

The new alarm enters the app only if all four pass **and** today's alarm fails N1 on the same recordings. If today's alarm is calm enough there, the change would only cost found faults. With fewer than 15 judged recordings there is no result.

**Known weakness, before opening.** The names show engines of model years 2012 to 2016. Most are newer than the engines that caused the problem, so this exam can show whether the new alarm works on other engines, but hardly whether it cures the oldest ones. The number of recordings will be small.

## Added after loading, before scoring

24 December 2026. The first fingerprints stay in `experiments/alarm_limit_hashes.txt`. No recording had been scored.

- Five of the six sheets for FVPTH10.8G01 leave the unit of CO2 mass blank. Their first values agree with the sixth sheet, which says g/s, so g/s is filled in for this test only. The app still refuses such a file.
- No 2017 recording is a copy of one already in the project. CFMXH06.7B23 is an engine family seen before, with new recordings.
