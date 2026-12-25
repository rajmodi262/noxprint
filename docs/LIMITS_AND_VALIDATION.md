# Limits, failures and the next trial

The historical results below describe version 1.3. [Version 1.4 coverage and limits](VERSION_1_4.md).

## The most important limits

- **Most NOx faults here are simulated.** Only three recordings have a real stored catalyst code.
- **The NOx model was tested only on truck engines.** No mtu engine and no running customer engine was tested. Another engine needs its own limit, its own catalyst temperature and its own check at steady load.
- **Finding works better than naming.** On real marine damage, the right fault was named in 6 of 13 and in 11 of 40 runs. Later methods look better, but on runs that had been seen ([engine tests](ENGINE_TESTS.md)).
- **The recall test is not proof of wear.** NOx did not clearly rise with mileage. All recalled engines come from one maker. Later engines of that maker are low, which speaks against a pure maker effect.
- **A high level is not proof of a failure.** 15% of the recordings above the limit failed the official NOx test, against 2% of those below. 4 of the 11 failed recordings were below the limit.
- **Older engines raise more alarms.** The [saved comparison table](../experiments/recall_result.csv) has alerts in 7 of 38 scored comparison recordings from 2011 to 2015. Another 17 were unscored. Version 1.4 flagged 18 of 64 unchanged recordings from the same years, 4 of 27 outside the recalled families ([details](EXPECTED_NOX.md)). A calmer alarm was tried on new recordings, but [too few could be judged](ALARM_LIMIT.md).
- **One dead recording is inside the recall result.** Engine 147 of 2012 reads 0 ppm all day, and its maker called the test invalid. Without it, 31 of 53 engines are above the limit instead of 31 of 54. The app now refuses dead NOx, exhaust and CO2 sensors.
- **Six training engines are probably not diesel.** They behave like gas engines and hold 17% of the training rows. The model stays frozen. They were left out when the limit was set.
- **The trucks are not a random sample.** Their makers tested them, so badly kept ones may be missing.
- **A normal from the recent past has a blind spot.** A slow change becomes part of it.

Twenty-nine rules were locked before their results, and none was dropped. Five more followed on 24 December 2026: [three passed and two failed](EXPECTED_NOX.md). Seven more on 25 December, for [a NOx sensor made of software](NOX_SENSOR.md) tested in two states, all passed. Of six for [a Same Road score](SAME_ROAD.md), tested twice, two passed and four failed. Of three for [a second exam of short trips](EXPECTED_NOX.md#short-trips-second-exam-missed-one-rule-again), two passed and one failed. Everything else was looked at later. Among twenty useless things checked at the usual 5% level, one will look real by chance. So treat the shortlist, the ship's cylinders, the weather and the tables below as ideas.

## What a worse recording does

The frozen model on the 61 sealed engines (`experiments/robustness.txt`). They had been opened before, so this is not a new test.

| Change to the recording | Nothing added | 5-point loss | 10-point loss | Trips judged |
|---|---|---|---|---|
| None | 1% | 57% | 80% | 61 |
| 10% of NOx readings missing | 1% | 59% | 81% | 55 |
| 40% of NOx readings missing | | | | 0 |
| Noise of 2 ppm | 1% | 57% | 77% | 61 |
| Noise of 10 ppm | 0% | 23% | 51% | 61 |
| Sensor reads 5 ppm too high | 2% | 63% | 82% | 61 |
| Sensor reads 20% too low | 0% | 47% | 75% | 61 |
| CO2 flow reads 20% too high | 1% | 59% | 81% | 61 |
| NOx arrives 10 s late | 2% | 64% | 84% | 58 |
| NOx saved only every 5 s | 0% | 60% | 83% | 61 |

## Harder faults

Same engines and model, with faults that it was not trained on (`experiments/harder_faults.txt`).

| Fault added | Checks flagged | |
|---|---|---|
| Catalyst loses 15 points | 82% | |
| Catalyst loses 20 points | 73% | **Less than at 15.** 27% of the flagged checks are called drift |
| Loss strongest in cool exhaust, 5 and 10 points | 57%, 80% | Same as an even loss |
| 10 points, on and off every 10 minutes | 13% | Mostly missed |
| 10 points, 5 minutes in every 30 | 2% | Missed |
| Sensor slowly reads too low, 10% each hour | 0% | Missed |
| Dead sensor that flickers by 2 ppm | 6% | Mostly missed |
| 10-point loss, sensor 20% or 50% too low | 72%, 40% | The low sensor hides a part |
| 10-point loss and drift of 30 ppm per hour | 89% | Named drift in 95%, so the loss stays hidden |
| 10-point loss and a stuck sensor | 100% | Named stuck |
| CO2 flow or exhaust temperature stuck during the trip | 4%, 1% | Missed. Stuck all day is refused |
| Fault repaired during the trip | 0% | 90% show a lasting drop. The folder table adds a note when the level halves |

Not covered, because there is no open data: a leak before the sensor, dirt on it, a sensor that also reads ammonia, and poor DEF as its own class.

## Where it fails

| Failure | How often | What to do |
|---|---|---|
| 5-point loss missed completely | 10 of 61 engines. 8 of them make little NOx, so a loss adds little | Compare several trips |
| One engine family never flagged at 5 points | 3 of 3 engines in JPCRH12.9M01. Cause unknown | Do not rely on NOxPrint for it |
| Alarm with nothing added | 4 engines, 1 to 17% of their checks | Look at load and route, then repeat the trip |
| Drift called "less NOx removed", or the other way | 7% and 10% of flagged checks | Check the sensor before changing parts |
| Very clean engine called "sensor stuck" | 1 of 135 trips | Compare with an earlier trip |
| Trip not judged | 16 of 77 engines, too short or too cold | Record at least 93 continuous warm minutes |
| Fault was there from the first minute | Not seen by the check during a trip | Look at the comparison with other engines |

Two samples show failures on purpose: Engine B raises an alarm with nothing added, and drift on Engine D gets the wrong name.

**Weather.** Of 135 judged recordings with weather readings, 7 raised an alarm: 0 of 11 up to 10 °C, 4 of 50 up to 25 °C and 3 of 74 above. Height, climbing and water in the air showed no clear effect (`experiments/weather.txt`). Seven alarms are too few to see a small one.

## How to test it on real engines

1. **Agree the truth first.** A fault counts only when a repair record, a bench test or a second analyser confirms it.
2. **Choose engines before looking at results:** at least 30 with a confirmed fault and 100 without. With 30, a measured 80% has a range of about 61 to 92.
3. **Freeze the model, the limits and the pass rules.**
4. **Keep people blind.** Whoever confirms the fault must not see the NOxPrint result.
5. **Run it beside the current process,** so it changes no repair decision.
6. **Rules to propose:** at least 60% of faults found, at most 10% of healthy engines flagged, the right pattern in at least 70% of the faults found.
7. **Stop** if it would have delayed any safety-related repair.

A [lab sheet](<sheets/Engine lab sheet.pdf>) describes a smaller first trial. What daily use would need is in [another document](IN_SERVICE.md).
