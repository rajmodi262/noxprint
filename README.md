<h1 align="center">NOxPrint</h1>

**NOxPrint 3.0.2** is an offline Windows studio for reviewing diesel exhaust recordings. Engineers can inspect the signal behind an alert, compare matched operating periods on the same engine, test the forecast against subsequent measurements and hand a traceable case to the next shift.

[Pilot toolkit and recovery](docs/PILOT.md) · [Studio guide](docs/STUDIO_3.md) · [Product and pilot plan](docs/RELEASE_3_PLAN.md) · [Walkthrough](docs/START-HERE.html) · [Blender film](film/NOxPrint-3.0.mp4) · [Editable assembly](film/NOxPrint-Assembly.blend) · [MATLAB verification](matlab/README.md)

![NOxPrint 3.0.1 command center](docs/pictures/studio3.png)

The nine views share one selected case. Use **Engine explorer** for a Blender-rendered turntable, separation slider, cutaways and synchronized signals. For **Diagnostics**, the model response to feature substitutions, peer measurements and data gaps remain visible. **Reports** produces English or German handoffs in HTML, PDF and Excel. A separate [optional review API](service/README.md) supports explicit publication to a team workspace. No shared backend is required to run locally.

![Component inspection and linked elapsed time plots](docs/pictures/explorer3.png)

The generic six-cylinder mechanism and illustrated flow are separate from measured sensor data. NOxPrint cannot authorize repairs or estimate component life. A recording with no change alert can still contain a fault.

The analytics from **version 1.4** include gap-aware checks and a forecast with non-overlapping targets. [Read the changes, evaluation and limits](docs/VERSION_1_4.md). The original 1.3 benchmark and report pages remain available for comparison.

<p align="center"><b>Every diesel engine has its own normal.<br>NOxPrint learns it from the engine's own recording, flags a lasting change and says what to check first.</b></p>

<p align="center"><a href="docs/STUDIO_3.md"><b>Run the Windows studio</b></a></p>

<p align="center">
<img alt="Python" src="https://img.shields.io/badge/Python-3.10-F3BF4C?style=flat-square&logo=python&logoColor=white&labelColor=2C2830">
<img alt="MATLAB" src="https://img.shields.io/badge/MATLAB-R2026b_verified-F3BF4C?style=flat-square&labelColor=2C2830">
<img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-33_views-F3BF4C?style=flat-square&logo=postgresql&logoColor=white&labelColor=2C2830">
<img alt="Power BI" src="https://img.shields.io/badge/Power_BI-8_%2B_17_pages-F3BF4C?style=flat-square&logo=powerbi&logoColor=white&labelColor=2C2830">
<img alt="Tests" src="https://img.shields.io/badge/tests-178_passing-3FD1A8?style=flat-square&labelColor=2C2830">
<img alt="Rules" src="https://img.shields.io/badge/rules_written_first-20_of_29_passed-F3BF4C?style=flat-square&labelColor=2C2830">
</p>

![The eight report pages: ship engine, injector, exhaust, faults, workshop, mtu engines, SQL and proof](powerbi/eight_pages.png)

<p align="center"><i>The Power BI report: eight pages, each with a machine that runs in 3D and changes with every filter.</i></p>

---

## The problem in three lines

1. Diesel engines make NOx, two harmful gases. A catalyst in the exhaust removes most of it.
2. When the catalyst or its NOx sensor slowly gets worse, **one fixed limit for all engines misses it**, because every engine has a different normal level.
3. So NOxPrint compares each engine **with itself**. It learns from the first half of usable windows and looks for a lasting change in the second half. Checks restart after long gaps.

## What it does

| | |
|---|---|
| **Monitors health** | Reads one value per second of NOx, CO2 and exhaust temperature, and scores every five-minute window against the engine's own normal |
| **Diagnoses faults** | Says which pattern fits best: the catalyst removes less, the sensor drifts, or the sensor is stuck. It also compares the engine with 146 others at the same exhaust temperature |
| **Forecasts** | Estimates the next 30 minutes when recent history qualifies. The updated evaluation covers eight test trucks |
| **Windows tool** | An incremental folder scanner, review queue, handoffs, scheduled scans and a separate engine lab |
| **SQL and Power BI** | PostgreSQL loads 22 CSV tables with 36,197 records, including 10,227 main-engine rounds. Two reports use 33 views and two supporting tables |
| **MATLAB** | [MATLAB Online R2026b verification](matlab/README.md) with 728 Python comparisons, plus baseline and forecast arithmetic tests |

![The desktop app with a sample engine](docs/pictures/app.png)

## Current application results

Version 1.4 scored 47 of 77 previously studied EPA recordings. With a simulated five-point loss, 58.11% of eligible checks flagged and 35 of 47 engines had an alert. With nothing added, 2.59% of checks flagged and 3 of 47 engines had an alert. The other 30 recordings did not support a judgment. [See the comparison with five-column CSV files](docs/VERSION_1_4.md).

## Original 1.3 research benchmark

The model, limits and rules were **frozen before the test files were opened**: 61 truck engines the model had never seen. The faults were simulated on real recordings.

| Share of 30-window checks flagged | NOxPrint | Own normal only | Fixed limit |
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
                        └──► Python method ──► desktop app · folder check · 178 tests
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

**[Download NOxPrint 3.0.2 for Windows](https://github.com/rajmodi262/noxprint/releases/tag/v3.0.2)** (175 MB, Windows 10 or 11, 64-bit). Unzip everything, then open `NOxPrint.exe`. The installer on the same page adds a Start menu entry. No Python or internet needed. Neither file is signed, so Windows may show a warning. See the [operator guide](docs/STUDIO_3.md).

Third-party licences are in the `licenses` folder of the download. [What changed in 3.0.2](docs/STUDIO_3.md#changed-in-302).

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

- **The Windows program:** Build 3.0.2 with 64-bit Python 3.11 and PyInstaller 6.22.3. [Build instructions](docs/STUDIO_3.md#rebuild-and-check).
- **The Power BI reports:** Run `python powerbi/configure_files.py` to connect the local exports. Then open `powerbi/NOxPrint dashboard.pbip` and press Refresh. Details in [using the report](docs/USING_IT.md#the-power-bi-report).
- **MATLAB:** open `matlab/test_nox_score.m` and press Run. Steps in [matlab/README.md](matlab/README.md).

## Where things are

| Folder | What is in it |
|---|---|
| `src/`, `tests/`, `tools/` | The method and the app, automatic tests, build and start scripts |
| `experiments/`, `models/` | Every test with its output, and the frozen model |
| `powerbi/` | The SQL, the database builder and both Power BI reports |
| `matlab/` | The classifier, score and forecast in MATLAB |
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

## How the data flows

```mermaid
flowchart LR
  C["Recording, CSV"] --> W["Five-minute windows"] --> L["Learn the engine's own normal"]
  L --> H["Health alert"] & D["Fault pattern"] & F["Next 30 minutes"]
  H & D & F --> S["Windows studio"] --> R["Review and handoff"]
  T["22 CSV tables"] --> G[("PostgreSQL")] --> B["Power BI, 33 views"]
```
