# Same Road score: failed twice, not used

25 December 2026. Can the effect of the road be taken out of a truck's NOx, so that trucks can be compared fairly? Tested once on 91 recordings from 2017, 2019 and 2021, 20 engine families the model had never seen, under [rules locked before](SAME_ROAD_RULE.md). **It hardly helped, and a [second try](#second-try-on-older-trucks-failed-as-well) on older trucks failed too. The score does not enter the app or the Power BI report.**

| Rule | Needed | Result | |
|---|---:|---:|---|
| R1. Gap between cool and hot driving of one truck gets smaller | 15% | 2% (1.21 times before and after) | **Fail** |
| R2. Mean change over three ways of cutting a trip, whole range below zero | below 0 | -0.021 (-0.051 to 0.002) | **Fail** |
| R3. Recordings with a gap more than 1.1 times larger | at most 25% | 8% | Pass |

On the 185 older recordings used to build it, the gap had fallen from 1.40 to 1.26 times.

## Why, as far as the data shows

This part was looked at after the exam, so it explains and proves nothing.

- **There was less to remove.** Exhaust below 200 °C went with 2.0 times the NOx per CO2 of 250 to 300 °C in the older recordings, and with 1.38 times in the exam ones. These are different trucks and routes, so the year alone may not be the reason.
- **The model learned mostly from older trucks** and took their stronger effect with it. Trained on 2016 and 2018 only, it would have made the gap 11% smaller, still below the 15% asked for.
- **It helps where the gap is large.** In the third of recordings with the largest gap it went from 1.65 to 1.53 times. In the third with the smallest it grew from 1.09 to 1.11. Part of that difference is chance, because extreme values tend to move back.

## Second try, on older trucks: failed as well

Same day, under [new rules locked before opening the files](SAME_ROAD_OLDER_RULE.md). Nineteen variants were compared on the opened recordings, and none helped the newer trucks. So a more careful version, which takes out half of the effect, was tested once on older trucks only: 42 recordings from eight EPA workbooks of 2011 to 2015 that had never been opened.

| Rule | Needed | Result | |
|---|---:|---:|---|
| O1. Mean gap gets smaller | 10% | 3% (1.32 to 1.31 times) | **Fail** |
| O2. Mean change, whole range below zero | below 0 | -0.010 (-0.029 to 0.008) | **Fail** |
| O3. Recordings with a gap more than 1.1 times larger | at most 15% | 5% | Pass |

On seen recordings of the same years it had been 17% smaller, and three of 18 engine families gave most of that. The new families did not behave like those three. The typical cool/hot gap did fall from 1.29 to 1.20 times, but the slow/fast gap grew from 1.18 to 1.22, and neither was the rule. One of the 47 recordings was lost because two trips of one truck carry the same name, and four were too short.

**The idea stops here.** A third version would need another group of new recordings and a reason to expect more.

## What stays useful

- **The plain number is already steady.** On the 42 new recordings, the order of trucks was nearly the same in both halves of their trips without any model (rank agreement 0.92 to 0.95).

- **A raw comparison of two newer trucks carries an error of about 1.2 times** from the driving alone. A smaller difference between two trucks says little.
- **A good result on old data was not enough.** Without the locked exam, "32% smaller" would have stood in this project.
- The exam recordings had been opened earlier for the fault alarm. They are now used up for this question too.

Code: [same_road.py](../experiments/same_road.py). Output: [exam](../experiments/same_road_exam.txt), [seen data](../experiments/same_road_dev.txt), [the look afterwards](../experiments/same_road_why.txt), [score of each recording](../experiments/same_road_scores.csv). Fingerprints: [same_road_hashes.txt](../experiments/same_road_hashes.txt).

Second try: [same_road_older.py](../experiments/same_road_older.py), [exam](../experiments/same_road_older_exam.txt), [seen data](../experiments/same_road_older_dev.txt), [fingerprints](../experiments/same_road_older_hashes.txt).
