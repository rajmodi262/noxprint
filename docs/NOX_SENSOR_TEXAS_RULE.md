# The software NOx sensor on Texas: rules written before the results

Written 25 December 2026, while the Texas file was still downloading. Nobody had opened it.

**The question.** The sensor passed its three rules on [Oklahoma](NOX_SENSOR.md), but most of the gain came from two plants, and the lower end of the range was only 1.0%. Does it hold in a second, larger state?

**What stays the same.** The sensor itself. The [code](../experiments/nox_sensor.py) and every setting are the ones locked before Oklahoma. The data is of the same kind: EPA hourly values for 2024, gas turbines without a catalyst, the same conditions for a machine to count. The new [script](../experiments/nox_sensor_texas.py) only makes the big file smaller and adds rule T4. On Oklahoma it gives the same numbers for every machine as the first test.

**Exam.** Texas, once. All machines that meet the conditions count.

| | Rule for the sensor |
|---|---|
| T1 | Mean error over machines at least 5% lower than with the own recent level |
| T2 | At most 10% of machines get an error more than a tenth higher |
| T3 | The 90% range holds for 85 to 95% of the hours on the middle machine |
| T4 | New and harder: the whole 95% range of the gain over plants lies above zero |

**What was known before opening**

- EPA's list of units: 147 gas units without a catalyst in Texas, against 50 in Oklahoma. How many run enough hours was not known.
- Colorado, used to choose the settings, would have failed T4 (range from -0.8%). Oklahoma would have passed it narrowly.
- There are no fault labels here. Nothing in this test is about finding faults.
