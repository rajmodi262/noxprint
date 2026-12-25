# A NOx sensor made of software: passed in two states

25 December 2026. When a NOx analyser is silent for a day, how well can software say what it would have read? Tested twice, each time once, under rules locked before opening the file: [Oklahoma](NOX_SENSOR_RULE.md), then [Texas](NOX_SENSOR_TEXAS_RULE.md) with the sensor unchanged. **The error was 22% lower both times.** The readings are real, and nothing is simulated.

| | Oklahoma | Texas |
|---|---:|---:|
| Machines, plants | 23, 10 | 73, 30 |
| Hours judged | 83,781 | 305,998 |
| Error with the machine's own recent level | 6.47% | 8.28% |
| **Error with the sensor** | **5.01%** | **6.45%** |

| Rule | Needed | Oklahoma | Texas | |
|---|---:|---:|---:|---|
| S1. Error lower than with the machine's own recent level | 5% | 22.6% | 22.0% | Pass |
| S2. Machines made worse by more than a tenth | at most 10% | 0% | 0% | Pass |
| S3. The 90% range holds, middle machine | 85 to 95% | 90% | 89% | Pass |
| T4. The whole 95% range of the gain over plants lies above zero | above 0 | 1.0 to 37.6%, not a rule yet | 12.3 to 30.2% | Pass in Texas |

## How it works

1. **Own recent level:** the middle of the last 168 readings that are at least 24 running hours old.
2. **Model:** a forest that learns only from this machine's past how load, heat and time since the start move its NOx.
3. **Self-check:** every 250 hours the sensor looks at which of the two was closer lately, and mixes them accordingly.

It is the idea behind NOxPrint, compare an engine with its own normal, on other machines and with a real reading to check against.

## What it does not show

- **The gain comes from about half of the machines.** In Texas 39 of 73, in 18 plants, improved by more than a tenth. The other 34 stayed about the same (5.66% and 5.57%). In Oklahoma it was 10 of 23, eight of them in two plants.
- **One Texas plant with very uneven NOx gives over a third of the gain.** Without that plant the error is 17% lower instead of 22%. This was looked at afterwards.
- **The 90% range needs time.** Of 12 Texas machines with fewer than 1,000 judged hours, eight held it for less than 85% of the hours, the worst for 47%.
- **The self-check adds safety more than accuracy.** The model alone reached 5.11% in Oklahoma and 6.55% in Texas, but it made 12 Texas machines worse by more than a tenth. The sensor made none.
- **It finds no faults.** The data has no fault labels. And because the sensor follows the machine, a slow change becomes part of its normal.
- **It learns nothing from other plants.** A model taught by other plants was worse than no model. A new machine needs 500 running hours first.
- **Only turbines without a catalyst.** With a catalyst, the published rate hardly moves in its three decimals.
- **It is not in the app.** These are gas turbines in power plants with hourly values, not truck engines with one reading per second.

## The same idea on one turbine over five years

UCI gas turbine, learned from 2011 to 2013, checked on 2014 and 2015. These years had been looked at before, so this is **not** a locked test.

| | Mean error, mg/m³ |
|---|---:|
| Model, never corrected | 10.89 |
| Own recent level only | 5.40 |
| Model and own normal | 3.64 |

The best published test error found for this split is 7.27 ([Kaya and others, 2019](https://journals.tubitak.gov.tr/elektrik/vol27/iss6/53/)). It is not a fair race: that model never saw a reading from the test years, and this one uses readings that are at least 24 rows old. The rule file names 10.78 and 3.56, from an earlier setting of the forest.

Code: [nox_sensor.py](../experiments/nox_sensor.py), [nox_sensor_texas.py](../experiments/nox_sensor_texas.py). Output: [Oklahoma](../experiments/nox_sensor_exam.txt), [Texas](../experiments/nox_sensor_texas.txt), [development](../experiments/nox_sensor_dev.txt), [turbine](../experiments/nox_sensor_turbine.txt). Fingerprints: [first test](../experiments/nox_sensor_hashes.txt), [Texas](../experiments/nox_sensor_texas_hashes.txt). Data: [EPA power plant files](https://campd.epa.gov/data/bulk-data-files) (hourly, 2024, Colorado, Oklahoma and Texas) and [UCI](https://doi.org/10.24432/C5WC95) (CC BY 4.0).
