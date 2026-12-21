<h1 align="center">NOxPrint</h1>

<p align="center"><b>Every diesel engine has its own normal.<br>NOxPrint learns it from the engine's own recording, flags a lasting change and says what to check first.</b></p>

<p align="center"><a href="https://github.com/rajmodi262/noxprint/releases/latest"><b>Download for Windows</b></a></p>

<p align="center">
<img alt="Python" src="https://img.shields.io/badge/Python-3.10-F3BF4C?style=flat-square&logo=python&logoColor=white&labelColor=2C2830">
<img alt="MATLAB" src="https://img.shields.io/badge/MATLAB-R2026b-F3BF4C?style=flat-square&labelColor=2C2830">
<img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-33_views-F3BF4C?style=flat-square&logo=postgresql&logoColor=white&labelColor=2C2830">
<img alt="Power BI" src="https://img.shields.io/badge/Power_BI-8_%2B_17_pages-F3BF4C?style=flat-square&logo=powerbi&logoColor=white&labelColor=2C2830">
<img alt="Tests" src="https://img.shields.io/badge/tests-113_passing-3FD1A8?style=flat-square&labelColor=2C2830">
<img alt="Rules" src="https://img.shields.io/badge/rules_written_first-20_of_29_passed-F3BF4C?style=flat-square&labelColor=2C2830">
</p>

![The eight report pages: ship engine, injector, exhaust, faults, workshop, mtu engines, SQL and proof](powerbi/eight_pages.png)

<p align="center"><i>The Power BI report: eight pages, each with a machine that runs in 3D and changes with every filter.</i></p>

---

## The problem in three lines

1. Diesel engines make NOx, two harmful gases. A catalyst in the exhaust removes most of it.
2. When the catalyst or its NOx sensor slowly gets worse, **one fixed limit for all engines misses it**, because every engine has a different normal level.
3. So NOxPrint compares each engine **with itself**: the first half of a trip shows what is usual, and the second half is checked every minute for a lasting change.

## What it does

| | |
|---|---|
| **Monitors health** | Reads one value per second of NOx, CO2 and exhaust temperature, and scores every five-minute window against the engine's own normal |
| **Diagnoses faults** | Says which pattern fits best: the catalyst removes less, the sensor drifts, or the sensor is stuck. It also compares the engine with 146 others at the same exhaust temperature |
| **Forecasts** | Gives the NOx level for the next half hour, with an 80% range |
| **Windows tool** | A desktop app for one trip, and a command that checks a whole folder of trips into one table |
| **SQL and Power BI** | PostgreSQL cleans 10,227 raw rows into 33 views, and two Power BI reports read them |
| **MATLAB** | The score and the forecast as MATLAB functions with no toolbox, giving the same numbers as Python to 1e-12 |

![The desktop app with a sample engine](docs/pictures/app.png)

## What was found

The model, limits and rules were **frozen before the test files were opened**: 61 truck engines the model had never seen. The faults were simulated on real recordings.

| Share of half-hour checks flagged | NOxPrint | Own normal only | Fixed limit |
|---|---:|---:|---:|
| Nothing added | **1%** | 2% | 2% |
| Catalyst loses 5 points | **57%** | 32% | 6% |
| Catalyst loses 10 points | **80%** | 56% | 22% |
| Sensor drifts 10 ppm per hour | **84%** | 40% | 17% |
| Sensor stuck | **97%** | 7% | 2% |

- **A real recall.** 57% of engines from families recalled for worn catalysts are above the limit, against 2% of the others. This does not prove that one engine was bad.
- **A marine diesel test bench.** Real damage raised an alarm in 10 of 13 runs.
- **A truck fleet.** In 5,045 trucks with real repair records, the 5% with the highest scores have 3.4 times the average repair rate.

### 29 rules, written before the results: 20 passed, 9 failed

