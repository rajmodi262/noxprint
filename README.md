<p align="center">
<img src="docs/pictures/readme_hero.webp" width="100%" alt="NOxPrint. Every diesel engine has its own normal. It learns that normal, flags a lasting change and says what to check first. Beside it, a six-cylinder engine turns.">
</p>

<p align="center">
<a href="https://github.com/rajmodi262/noxprint/releases/latest"><img alt="Download for Windows" src="https://img.shields.io/badge/Download_for_Windows-3.0.3-F3BF4C?style=for-the-badge&labelColor=1D1A20"></a>
<a href="film/NOxPrint-3.0.mp4"><img alt="Watch the film" src="https://img.shields.io/badge/Watch-the_film-F3BF4C?style=for-the-badge&labelColor=1D1A20"></a>
<a href="docs/ONE_PAGE.md"><img alt="Read one page" src="https://img.shields.io/badge/Read-one_page-F3BF4C?style=for-the-badge&labelColor=1D1A20"></a>
</p>

<p align="center">
Python &nbsp;•&nbsp; scikit-learn &nbsp;•&nbsp; PostgreSQL &nbsp;•&nbsp; Power BI &nbsp;•&nbsp; MATLAB &nbsp;•&nbsp; PySide6 &nbsp;•&nbsp; Blender
</p>

## Why it exists

Diesel engines make NOx, a group of harmful gases. A catalyst in the exhaust removes most of it, and a sensor watches the rest. Both wear out slowly.

One fixed limit for every engine misses that, because every engine has a different normal level. **NOxPrint compares each engine with itself.** It learns from the first half of a recording and looks for a lasting change in the second half.

<img src="docs/pictures/readme_faults.svg" width="100%" alt="Checks flagged out of 100, NOxPrint against one fixed limit. Nothing added: 1 against 2. Catalyst loses 5 points: 57 against 6. Catalyst loses 10 points: 80 against 22. Sensor drifts 10 ppm an hour: 84 against 17. Sensor stuck: 97 against 2.">

The model, limits and rules were frozen before the test files were opened. This is the original 1.3 benchmark. The present app is stricter about gaps and judged [47 of 77 recordings](docs/VERSION_1_4.md): it raised an alert on 35 of those 47 with a simulated five-point loss, and on 3 of 47 with nothing added.

## The Windows app

Open a folder of recordings, see which engine changed, look at the signal behind the alert and hand the case to the next shift. It works offline and writes reports in English and German.

![Command center: six recordings, one change alert, a 3D engine and the review queue](docs/pictures/studio3.png)

<details>
<summary><b>See the engine explorer</b></summary>
<br>

Turn the engine, pull its parts apart and move through the signals. The engine is an illustration. The curves belong to the recording.

![Engine explorer: a 3D engine above two linked curves](docs/pictures/explorer3.png)

</details>

| It can | How |
|---|---|
| **Watch** | Scores NOx, CO2 and exhaust temperature in five-minute windows against the engine's own normal |
| **Explain** | Says which pattern fits best: the catalyst removes less, the sensor drifts, or the sensor is stuck |
| **Look ahead** | Estimates the next 30 minutes when the recent history is good enough |
| **Hand over** | Keeps a review queue, notes and reports in HTML, PDF and Excel |

## The Power BI report

PostgreSQL cleans the raw files and gives a written reason for every row it drops. Power BI turns the result into eight linked pages, each with a machine that runs in 3D and changes with the filters.

![The eight report pages: ship engine, injector, exhaust, faults, workshop, mtu engines, SQL and proof](powerbi/eight_pages.png)

