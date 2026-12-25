# Expected NOx and short trips: rules written before the results

Written 24 December 2026, before either method was built.

**Question 1.** Does a model of the NOx that an engine should make at its present load and temperature find the same faults with fewer false alarms?

**Question 2.** Can recordings that version 1.4 refuses be judged without more false alarms?

## Data

- **To build and tune:** the 2016 and 2018 recordings, with whole engine families left out.
- **Exam:** the 2011 to 2015 recordings, 17 engine families, none of them in the building set. They are opened for this test once, after the models and limits are frozen.
- **Not fully fresh:** the frozen 1.3 model has already been run on the exam recordings with nothing added (7 alarms in 38 scored comparison recordings), and their NOx levels were compared. No fault was ever added to them. All faults in this test are simulated.
- The 2019 and 2021 recordings are not used. They have been opened too often.

## Methods

- **A, today's features:** the 20 features of version 1.4, its split, its 30-window checks and its gap rules. Trained again in the same way as B, so that only the features differ. The frozen app model is shown beside it.
- **B, expected NOx:** A plus features of the gap between measured and expected NOx. The expected value comes from load, temperature, their recent history and, where recorded, power, boost, speed, intake and coolant. NOx itself is never an input.
- **B, few signals:** the same with only exhaust temperature and CO2 flow, because the CSV import has no others.
- **C, short trips:** only for recordings that A cannot judge. A shorter normal, a shorter check, and an own level that is pulled towards the expected level while there is little data.

Each limit is set on the building set, with families left out, so that 2% of unchanged checks are flagged, trucks weighted equally. The limits are frozen before the exam.

## Pass rules on the exam

| | Rule |
|---|---|
| E1 | B flags at least 5 points more of the checks with a 5-point loss than A, and the 95% range of the difference, drawing engine families, is above zero |
| E2 | B raises an alarm on no more unchanged recordings than A |
| E3 | A and C together judge at least 75% of the recordings |
| E4 | Among unchanged recordings judged by C, the share with an alarm is not higher than the share for A |
| E5 | C raises an alarm on at least 70% of its recordings with a 10-point loss |

B enters the app only if E1 and E2 both pass. C enters only if E3, E4 and E5 all pass. B with few signals is reported but has no rule. A failed rule stays failed and is published.

## Changed after building, before the exam

24 December 2026. No exam recording had been windowed or scored for this test. The first version's fingerprint stays in `experiments/expected_nox_hashes.txt`.

1. **B now means B with few signals.** With families left out it found more than the version with every signal, and it works with a CSV file. The version with every signal is reported without a rule.
2. **E1 is stricter.** Many of A's scores are tied, so its limit gave 0.9% of unchanged checks instead of 2%, which would favour B. So B must also find at least 5 points more than A when both flag exactly 2% of the unchanged exam checks.
3. **Each version is the mean of three models,** each trained on every third check. This applies to A as well.

Expected before the exam, from the building set at 2% false flags: 5-point loss A 22%, B 30%. The expected level hardly helps short trips.
