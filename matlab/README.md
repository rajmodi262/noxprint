# MATLAB part

## Studio 3.0.1 verification

**Passed in MATLAB Online R2026b Update 2 on 22 December 2026.** All 228 Engine C comparisons and all 500 checks from six Studio exports matched Python within the 1e-10 tolerance. All alert decisions agreed. MATLAB reported a maximum absolute difference of 2.22e-16 on both comparisons. The six exports had 28 flagged checks, all from the second trip. The two warnings in the log were expected when the baseline test supplied filter-cleaning data and a very short recording. The baseline and forecast arithmetic tests passed.

[Native MATLAB console log](online_R2026b/verification_log.txt) · [Numerical results](online_R2026b/verification.json) · [Engine C chart](online_R2026b/NOxPrint_EngineC.png)

These checks measure agreement between implementations. Some inputs share an underlying trip. Independent field outcomes are still required to estimate real detection accuracy.

Tested bundle SHA-256 — b7dd01ef7ae94cc26f4d942ac92eaa2c51f61cf84cfc2d78ad6ca1d412f34501

Use the [verification bundle and instructions](../docs/PILOT.md#run-the-matlab-check) to run all numerical checks and see the four Engine C plots. Generate the bundle with `python tools/matlab_pack.py` in the source root. The bundle is self-contained and needs no raw customer recordings. The function `verify_studio(false)` runs the same checks without graphics.

## Reproduce a single Workbench or Studio diagnosis

1. In NOxPrint select a scored trip. Choose **MATLAB inputs** and save outside the monitored folder.
2. Open this folder in MATLAB or GNU Octave. Keep the model constants in `classifier.csv` next to `nox_diagnose.m`.
3. Run the following commands, choosing the exported CSV.

```matlab
test_nox_diagnose
[file, folder] = uigetfile('*.csv')
r = nox_diagnose(fullfile(folder,file))
disp(r.pattern)
disp(r.alternative)
disp([sum(r.flagged), numel(r.flagged), max(r.score)])
plot(r.end_h, r.score, '.')
hold on
plot(r.end_h(r.flagged), r.score(r.flagged), 'ro')
xlabel('Hours into recording')
ylabel('Diagnostic score')
```

The CSV contains elapsed hours and 20 ordered numeric features for each eligible check. Preserve the header, ordering and numeric precision. Input must come from one trip. Use the untouched export. The MATLAB function evaluates 600 trees with the frozen baseline, missing-value routing, four-class softmax, alert threshold and trip-level pattern aggregation. It also accepts a numeric matrix of 20 features without the time column. The probabilities are model outputs. They cannot establish the likelihood of a physical failure in service.

Python handles raw logger formats, continuity checks and feature generation. MATLAB then scores these rows independently. The separate `nox_score.m` evaluates an earlier baseline rule. The separate `nox_outlook.m` evaluates forecast arithmetic. Neither applies the desktop's full data eligibility policy.

**Evidence.** GNU Octave 11.3 on Windows matched all four class outputs and decisions on 228 checks from Engine C, split across the unchanged recording and three simulated faults. The six Workbench sample exports also matched all 500 diagnostic scores and decisions. These checks measure implementation agreement. The older screenshots below apply only to the earlier functions.

From the source root, `python tools/export_classifier.py` regenerates the model and regression fixtures with the pinned environment. The exporter depends on scikit-learn's internal tree format. `python experiments/diagnose_check.py` checks all six sample exports with Octave. The first row of classifier.csv names the feature interface, the second contains four initial logits plus the alert and ambiguity limits and a reserved field. Each remaining row contains root class (zero for non-roots), feature (zero for a leaf), split, missing-left flag, left child, right child and contribution. Tree indices start at one after the metadata rows.

## Earlier score and forecast functions

Version 1.4 updates the forecast coefficients. The numerical functions match Python in GNU Octave. For the desktop time checks see [Version 1.4](../docs/VERSION_1_4.md). The MATLAB Online images and results below are from version 1.3.

| File | What it does |
|---|---|
| `nox_score.m` | Compares the second half of a trip with the engine's own first half. No toolbox |
| `nox_outlook.m` | Forecasts NOx for the next half hour, with an 80% range. No toolbox |
| `nox_score_demo.m` | Reads `samples/example.csv`, scores it and draws it. Start here and press Run |
| `test_nox_score.m`, `test_nox_outlook.m` | Tests with known answers. They stop at the first wrong one |

**Where it has run:** MATLAB R2026b (MATLAB Online), 21 Dec 2026: both test files passed ([picture](matlab_online_tests.jpg)). The demo also ran there on `samples/example.csv` ([picture](matlab_online_demo.jpg)): 186 usable windows, largest score 0.5664, efficiency 96.32%, reference 3.556 g/kg, the same numbers as in Octave. Before that, everything ran in GNU Octave 11.3 on Windows. The code needs implicit expansion in `nox_outlook.m`, so the oldest release that can work is R2016b.

**Check against Python:** `python experiments/matlab_check.py` runs both functions on real trips and compares every number.

**Run it in MATLAB Online:** sign in at matlab.mathworks.com, upload this folder and the `samples` folder next to each other, open `test_nox_score.m` and press Run. Then do the same with `test_nox_outlook.m` and `nox_score_demo.m`.

**Limits of the earlier functions.** These functions read a finished trip, not a live stream. They see g/s, not ppm, so a sensor that is stuck at a value other than 0 is found by the Python app only. They are not written for code generation. Inputs must have one row per second; fill a pause of the logger with NaN.
