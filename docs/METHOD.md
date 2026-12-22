# Method

Original 1.3 benchmark. [Current 1.4 evaluation](VERSION_1_4.md). Words, symbols and features are explained in [the reference](REFERENCE.md).

**Question.** Can one tailpipe NOx sensor show that an engine's emission control has changed, and tell a catalyst change from a sensor fault, better than one fixed limit for all engines?

## Data

EPA manufacturer-run in-use tests of trucks, one reading per second.

| | 2016 | 2018 | 2019 + 2021 (sealed) |
|---|---|---|---|
| Trips | 46 | 41 | 78 |
| Hours | 412 | 321 | 620 |
| Readings used after cleaning | 55% | 56% | 50% |

1. Check every column name and unit. A wrong unit stops the file.
2. Leave out seconds with a missing NOx mass, CO2 mass or exhaust temperature. Nothing is filled in.
3. Leave out cold driving, filter cleaning and analyser checks.
4. Keep negative NOx readings (6.5%). They come from the analyser's offset, and deleting them would raise every average.
5. Keep impossible temperatures, but test them. Four trips contain 1,775 °C, and removing those seconds changes no result.

## From readings to a score

For each five-minute window, moved one minute at a time: `ratio = grams of NOx ÷ kilograms of CO2`. CO2 follows the fuel burned, so hard and light driving can be compared. Comparisons use `log(ratio + 0.05)`, so twice and half the usual level are equally far away.

| Setting | Value | Reason |
|---|---|---|
| Window | 5 min | Long enough to pass over gear changes and hills |
| Look back | 30 usable windows, at least 34 min | Best balance in `experiments/persistence.py` |
| Least data | 89 windows | At the minimum, 44 to learn, 40 to check and 5 skipped between them |

**Cold-Start Key.** A cold catalyst removes little NOx, so cold driving stands in for the missing sensor before the catalyst: `efficiency = 1 − ratio at 250 to 400 °C ÷ ratio at 100 to 175 °C`. This assumes that the engine makes the same NOx per CO2 hot and cold, which is only roughly true.

**Model.** Twenty features describe each group of 30 usable windows. A `HistGradientBoostingClassifier` (150 rounds, learning rate 0.06, 12 leaves, L2 = 5) judges them. Each truck and fault type has the same total weight.

**Training faults.** Less NOx removed (1.5 to 15 points), sensor drift (5 to 60 ppm per hour) and a stuck sensor. All readings are then rounded to 1 ppm, with or without a fault.

## How it was tested

Whole engine families were held out in cross-validation. 2016 and 2018 were used for all choices. 2019 and 2021 were opened once, after freezing.

Other models on held-out families, each at 5% false flags (`experiments/baselines.txt`, `next_model.txt`):

| Found, % | 5-point loss | 10-point loss | Drift 10 ppm/h | Stuck |
|---|---|---|---|---|
| Random forest | 56 | 69 | 82 | 86 |
| **Gradient boosting (used)** | **51** | **63** | **78** | **89** |
| Same, without the absolute level | 56 | 72 | 86 | 70 |
| Gaussian process | 47 | 60 | 67 | 44 |
| Logistic regression | 25 | 65 | 58 | 73 |
| Own normal only | 33 | 55 | 45 | 9 |
| Fixed limit | 8 | 22 | 19 | 11 |
| Isolation forest, no fault examples | 5 | 6 | 9 | 9 |

Five seeds gave 49 to 51%, and tree size changed little. More trucks helped most: 34% with a quarter of them, 51% with all (`experiments/sensitivity.txt`).

## Results on 61 sealed engines

The table uses the frozen operating thresholds. The first two pass rules in the original script instead compare methods after matching their unchanged flag rates to 5% on this group. This second comparison uses information from the evaluation group. With frozen thresholds the five-point gain over the fixed limit was 51 percentage points, with a reported 95% interval of 40 to 62 points.

Ranges come from drawing engines again 5,000 times (`experiments/more_results.txt`).

