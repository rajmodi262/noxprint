# Words, symbols and features

Version 1.4. [Timing and eligibility](VERSION_1_4.md).

## From file to alarm

```mermaid
flowchart TD
    A[File: one reading per second] --> B{Columns and units known?}
    B -- no --> X[Say what is missing]
    B -- yes --> C{Does every sensor move?}
    C -- no --> Y[Name the dead sensor]
    C -- yes --> D[Leave out cold driving, filter cleaning and sensor checks]
    D --> E[Five-minute windows: g of NOx per kg of CO2]
    E --> F{At least 89 windows?}
    F -- no --> Z[Not enough data, with the reason]
    F -- yes --> G[First half: this engine's normal]
    F -- yes --> H[Second half: 20 features per eligible 30-window group]
    G --> H
    H --> J{Valid 34 to 45 minute group?}
    J -- no --> Z
    J -- yes --> I{Score above frozen threshold?}
    I -- no --> N[No unusual pattern found]
    I -- yes --> P[Alarm: name the pattern and what to check]
    E --> Q[At 250 to 300 °C: compare with 146 other engines]
```

## Words

| Word | Meaning |
|---|---|
| NOx | NO and NO2, two harmful gases from a hot flame |
| SCR | Selective catalytic reduction: a catalyst that turns NOx into nitrogen and water with the help of DEF |
| DEF | Diesel exhaust fluid, urea and water. Called AdBlue in Europe |
| Tailpipe, engine-out | After the catalyst, before the catalyst |
| Ammonia slip | Ammonia from DEF that leaves the catalyst unused |
| EGR | Exhaust gas recirculation: some exhaust goes back into the engine to make less NOx |
| Regeneration | Filter cleaning with very hot exhaust |
| Zero check | The analyser measures clean air to find its own offset |
| Window | Five minutes of driving |
| Check | The last 30 usable windows, judged together |
| Points | Percentage points of catalyst efficiency. From 95% to 90% is 5 points |
| Drift | A reading that moves slowly although the gas does not |
| Family | Engines that are certified together |
| Sealed | Files that were not opened before the rules and the model were fixed |
| ROC AUC | The chance that a faulty check scores higher than a fault-free one. 0.5 is guessing |
| Precision, recall | Share of alarms that are right, share of faults that are found |

## Symbols

| Symbol | Meaning | Unit |
|---|---|---|
| *r* | NOx per CO2 in one window | g/kg |
| log(*r* + 0.05) | Level used for comparisons | log units. 0.69 is about double |
| *r*₀ | Middle value of *r* in the first half | g/kg |
| *ref* | Estimate of engine-out NOx from cold driving | g/kg |
| η | Estimated share of NOx removed, 1 − *r*/*ref* | % |
| MAD | Middle distance from the middle, times 1.48 | log units |

## Why each of the 20 features is there

Each is taken over half an hour. "Own" means compared with the first half of the same trip.

| Feature | What it is | Why |
|---|---|---|
| `lvl_med` | Middle level | A very high level is suspicious in any engine |
| `lvl_lo`, `lvl_hi` | Lower and upper quarter | Tell a steady rise from a few spikes |
| `own_med`, `own_lo`, `own_hi` | The same three, against its own normal | The main idea. `own_lo` is high only when a rise lasts |
| `own_z` | Own rise divided by the usual spread | A restless engine needs a larger rise |
| `loss_med`, `loss_lo`, `loss_slope` | Own rise as points of efficiency, and its change | Same fault, same number, for clean and dirty engines |
| `floor`, `floor_own`, `floor_slope` | Lowest tenth of the readings, against normal, and its change | A drifting sensor lifts even the lowest readings |
| `same_max`, `same_med` | Share of readings equal to the one before | A stuck sensor repeats |
| `spread_own` | Spread against its own normal | A stuck sensor loses its spread |
| `exhaust`, `exhaust_own`, `load_own` | Exhaust heat and CO2 flow, against normal | Cool exhaust or harder work changes NOx without a fault |
| `ref` | Engine-out estimate | Turns grams into points |

## Where errors come from

The last column was measured. The order is my judgement, because EPA's files do not state the errors of each instrument.

| Source, largest first | 5-point result (57%) becomes |
|---|---|
| Route and load between the two halves | The main cause of alarms with nothing added |
| Engine-out estimate from cold driving. A cold catalyst can also store NOx | Changes the points, hardly the alarm |
| NOx noise of 10 ppm | 23% |
| NOx sensor 20% low | 47% |
| NOx sensor 5 ppm high | 63% |
| Delay of 10 s | 64% |
| CO2 flow 20% high | 59% |

## The rolling middle value, with cards

You get one card each second and want the middle of the last five.

1. Keep two piles. The low pile shows its highest card, the high pile its lowest.
2. A new card goes to the low pile if it is not higher than the card shown there, otherwise to the high pile.
3. If one pile gets too large, move its shown card to the other. The middle is then the card on the low pile.
4. The oldest card must leave. Note its number, and throw it away when it appears on top.
5. Looking is free, and adding a card costs log(n) steps. `src/noxprint/fast.py` does exactly this.

## Colours and type

| Use | Colour |
|---|---|
| Background | `#172136` in the panels, `#08202c` in pictures |
| Text, quiet text | `#f2f6fa`, `#b4c2d1` |
| A thing to press, or chosen | `#ffc42e` |
| Alarm only | `#ff6a4a` |
| Second half of a trip | `#6db7ff` |
| First half, normal | `#9fb0c3` |
| Forecast | `#b79bff` |
| Another trip, kept for comparison | `#4fbf8f` |

Typeface: Bahnschrift, or Segoe UI. Red is never decoration, and every red mark also has words or stripes.

## Libraries and their licences

| Library | Licence |
|---|---|
| Qt for Python (PySide6, shiboken6) 6.12.1 | LGPL 3.0. It is used as separate files, so it can be replaced. Qt Charts and Qt Virtual Keyboard are GPL-only and are not shipped |
| NumPy 2.2.6, pandas 2.2.3, SciPy 1.17.1, scikit-learn 1.7.2, joblib 1.3.2, threadpoolctl 3.8.0, python-dateutil 4.0.0 | BSD, 3 clauses |
| Apache Arrow (pyarrow) 22.0.0 | Apache 2.0 |
| python-calamine 0.8.3, pytz 2026.6 | MIT |
| tzdata 2026.6 | Apache 2.0 |
| PyInstaller 6.22.3, only to build | GPL 2.0 with an exception for the programs it builds |
| Python | PSF licence |

All of them were looked up in the public OSV list of security problems on 20 December 2026. One entry came back, for Apache Arrow's C++ part. Its text says that the Python package is not affected ([list](../experiments/library_check.txt)).
