# NOxPrint on one page

**Problem.** A catalyst removes most of a diesel engine's NOx, two harmful gases. When the catalyst or the NOx sensor slowly gets worse, a fixed limit often misses it, because every engine has a different normal level.

**Idea.** Compare each engine with itself. The first half of a trip shows what is usual. The second half is checked every minute for a lasting change. The result says which pattern fits: less NOx removed, a drifting sensor or a stuck sensor. The engine is also compared with 146 others at the same exhaust temperature.

**What was tested.** The rules were written before the results. 20 of 29 passed and 9 failed.

| Test | Result |
|---|---|
| 61 truck engines never seen before, simulated 5-point catalyst loss | 57% of version 1.3 checks flagged, against 6% with a fixed limit. With nothing added: 1% |
| 54 engines from families recalled for worn catalysts | 57% above the limit, against 2% of 41 others. This does not prove that one engine was bad |
| Marine test engine with 13 real faults | 10 found, 2 of 13 normal parts raised an alarm. Only 6 named correctly: **failed** |
| Same engine, two blocked injectors never opened before | Right cylinder at all 9 load steps, no alarm on 26 other parts |
| Second marine diesel, 40 short runs | 39 found, right fault named in only 11: **failed** |
| Navy ship in service, simulated change | 14% found with hand-written rounds, 6% with sensors: **failed**. A better method then found 97% in two later years, with its own rule: passed |
| 5,045 trucks with real repair records | The 5% with the highest scores have 3.4 times the average repair rate |

The engine tests without NOx data test the idea, not the NOx model.

[Version 1.4 results](VERSION_1_4.md) use stricter continuity checks and a revised forecast.

**What a person gets.** A technician gets one sentence on what changed and what to check first. An engineer gets the charts behind it and a forecast for the next half hour. An analyst gets one table for a whole folder of trips.

**What it needs.** A Windows PC, and one reading per second of NOx, CO2 and exhaust temperature. No internet and no licence.

**What it does not show.** No mtu engine was tested. The truck limit of 0.59 g of NOx per kg of CO2 would be wrong for a healthy 20V4000 with a catalyst, which has 0.77 in its official type test. Each engine type needs its own limit and its own test.

**When it pays off.** In the truck fleet, one repair found early must save more than 10.5 times the cost of a check. No saving has been measured.

**The next step.** Run NOxPrint beside the current process on 30 engines with confirmed faults and 100 without. The plan is in `LIMITS_AND_VALIDATION.md`, and `business/Downtime calculator.xlsx` takes your own costs.
