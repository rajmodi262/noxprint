# NOxPrint 1.4

This is an offline analysis of a finished recording. The program uses the existing 20-feature truck classifier and threshold. Its timing, cold reference and forecast differ from the [original research](METHOD.md). It does not provide a live diagnosis or a regulatory assessment.

## Reading the result

Each usable five-minute window needs at least 200 eligible seconds. Window starts advance by one minute. Of the first 89 usable windows, 44 form the baseline, five are skipped and 40 remain. That takes at least 93 minutes of usable driving. Larger recordings split at the midpoint of the usable windows. The cold reference uses only rows before the scored segment. The fallback remains 3.7 g/kg.

A check combines 30 windows spanning 34–45 elapsed minutes. A step over five minutes between window starts restarts the check. Gaps can therefore produce an insufficient-data result even after 89 windows. Details, exported reports and batch notes include the check duration and skipped groups. A single eligible alert flags the trip. Unknowns should never be counted as clean trips.

EPA files and Parquet recordings need one row per second. After version 3.0.2, seconds missing after a forward clock jump become blank rows, and a clock that runs backwards is refused. Earlier versions refuse both. The CSV importer aligns time, estimates NOx mass, substitutes a 250 °C threshold and lacks zero-check and regeneration flags. Record the input format when comparing results.

## Reanalysis of the 77 previously studied engines

The following percentages average the share of flagged checks within each scored engine. Both routes scored 47 of 77 recordings. Their eligible sets may differ. The first column uses EPA measurements and flags. The second converts those same source recordings into five text columns in memory.

| Added condition | EPA checks flagged | CSV checks flagged | EPA engines with an alert | CSV engines with an alert |
|---|---:|---:|---:|---:|
| No change | 2.59% | 3.55% | 3/47 | 4/47 |
| 5-point loss | 58.11% | 56.22% | 35/47 | 38/47 |
| 10-point loss | 83.98% | 81.77% | 46/47 | 45/47 |
| Drift of 10 ppm/hour | 82.40% | 82.42% | 46/47 | 47/47 |
| Stuck sensor | 95.75% | 95.75% | 45/47 | 45/47 |

The stricter continuity criteria reduced EPA coverage from 61/77 to 47/77. In the unchanged EPA sample, the app flagged three trips. The unchanged group is not a set of independently verified healthy engines. The new and old percentages use different denominators, so their difference cannot establish improvement. The new timing limits are engineering choices pending a fresh trial.

## Forecast

The forecast uses 60 second-half windows within 90 minutes, with at most five minutes between adjacent starts. The final window must end less than one minute before the recording ends. When the app cannot establish a recent history, it withholds the forecast. Six EPA recordings and five CSV conversions qualified at the ends of trips.

For evaluation, each candidate origin is the end of the last known window. The target is the median log level over complete windows wholly within the next 1,800 seconds. It needs at least 20 of 26 possible five-minute windows. No target shares a raw sample with the input. Different origins from the same truck can still be correlated.

Weights and the nominal 80% interval were fitted on the development years, using family holdouts for the interval. The results include 944 eligible development forecasts on 20 trucks and 136 eligible test forecasts on only eight trucks across four conditions. This is a small retrospective check. The interval is an estimate, with no guarantee of field coverage.

| Mean absolute log error | Forecast | Repeat recent median |
|---|---:|---:|
| Unchanged | 0.210 | 0.201 |
| 10-point loss | 0.071 | 0.056 |
| Drift of 10 ppm/hour | 0.174 | 0.202 |
| Drift of 30 ppm/hour | 0.228 | 0.274 |

The simple comparator did better on unchanged and catalyst-loss trips. The fitted forecast did better in both drift simulations.

## Reproduction and release

From the repository root, run `python -m pytest -q tests` and `python -m ruff check src tests tools experiments powerbi business film run_app.py`. The following research commands also need the local cached recordings, which are excluded from distribution.

- `python experiments/check_v14.py` writes [the detection comparison](../experiments/check_v14.txt).
- `python experiments/forecast.py` writes [the forecast evaluation](../experiments/forecast_v14.txt). It reports fitted values without changing application code. A regression test checks the coefficients in Python and MATLAB.
- `python experiments/matlab_check.py` compares the numerical kernels with GNU Octave on Windows. The MATLAB functions do not implement the gradient boosting classifier or the desktop continuity gate.
- The [frozen classifier results](../experiments/sealed_result.txt) and [original forecast results](../experiments/forecast.txt) remain historical. Use revision `82ba217` for the original application. The earlier forecast script is archived as `experiments/forecast_v13.py`. The dashboard and 29-rule research summary describe those original studies.

Build the application with 64-bit Python 3.11, the runtime requirements and PyInstaller 6.22.3. Use `tools/build_app.ps1` with the environment activated or pass its interpreter via `-Python`. The output is `dist/1.4/NOxPrint`. Keep the executable and its internal folder together. The builder refuses to replace a previous build. Use a different release suffix for a second local build.

Use `python powerbi/configure_files.py` before the first refresh or after moving the project. Close Power BI before regenerating the local parameters. Keep local configuration, raw data, private notes, logs, and Git history out of shared packages. Earlier Git history still contains local files. Share the verified application ZIP or a clean source export only. Run `python tools/source_zip.py` after staging the intended release files. It packages the working copies of files listed in the Git index and excludes local paths, raw recordings, and history.

## Next evidence needed

Before a field trial, agree the observation period, acceptable data coverage, missing-data rules and primary operating threshold. Keep the 1.4 settings fixed. Use independent confirmations, blinded reviewers, and report alerts per engine and operating hour alongside missed faults and unscored trips. The [trial plan](LIMITS_AND_VALIDATION.md#how-to-test-it-on-real-engines) proposes 30 confirmed faults and 100 controls. A software update cannot establish real-engine reliability or savings.
