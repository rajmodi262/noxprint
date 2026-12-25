# A NOx sensor made of software: rules written before the results

Written 25 December 2026. The Oklahoma file had been downloaded, and not opened.

**The question.** When a NOx analyser is silent for a day, can software say what it would have read? Hourly data of US power plants from EPA for 2024, gas turbines **without** a catalyst, full running hours with a measured NOx rate (lb/mmBtu). A machine needs 1,000 such hours and a middle rate of at least 0.02.

**Three estimates, none using a NOx reading from the last 24 running hours**

- **Own recent level:** the median of the 168 readings before that. No machine learning. This is the one to beat.
- **Model:** a forest taught only by this machine's own past, moved to its recent level.
- **Sensor:** the mix of the two that did best on this machine's last 1,000 hours. The mix is chosen again every 250 hours.

**Exam.** Oklahoma, once. All machines that meet the conditions count.

| | Rule for the sensor |
|---|---|
| S1 | Mean error over machines at least 5% lower than with the own recent level |
| S2 | At most 10% of machines get an error more than a tenth higher |
| S3 | The 90% range holds for 85 to 95% of the hours on the middle machine |

**What was known before opening**

- Everything was chosen on Colorado: 22 machines in 11 plants, error 4.55% instead of 4.98%, which is 8.6% lower. Most of that comes from one plant. The range over plants includes zero, so S1 can fail.
- A model taught by *other* plants was tried first and was worse than the own recent level (8.8% against 6.4%). It was dropped.
- The first plan used turbines **with** a catalyst in Connecticut, Massachusetts and New Jersey. In Connecticut their rate stood at 0.006 or 0.007 nearly all year, so there was nothing to estimate. Massachusetts and New Jersey were never opened.
- On the UCI gas turbine the same idea cut the error from 10.78 to 3.56 mg/m³. Its test years had been seen, so that is not an exam.
- There are no fault labels here. Nothing in this test is about finding faults.