The failures stay in the report. The biggest one: **finding a fault works better than naming it.** The right part was named in only 6 of 13 runs. [Why each rule failed, and what came of it](docs/ENGINE_TESTS.md#why-nine-rules-failed-and-what-came-of-it).

![Seven of the nine failed rules, with what each rule asked for and what came out](docs/pictures/failed_rules.png)

## Know this before you trust it

- The faults in the main table are **simulated**. Real ones will probably be harder to find.
- Faults that come and go are mostly missed, and a sensor that slowly reads too low is never found.
- **No mtu engine and no running customer engine was tested.** The mtu page uses official EPA type tests only.
- On the ship engine, a cylinder runs hotter or cooler than the others, but the cause is not known.
- **No saving has been measured.**

Student prototype. It supports a technician's check and must not be used for safety or emissions compliance.

## How it was built

```text
raw public data ──► PostgreSQL ──► clean tables + 33 views ──► Power BI (8 + 17 pages)
                        │
                        └──► Python method ──► desktop app · folder check · 113 tests
                                    │
                                    └──► MATLAB functions, checked number by number
```

| Part | Tools |
|---|---|
| Analysis and app | Python, pandas, NumPy, scikit-learn, PySide6 |
| Data | PostgreSQL: CTEs, window functions, and views with a written reason for every dropped row |
| Report | Power BI (DAX, star model, drill-down, linked filters) and a custom WebGL visual for the 3D machines |
| MATLAB | `nox_score.m`, `nox_outlook.m`, their tests and a demo, run in MATLAB R2026b (MATLAB Online) and GNU Octave |
| 3D models | Blender, modelled part by part. They are illustrations |

<p align="center"><img alt="The MATLAB demo scoring a real truck trip in MATLAB Online" src="matlab/matlab_online_demo.jpg" width="560"></p>

## Run it

**Download the Windows program:** [NOxPrint 1.3](https://github.com/rajmodi262/noxprint/releases/latest) (133 MB). Unzip it, open `NOxPrint.exe`, choose Engine C and press "Follow the exhaust". No Python or internet needed.

From source, on Windows:

```powershell
python -m pip install -r requirements.txt
python run_app.py
python -m pytest -q tests
```

Check a whole folder of trips without a window:

```powershell
python run_app.py --check "C:\path\to\trips"
```

- **The Windows program:** `tools/build_app.ps1` builds `NOxPrint.exe`. It needs `requirements-dev.txt`.
- **The Power BI reports:** `powerbi/database.py` fills PostgreSQL. Then open `powerbi/NOxPrint dashboard.pbip` and press Refresh. Details in [using the report](docs/USING_IT.md#the-power-bi-report).
- **MATLAB:** open `matlab/test_nox_score.m` and press Run. Steps in [matlab/README.md](matlab/README.md).

## Where things are

| Folder | What is in it |
|---|---|
| `src/`, `tests/`, `tools/` | The method and the app, automatic tests, build and start scripts |
| `experiments/`, `models/` | Every test with its output, and the frozen model |
| `powerbi/` | The SQL, the database builder and both Power BI reports |
| `matlab/` | The score and the forecast in MATLAB |
| `business/` | A downtime calculator that takes your own costs |
| `film/` | The Blender scripts, a short film and a print for a 3D printer |
| `samples/` | Sample engines to try the app with |
| `docs/` | The documents below |

| Document | Question it answers |
|---|---|
| [One page](docs/ONE_PAGE.md) ([Deutsch](docs/ONE_PAGE_DE.md)) | What is it, in five minutes? |
| [Using it](docs/USING_IT.md) | How do I use the app and the report? |
| [Method](docs/METHOD.md) | How does it work, and how was it tested? |
| [Engine tests](docs/ENGINE_TESTS.md) | What happened on ships, test benches and trucks? |
| [Limits](docs/LIMITS_AND_VALIDATION.md) | Where does it fail, and what would prove it? |
| [Decisions](docs/DECISIONS.md) | Why is it built like this? |
| [Earlier work](docs/PRIOR_WORK.md) | What have others done, and whose data is this? |

## Author

**Raj Modi**, 2026. All rights reserved ([licence](LICENSE)). Libraries keep [their own licences](docs/REFERENCE.md#libraries-and-their-licences), and the data belongs to [its publishers](docs/PRIOR_WORK.md#data-from-others).