| Fault added | Checks flagged | 95% range | ROC AUC | Engines with any alarm |
|---|---|---|---|---|
| None | 0.6% | 0 to 1.3 | | 7% |
| 2-point loss | 16% | 10 to 23 | 0.854 | 44% |
| 5-point loss | 57% | 47 to 67 | 0.967 | 84% |
| 10-point loss | 80% | 73 to 87 | 0.988 | 98% |
| Drift 10 ppm/h | 84% | 79 to 88 | 0.990 | 100% |
| Drift 30 ppm/h | 98% | 95 to 100 | 0.999 | 100% |
| Stuck | 97% | 92 to 100 | 0.997 | 97% |

- **The sealed engines were easier.** At 5% false flags the model finds 81% of 5-point losses on them, against 51% on the older trucks. For an older fleet, expect the lower number.
- **Precision depends on how common faults are.** If 1 check in 100 has a 10-point loss, 59% of flagged checks are right. At 20 in 100 it is 97%.
- **What drives the model.** Shuffling the share of repeated readings costs 0.139 of ROC AUC, the lowest readings 0.068, and any other feature at most 0.02.
- **The score is not a probability.** Between 0.1 and 0.5 it is too high. Correcting it did not help.
- **The size of a loss is not shown.** It can be estimated to about 1 point, but a range made to hold 90% of cases held only 82 to 93%.

## Comparing engines with each other

[Recall study follow-up and trip counts](RECALL_NOTES.md)

The app also takes the NOx per CO2 at 250 to 300 °C. The limit of 0.5942 g/kg is the 95% point of 146 diesel engines. It was tested on 115 recordings of 2011 to 2015, with [rules written first](RECALL_TEST_RULE.md):

| Rule | Result | |
|---|---|---|
| A recalled engine is higher than another in at least 70% of pairs | 91%, range 81 to 97 | Pass |
| At least 25% of recalled engines are above the limit, and twice the share of the others | 31 of 54 against 1 of 41 | Pass |
| NOx rises with mileage in recalled families | Rank correlation 0.08, range -0.19 to 0.35 | **Fail** |

## Forecast

**Historical protocol.** This section describes version 1.3. Adjacent five-minute windows could share raw readings across the forecast boundary and the elapsed horizon could vary. The 1.4 evaluation requires every target window to lie fully inside the next 30 elapsed minutes. See [the new results](VERSION_1_4.md#forecast).

The middle level of the next half hour, checked on 47 sealed engines (`experiments/forecast.txt`). Error in log units, 0.10 is about 10%:

| | No fault | Average of 3 faults |
|---|---|---|
| Same as the last half hour | **0.229** | 0.610 |
| Straight trend | 0.359 | 0.588 |
| **NOxPrint** | 0.258 | **0.399** |

With a growing fault it is about 35% better than a simple guess. When nothing changes, the simple guess is slightly better. The 80% range held 85% of the values.

## Marine engines

There is no NOx sensor in those files, so each reading is compared with the engine's own normal part. On the ship, each cylinder is compared with the other five in the same hour, because speed, load and weather move all six together. The later method takes the 5 most similar of the last 60 hours as the normal. Results are in [engine tests](ENGINE_TESTS.md), and each script in `experiments/` writes a text file with a similar name.

## Time and MATLAB

| Step | Cost for n readings | How |
|---|---|---|
| Window totals | O(n) | Running totals, one subtraction for each window |
| Largest of the last k | O(n) | A queue that each reading enters and leaves once. A tested example, not used by the app |
| Middle of the last k | O(n log n) | Two heaps with late deletion |
| Match event times | O(a + b) | Two pointers on sorted lists |

With windows of about 30 readings, plain sorting is faster than the heaps (`experiments/speed.py`).

The MATLAB code gives the same score and forecast as Python: 6,519 numbers from 22 trips, largest difference 5.3e-13. It ran in GNU Octave 11.3, and both MATLAB test files also passed in MATLAB R2026b (MATLAB Online, 21 Dec 2026).
