# Marine test: rules written before the results

Written 20 December 2026, after reading only file structure, the healthy reference file and the ship data dictionary.
No fault segment had been analysed. The file hash is in `experiments/marine_rule_hashes.txt`.

## What is tested
NOxPrint's idea: compare an engine with its own normal. **Not** its NOx model: this engine has no NOx sensor, so the frozen model cannot be used.

## Part 1. Real faults on a marine diesel (Matsui MU323DGSC, test bench)
13 runs start normal and then have a fault physically created: air filter 4, air cooler 4, turbine 3, cooling water pump 2. The two injector files have no normal part, so they cannot be tested this way.

1. Each run learns its normal from the **first half of its own normal part**. The second half is held back.
2. Readings are averaged over 5 minutes. Each sensor's change is divided by how much that sensor drifts in the normal parts of the **other 12 runs**.
3. The score is the **third largest** change, so at least three sensors must agree. An alarm needs two 5-minute averages in a row above the limit.
4. The limit is the highest score in the held-back normal parts of the **other 12 runs**.
5. Left out on purpose: the filter loss and turbine back pressure sensors (they measure two of the faults directly), all calculated channels, engine speed and brake load (set by the operator), room, fuel and cooling supply temperatures (weather).

| Rule | Pass |
|---|---|
| B1. Fault runs that alarm after the fault starts | at least 10 of 13 |
| B2. Held-back normal parts that alarm | at most 2 of 13 |
| B3. Fault type named correctly from runs at other loads (guessing the most common gives 4) | at least 8 of 13 |

Also reported, no rule: alarms when the fault is watched only as long as the held-back normal part; time to alarm; the same sensors checked against fixed limits (the healthy range in the reference file at the same speed).

## Part 2. Real ship (ARC Gloria main engine, hand-written hourly records)
There are no repair labels, so nothing here can prove a real fault was found.

1. Each cylinder's exhaust temperature is compared with the average of the other five at the same hour.
2. Normal comes from the first 40% of running hours in 2022, the limit from the next 30% (99th percentile), the test is the last 30%. Averages cover 12 running hours.

| Rule | Pass |
|---|---|
| S1. 25 °C added to one cylinder (**simulated**) is found | at least 80% |
| S2. Unchanged averages that alarm | at most 10% |

After that, 2023 to 2025 is shown as a finding to investigate, never as a fault.
