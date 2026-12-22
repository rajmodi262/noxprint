# NOxPrint 2.0 | Archived operator and release guide

For the current application use [NOxPrint 3.0](STUDIO_3.md). The classic review layout remains available with --classic and uses the current version’s storage.

Open **START-HERE.html** in the extracted package for a two-minute walkthrough. Double-click **NOxPrint.exe** to begin. Keep the folder intact. Windows may take longer on first launch. This is an unsigned, local evaluation build.

## A shift in the workbench

1. Choose **Demo** for six public examples, or **Open folder** (Ctrl+O) for completed recordings. Each launch starts in Demo. Reopen the same directory to return to local decisions. Scan the immediate folder only. Use one folder per campaign. Keep exports elsewhere.
2. Check the file total and import errors. The queue counts trips, so an EPA workbook can produce multiple entries. Verify the input mapping. In a five-column CSV use time_s, nox_ppm, co2_pct, co2_gs and exhaust_c at one-second intervals. CSV estimates NOx mass, assumes cold operation below 250 °C and lacks zero-check and regeneration flags. The separate **Engine lab** supports manual column selection. Parquet requires the NOxPrint schema.
3. Filter **Needs attention** for unresolved findings or reviewed work still in progress. Open a case. An absolute high reading can warrant investigation even without a change. A recording can support a peer comparison but lack sufficient continuity to score. A gap in the graph has no eligible check. Exclude unscored runs when reporting rates and show their count.
4. Read the suggested check, data limitations and alternative patterns. The diagnostic plot uses elapsed hours at check completion. The score equals one minus the model output for the unchanged class. The exact threshold is 0.9364427806774673. A flag is a prompt for investigation. The 30-minute outlook estimates NOx per CO2 relative to this run's first-half median. A stale tail or sparse history suppresses the forecast. The [evaluation](VERSION_1_4.md) covered only eight test trucks and a simple recent median performed better in two of four scenarios.
5. Choose **Review**, then enter a disposition, action owner, reviewer and next step. Use **Awaiting peer** to request a second opinion. **Reviewed** records completion of the review, without certifying engine health. **Refresh** (F5) reloads the folder. Previously reviewed cases sort below active cases. The full history is in the Review window.
6. **Export handoff** writes a standalone HTML report. Share it only through approved channels after checking file names, notes, reviewer identities, column names and any import errors. Ask the next engineer for the full case ID, UTC time, disposition, evidence and next action. Check the case ID against a fresh export and add the reply as a new entry. This release has no messaging service or shared identity system.
7. **MATLAB inputs** saves the model features for that trip outside the scanned folder. See [MATLAB verification](../matlab/README.md). Keep a copy of the handoff with the CSV. Names include a short case identifier. Derived features can contain sensitive engineering information.

## Local records

The Windows profile stores a SQLite file per resolved folder under `%LOCALAPPDATA%\NOxPrint\queues`. It contains trip and file names, analysis results, check features, scan statistics, local names and review notes. It does not copy entire recordings. The database uses ordinary profile permissions with no application-level encryption. For evaluation use de-identified inputs, a restricted account and an approved retention policy. Close the application and pause scheduled scans before an authorized backup or removal. Deleting the database removes local decisions and cached results.

Scans read file content to identify changes. A new name, different content or a new analysis version opens a separate case. Moving a folder starts a different queue. Restoring the exact original name and bytes in the original location reattaches the original history. Retained history for absent files stays local. Finish copying files before scanning. A database lock means another scan or edit may be running. Wait, refresh and review again. Save a copy of your note before dismissing a stale-edit warning.

## Windows automation

Run the following from the extracted Windows folder in PowerShell. Replace the input directory with an approved location. A scan updates the same user's queue. Open that directory in the app to review the results.

```powershell
$inbox = 'C:\Engine logs\Shift A'
$run = Start-Process -FilePath '.\NOxPrint.exe' -ArgumentList ('--scan "' + $inbox + '"') -WindowStyle Hidden -Wait -PassThru
$run.ExitCode
.\schedule_scan.ps1 -Folder $inbox -At 07:00
```

Return codes for **--scan** are 0 for a completed scan, 2 for a completed scan with import errors, and 1 for failure or no recordings. A valid short recording is a data issue and can return code 0. Review the queue even on success. A scheduled scan detects changed inputs only when it runs.

The script defaults to preview. Adding `-Install` explicitly requests a daily Windows Task Scheduler entry for the current signed-in account, with limited privileges. It uses local time and does not replace existing tasks. Verify first in a permitted test environment. Use Task Scheduler to inspect or disable the task before moving the app. Registration was not performed during release checks.

Legacy commands remain available. Use `--lab` for the engine simulation, `--simple` for the flat lab and `--check FOLDER --out REPORT.csv` for a full CSV batch report with its adjacent log. The latter does not update the review queue.

## Release verification

- 143 Python tests including mixed inputs, data gaps, review persistence, stale writes, HTML escaping, export precision and an offscreen UI round trip.
- The packaged Windows app opened the sample queue offscreen. A separate copy of the six examples gave six results, then six cache hits. A seventh malformed file produced exit code 2 and retained the six results.
- One observed packaged run took 2.178 seconds inside the scanner on the first pass and 0.114 seconds on repeat. End-to-end including executable startup took 21.781 seconds and 2.548 seconds respectively. This single local pair includes startup and machine-load effects. It does not measure staff time saved.
- GNU Octave 11.3 reproduced 228 scenario decisions and all 500 sample-export scores and decisions. The first set includes the original Engine C recording, which is also in the sample set. This verifies numerical consistency only.
- No customer, mtu or Rolls-Royce field deployment was performed. [Pilot plan and acceptance gates](PRODUCT_PLAN.md).

## Rebuild

Use the source root, 64-bit Python 3.11, requirements.txt and PyInstaller 6.22.3 for the Windows bundle. Run in a dedicated environment. Keep the public source export separate from local research data and earlier Git history.

```powershell
python -m pytest -q tests
python -m ruff check src tests run_app.py tools experiments business powerbi film
python experiments/diagnose_check.py
.\tools\build_app.ps1
python tools/source_zip.py
```

The Octave comparison needs octave-cli. The application build writes dist/2.0/NOxPrint and refuses an existing build. Use -Release with a new suffix for another build. ZIP the complete NOxPrint folder. The source ZIP command needs a Git checkout with all intended public files indexed. It reads the working files on that list and excludes private and local material. Do not distribute the project's Git history.