A second report has [17 pages with all the details](docs/USING_IT.md#seventeen-pages-with-all-details).

## A NOx sensor made of software

The same idea, tried on other machines. When a power plant's NOx analyser goes silent, how well can software say what it would have read? It was tested in one state, then in a second one with nothing changed.

<img src="docs/pictures/readme_sensor.svg" width="100%" alt="Average error with the machine's own recent level against the software sensor. Oklahoma: 6.47% down to 5.01%. Texas: 8.28% down to 6.45%.">

The readings are real and nothing is simulated. About half of the machines gained and none got clearly worse. This is a separate study and not part of the app. [Read the study and its limits](docs/NOX_SENSOR.md).

## What worked and what did not

I wrote the pass marks first, then opened the data. The failures stay here.

<img src="docs/pictures/readme_rules.svg" width="100%" alt="50 rules written before the results, 34 passed and 16 failed. Engines, ships and trucks: 20 of 29. Software NOx sensor: 7 of 7. Expected NOx and short trips: 5 of 8. Same Road score: 2 of 6.">

- **Finding a fault works better than naming it.** On a marine diesel test bench, real damage raised an alarm in 10 of 13 runs, but the right part was named in only 6. [Why nine rules failed](docs/ENGINE_TESTS.md#why-nine-rules-failed-and-what-came-of-it).
- **A truck fleet.** Among 5,045 trucks with real repair records, the 5% with the highest scores had 3.4 times the average repair rate.
- **Ideas that failed stay out of the app:** [expected NOx and short trips](docs/EXPECTED_NOX.md), and the [Same Road score](docs/SAME_ROAD.md). A test of a [calmer alarm](docs/ALARM_LIMIT.md) had too few recordings to give a result.

> [!IMPORTANT]
> **Know this before you trust it**
> - The faults in the first chart are **simulated**. Real ones will probably be harder to find.
> - Faults that come and go are mostly missed. A sensor that slowly reads too low is never found.
> - No running customer engine and no running mtu engine was tested. The mtu page uses official EPA type tests.
> - No saving has been measured.
>
> This is a student prototype. It supports a technician's check and must not be used for safety or emissions compliance.

## How it fits together

```mermaid
flowchart LR
  A["Public engine data"] --> B[("PostgreSQL<br>33 views")]
  B --> C["Power BI<br>8 + 17 pages"]
  A --> D["Python<br>learn the engine's normal"]
  D --> E["Windows app"]
  D --> F["Folder check"]
  D <-->|"728 values compared"| G["MATLAB"]
  classDef gold fill:#F3BF4C,stroke:#F3BF4C,color:#1D1A20
  classDef dark fill:#2C2830,stroke:#F3BF4C,color:#F6F3EC
  class D gold
  class A,B,C,E,F,G dark
```

## Try it

**On Windows 10 or 11 (64-bit):** [download NOxPrint 3.0.3](https://github.com/rajmodi262/noxprint/releases/latest), unzip everything and open `NOxPrint.exe`. Choose Engine B and press **Inspect**. You need no Python and no internet. The files are not signed, so Windows may show a warning.

**From source:**

```powershell
python -m pip install -r requirements.txt
python run_app.py
```

<details>
<summary><b>Tests, folder check, Power BI and MATLAB</b></summary>
<br>

Run the 199 tests. They need no raw recordings:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q tests
```

Check a whole folder without opening a window:

```powershell
python run_app.py --check "C:\path\to\trips"
```

- **Power BI:** run `python powerbi/configure_files.py`, open `powerbi/NOxPrint dashboard.pbip` and press Refresh. [More](docs/USING_IT.md#the-power-bi-report)
- **MATLAB:** open `matlab/test_nox_score.m` and press Run. It was checked in MATLAB R2026b. [More](matlab/README.md)
- **Build the Windows program:** [steps](docs/STUDIO_3.md#rebuild-and-check)

</details>

## Find your way

| Read | To learn |
|---|---|
| [One page](docs/ONE_PAGE.md) ([Deutsch](docs/ONE_PAGE_DE.md)) | What it is, in five minutes |
| [Studio guide](docs/STUDIO_3.md) and [using it](docs/USING_IT.md) | How to use the app and the reports |
| [Method](docs/METHOD.md) | How it works and how it was tested |
| [Engine tests](docs/ENGINE_TESTS.md) | What happened on ships, test benches and trucks |
| [Limits](docs/LIMITS_AND_VALIDATION.md) | Where it fails and what would prove it |
| [Decisions](docs/DECISIONS.md) | Why it is built like this |
| [Pilot toolkit](docs/PILOT.md) | How a team could try it safely |
| [Earlier work](docs/PRIOR_WORK.md) | What others have done, and whose data this is |

<details>
<summary><b>What is in each folder</b></summary>
<br>

| Folder | Content |
|---|---|
| `src/`, `tests/`, `tools/` | The method and the app, automatic tests, build scripts |
| `experiments/`, `models/` | Every test with its output, and the frozen model |
| `powerbi/` | SQL, the database builder and both reports |
| `matlab/` | The classifier, score and forecast in MATLAB |
| `service/` | An optional review service for a team |
| `business/` | A downtime calculator that takes your own costs |
| `film/` | Blender scripts, a short film and a model for a 3D printer |
| `samples/` | Sample engines to try |

</details>

## Author

Made by **Raj Modi**, 2026. All rights reserved ([licence](LICENSE)). Libraries keep [their own licences](docs/REFERENCE.md#libraries-and-their-licences), and the data belongs to [its publishers](docs/PRIOR_WORK.md#data-from-others).
