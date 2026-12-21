# Engine tests

Every test on engines other than the trucks. They have no public NOx data, so they test one idea, an engine against its own normal, and not the NOx model.

Every rule was written before its result was known: [first rules](MARINE_TEST_RULE.md), [later rules](MORE_ENGINES_RULE.md), [unseen runs](UNSEEN_ENGINE_RULE.md), [the ship's later years](SHIP_LATER_YEARS_RULE.md). "Later" means changed after seeing the data. It shows what is possible and is **not a new test**.

| Engine | Faults | Result | Later |
|---|---|---|---|
| Marine diesel, test bench | Real damage, 13 runs | Found 10, after 35 minutes in the middle case. 2 of 13 normal parts alarm. Right part named in 6. **Fail** | 13 of 13 named, with one physical sign for each part. 3 of 13 normal parts alarm |
| Same engine, blocked injector | Real damage, 2 unseen runs | Right cylinder at 9 of 9 loads, no alarm on 26 other parts. Pass | |
| Second marine diesel, L6160 | 10 faults, 40 short snapshots | Found 39. Right system in 22, right fault in 11. **Fail** | Shortlist, see below |
| Petrol engine, Linköping University | Sensor errors, 18 runs | Found 17, named 14. Pass. 16 of 19 fault-free parts alarm. **Fail** | 17 named and 2 of 18 fault-free parts alarm, with a normal from both driving cycles |
| Navy ship, hourly rounds | Simulated +25 °C on one cylinder | Found 14%. No false alarm. **Fail** | 38% against the recent past. New exam with its own rule, **fail** |
| Same rounds, averages of one day, 2023 and 2024 | Simulated +25 °C on one cylinder | Found 98% and 97%, 0% and 5% false alarms. Pass. The method was built on 2022 only | |
| Navy ship, sensors | Simulated +25 °C | Found 6%. **Fail** | 93% against the recent past |
| Two ship generators | Simulated 10% lower oil pressure | All found, 1% and 4% false alarms. Pass | |
| 5,045 Scania trucks | Real repairs of one unnamed part | ROC AUC 0.715. The top 5% have 3.4 times the average repair rate. Pass. A truck's own past adds nothing sure. **Fail** | |

![Results on each engine, and the NOx level of mtu engines](pictures/more_engines.png)

## Why nine rules failed, and what came of it

A failed rule stays failed. A better method counts only when it passes a new rule on recordings that it has never been run on.

| What failed | Why | State |
|---|---|---|
| Ship, +25 °C in the hand-written rounds, twice | Averages of 12 rounds were too noisy, because the crew rounds and repeats numbers | **Solved for sudden changes.** One day of rounds passed a [new exam](../experiments/ship_later_years.txt) |
| Ship, +25 °C with sensors | September is a poor normal for December | 93% against the recent past, on seen data. Needs a new season |
| Petrol engine, false alarms | Its normal was learned in one driving cycle and is wrong by up to 9% in the other | [Cause found](../experiments/second_engine_quiet.txt). With both cycles 2 of 18 instead of 15, on seen data |
| Marine diesel, naming | Two important sensors were left out on purpose | 13 of 13 with one sign for each part, on seen data |
| Second marine diesel, naming, two rules | Six of ten faults look almost the same with these sensors | Not solved. A shortlist or "cannot tell" is the honest answer |
| Trucks, own past | The gain is real in development (+0.024) but too small to prove in the test (+0.007) | Stays. A result, not a defect |
| Recall, NOx rises with mileage | Engines of one family differ more than mileage explains | Stays. A result, not a defect |

The ship method still has limits. It finds 7% and 13% of changes of 15 °C, and 71% and 73% of changes that grow to 25 °C over ten days of running.

## How sure are these small tests?

The range holds the true rates that fit the result (95%, Wilson method). Runs on one engine resemble each other, so the real ranges are wider.

| Result | Counted | 95% range |
|---|---|---|
| Marine diesel, found | 10 of 13 | 50 to 92% |
| Marine diesel, named | 6 of 13 | 23 to 71% |
| Second marine diesel, found | 39 of 40 | 87 to 100% |
| Second marine diesel, named | 11 of 40 | 16 to 43% |
| Shortlist, right fault in the answer | 17 of 18 | 74 to 99% |
| Petrol engine, found | 17 of 18 | 74 to 99% |
| Petrol engine, false alarm | 16 of 19 | 62 to 94% |
| Fleet, repairs in the top 5% | 9.5% of 252 | 6.0 to 13.1% |

## What to know about each test

**Marine diesel.** The two sensors that measure the filter and the turbine directly were left out, to make the test hard. Three of four blocked filters were then missed. Watched only as long as the normal part, 5 of 13 faults were found.

**Blocked injector.** One blocked hole lowers the peak pressure of cylinder 3 by about 6%, two by about 14%. The alarm starts at 3.3%. The authors had already said which cylinder it was, and the 26 quiet parts were known before the rules were locked.

**Second marine diesel.** Six of the ten faults lose 19 to 48% of the power and look almost the same. The files hold 15 rows for each run, not the 36,000 that the paper describes, so this says nothing about how early a fault is found. The later [shortlist](../experiments/fault_shortlist.txt) says "cannot tell" in 22 of 40 runs and holds the right fault in 17 of its 18 answers.

**Navy ship.** Between 2024 and 2025 cylinder 4 moved by +25 °C against the others, cylinder 6 by -24 and cylinder 1 by -16. At most 0.1% of rounds passed the navy's fixed limit. There are no repair records, so this is a reason to look and not a fault. The sensors also held one real failure: cylinder 3 read 600 °C for 46 minutes, while the others read 100 to 402 °C.

**Fleet.** Checking 252 trucks finds 24 repairs, 17% of all that are coming. One repair found early must save more than **10.5 times** the cost of a check.

**Generator outages.** US nuclear plants reported 305 failures of 242 emergency generators in ten years: 13 in 100 each year, 33.9 hours on average. [The calculator](<../business/Downtime calculator.xlsx>) uses these figures with your own costs.

**mtu engines.** No open running data was found. [Official type tests](../experiments/mtu_engines.txt) of 16 engine models show the healthy level. The 20V4000G94S emits 0.77 g of NOx per kg of CO2 with a catalyst and 7.35 without. NOxPrint's truck limit of 0.59 would call this healthy engine too high, so an mtu engine needs its own limit.

![The ship engine in the app and the reports](pictures/ship_engine.png)

The 3D ship engine is an illustration made for this project. The maker of the ship's engine is not known. Sources of all data: [earlier work](PRIOR_WORK.md#data-from-others).
