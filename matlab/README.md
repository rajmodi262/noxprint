# MATLAB part

| File | What it does |
|---|---|
| `nox_score.m` | Compares the second half of a trip with the engine's own first half. No toolbox |
| `nox_outlook.m` | Forecasts NOx for the next half hour, with an 80% range. No toolbox |
| `nox_score_demo.m` | Reads `samples/example.csv`, scores it and draws it. Start here and press Run |
| `test_nox_score.m`, `test_nox_outlook.m` | Tests with known answers. They stop at the first wrong one |

**Where it has run:** MATLAB R2026b (MATLAB Online), 21 Dec 2026: both test files passed ([picture](matlab_online_tests.jpg)). The demo also ran there on `samples/example.csv` ([picture](matlab_online_demo.jpg)): 186 usable windows, largest score 0.5664, efficiency 96.32%, reference 3.556 g/kg, the same numbers as in Octave. Before that, everything ran in GNU Octave 11.3 on Windows. The code needs implicit expansion in `nox_outlook.m`, so the oldest release that can work is R2016b.

**Check against Python:** `python experiments/matlab_check.py` runs both functions on real trips and compares every number.

**Run it in MATLAB Online:** sign in at matlab.mathworks.com, upload this folder and the `samples` folder next to each other, open `test_nox_score.m` and press Run. Then do the same with `test_nox_outlook.m` and `nox_score_demo.m`.

**Limits:** the functions read a finished trip, not a live stream. They see g/s, not ppm, so a sensor that is stuck at a value other than 0 is found by the Python app only. They are not written for code generation. Inputs must have one row per second; fill a pause of the logger with NaN.
