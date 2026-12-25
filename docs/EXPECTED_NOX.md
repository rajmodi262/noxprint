# Expected NOx and short trips: the result

24 December 2026. Two ideas were tried against [rules locked before the exam](EXPECTED_NOX_RULE.md). **Three of five rules passed, and each idea missed one. Neither enters the app.** All faults here are simulated.

- **Expected NOx:** a model says how much NOx an engine should make at its present load and temperature. The gap to the measured value is watched.
- **Short trips:** recordings that version 1.4 refuses are judged with a shorter normal and 15-window checks. The normal is pulled towards the expected level.

The exam used 115 recordings from 2011 to 2015, 17 engine families, none used for training. An earlier test had already looked at them without added faults.

| Rule | Asked for | Came out | |
|---|---|---|---|
| E1 | 5 points more of the 5-point loss found | 3.3 points more (95% range 1.1 to 5.8), and 3.7 at equal false flags | Failed |
| E2 | No more false alarms than today's features | 6 of 71 recordings against 8 | Passed |
| E3 | At least 75% of recordings judged | 80%, instead of 62% | Passed |
| E4 | Short trips raise no more false alarms | 1 of 21 against 8 of 71 | Passed |
| E5 | 10-point loss found on 70% of short trips | 14 of 21, or 67% | Failed |

## What was learned

**The gain is real but small.** Load and temperature explain only about a tenth of the NOx swing in an engine family that the model has not seen (average spread 0.604 before, 0.543 after). Extra signals such as power and boost did not help beyond exhaust temperature and CO2 flow.

**The app's present model is about as good at equal false flags.** At 2% false flags it finds 26.3% of the 5-point loss, and the expected-NOx version finds 26.2%. For the 10-point loss it is 38.9% against 43.0%.

**The app raises too many alarms on these older engines.** With nothing added it flagged 18 of the 64 recordings that it accepted: 14 of 37 from families recalled for worn catalysts, and 4 of 27 from the others. Some of the recalled engines may have been worn, which cannot be checked. The versions trained here had a stricter limit and flagged 6 to 8, but they also found fewer faults. The app's limit stays as it is, because a limit chosen on these recordings would need another set to prove it.

**Correction, same day.** This page first said 21 of 71. The test script reads rows one after the other and did not look at the clock, so it also scored 7 recordings that version 1.4 refused because their clock jumps. All versions in the table above were scored on the same 71 recordings, so the comparison between them is fair, and the rules keep their results.

**These recordings are now used up.** A next version needs new recordings for its exam.

## Short trips, second exam: missed one rule again

25 December 2026. A sister version, frozen on 24 December and not changed since, was tested once on 46 other recordings of eight engine families, under [the same three rules](SHORT_TRIPS_RULE.md). **It missed one, so short trips stay out of the app.**

| Rule | Asked for | Came out | |
|---|---|---|---|
| P1 | At least 75% of recordings judged | 80%, instead of 50% | Passed |
| P2 | Short trips raise no more false alarms | 2 of 14 against 2 of 23 | Failed |
| P3 | 10-point loss found on 70% of short trips | 10 of 14, or 71% | Passed |

One recording decides here: with 1 false alarm instead of 2, P2 would have passed, and with 1 fault fewer found, P3 would have failed. So 14 recordings settle little either way. A clear answer needs many more short recordings, and no suitable unopened ones are left in this project.

Code: [expected_nox.py](../experiments/expected_nox.py). Full output: [expected_nox.txt](../experiments/expected_nox.txt). Fingerprints: [expected_nox_hashes.txt](../experiments/expected_nox_hashes.txt). Second exam: [short_trips.py](../experiments/short_trips.py), [output](../experiments/short_trips.txt), [fingerprints](../experiments/short_trips_hashes.txt).
