# More engines: rules written before the results

Written 20 December 2026, after the first marine test failed two rules (fault names, and a simulated change on the ship).
Only file names, column names and the first rows of the new files had been read. File hashes are in `experiments/more_engines_hashes.txt`.

## Part 1. Second test engine: Linköping University, turbocharged petrol engine
38 runs with a fault that starts after about 120 seconds, in two driving cycles. Sensor faults are made in the engine controller (a reading is multiplied by 0.85 to 1.15). Leaks are real 4 mm and 6 mm holes.

- The method is developed on the WLTP runs. The FTP-75 runs (18 with a fault, 1 without) stay closed until the script is hashed, and are opened once.
- Normal is learned only from fault-free WLTP runs of the same engine.

| Rule | Pass |
|---|---|
| L1. FTP-75 runs with a fault that alarm after it starts | at least 14 of 18 |
| L2. FTP-75 parts without a fault that alarm (the first 120 s of 18 runs, and the whole fault-free run) | at most 2 of 19 |
| L3. The right sensor is named | at least 12 of 18 (guessing gives 6) |

## Part 2. The ship again, with sensors instead of hand-written rounds
ARC Gloria, September to December 2025, one reading per second. Same plan as rules S1 and S2: normal from the first 40% of running time, limit from the next 30% (99th percentile), test on the last 30%. Averages cover one running hour. The only other change: each cylinder's gap is first corrected for engine speed, with a straight line fitted on the normal part.

| Rule | Pass |
|---|---|
| S3. 25 °C added to one cylinder (**simulated**) is found | at least 80% |
| S4. Unchanged averages that alarm | at most 10% |
| G1. On each of the two generators, 10% lower oil pressure (**simulated**) is found | at least 80% on both |
| G2. Unchanged generator averages that alarm | at most 10% on both |

For the generators, oil pressure is first corrected for oil temperature, with a straight line fitted on the normal part. Also reported, no rule: do the sensors agree with the hand-written rounds, and do they show the same cylinders out of line?

## Part 3. Real repairs on a fleet: Scania Component X
Real repair records of one unnamed engine component on about 33,000 trucks. The method is built on the training and validation files. The test labels are opened once, after the script is hashed. "Repair soon" means classes 1 to 4: a repair within 48 time steps.

| Rule | Pass |
|---|---|
| C1. ROC AUC for "repair soon" on the test trucks | at least 0.65 |
| C2. Share of repairs among the 5% of trucks with the highest score, against the fleet average | at least 2 times |
| C3. Comparing a truck with its own past adds to the AUC | 95% range above 0 |

## Part 4. Marine fault names, second method
The 13 marine runs have been seen, so this is an improvement and **not a new test**. It is reported as such. The new method uses one physical sign for each part. No fault run is used to learn the signs.

## Part 5. mtu engines
EPA certification results filed by MTU and Rolls-Royce Solutions America. These are official type-test results, not recordings. They can show what NOx level is normal for an mtu engine. They cannot show a fault.

## Left out
EngineFaultDB: its rows have no time and no run number, so an engine cannot be compared with its own past.

## Added after S3 failed, before the next result
Rule S3 failed: September is a poor "normal" for December. The new method compares an hour with the most similar hours of the recent past (nearest in speed and heat). How far back and how many hours is chosen only on the 40% to 70% part, by the lowest limit. It had been tried on the last 30% of the sensor data, so that result is a second look.

Its new exam is the hand-written record of 2022, the data on which rule S1 failed. The method had not been run on it when this was written. Settings come from the sensor data and do not change; a block is 12 rounds, as in S1.

| Rule | Pass |
|---|---|
| S5. 25 °C added to one cylinder (**simulated**) is found in the hand-written rounds | at least 80% |
| S6. Unchanged blocks that alarm | at most 10% |
