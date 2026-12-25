# NOxPrint 3.0.3 | Diesel engineering studio

## Choose the right build

The Windows ZIP is portable. Extract everything before starting NOxPrint.exe. The optional x64 installer uses the same payload and asks before writing the current user's Programs directory and Start menu shortcut. It will not replace an existing version. Both builds are unsigned prototypes. Follow your IT team's software policy. No service, administrator role, network connection, database server or MATLAB installation is required for desktop evaluation. The application's own setup does not install a scheduler.

For removal, close NOxPrint and any manually registered scan tasks. Remove the version-specific program folder and the NOxPrint 3.0.3 Start menu shortcut. Local case history is stored separately. Retain or dispose of it according to the data owner's policy. Version 3.0.3 reuses version 3.0 history for the same recording folder, content and mapping. The bundled demo folder has its own queue in each installation.

## Changed in 3.0.3

A recording is no longer refused because its clock jumps forward. The missing seconds become blank rows, and the source note says how many there were. A clock that runs backwards is still refused. Recordings refused earlier for a jump are analysed again and keep their reviews. The model, limits and forecast are unchanged.

## Changed in 3.0.2

The Simulation lab charts are now drawn by NOxPrint itself, because Qt Charts is offered only under GPLv3 or a commercial licence. The build also leaves out Qt Virtual Keyboard and adds a licenses folder. The model, limits, forecast and case history are unchanged.

## First five minutes

1. Open the **Command center**. Six bundled public recordings include five Parquet examples and a CSV. The CSV is a sample input. These files do not represent six independent confirmed engines. Examine the different counts for alerts, unscored runs and open investigations.
2. Select **Engine B**. The first flagged check spans minutes 383–421. An alert means the pattern warrants investigation. Neither the score of 0.978 nor the 28 flagged checks out of 141 establish the physical cause.
3. Select **SCR catalyst** or **NOx sensor** on the model. Rotate the engine by dragging, pull the separation slider, inspect the cutaway, then press Play under the plots. A component view selects a relevant signal where available. Drag either plot to align the readings at a common elapsed time. The geometry, mechanisms and gas particles are generic illustrations. They do not measure an individual truck's internal state. Use Simulation lab for the independent 3D experiments.
4. In **Diagnostics**, read the suggested check and the sensitivity table. Inspect the alternative hypotheses and nearest profiles. Compare **Engine E**. Its within-trip score stays below the change threshold, yet its peer comparison is elevated and the example has a recorded catalyst code. Investigate it too.
5. In **Forecasting**, read the 30-minute range, compare the fitted model with a repeated recent median, and look at retrospective replay. A gap or stale tail can suppress the outlook. A low error on a few overlapping origins cannot establish general performance.
6. In **Investigations**, select the intended case, choose Record review and mark a practice note as a demo. Set an owner, priority and next check. Attach a small approved PDF, text, CSV, PNG or JPG file if needed. Use **Reports** for the handoff. The JSON snapshot is an explicit bridge to a separate, optional team workspace.

The top selector follows a case across pages. Ctrl+1 through Ctrl+9 open the pages. Ctrl+O opens a folder, Ctrl+R records a review and F5 refreshes. Switching campaigns resets the filter. Each launch starts in Demo to avoid disclosing a previous campaign on a shared screen.

## Data contract and comparisons

Scan an immediate folder of completed CSV/TXT, EPA Excel or compatible Parquet recordings. Use at least 93 minutes of usable one-second driving. Missing measurements, gaps and cold operation can require more. Use these CSV headers and units.

| Column | Meaning |
|---|---|
| time_s | Elapsed seconds |
| nox_ppm | Tailpipe NOx concentration in ppm |
| co2_pct | CO2 concentration in percent |
| co2_gs | CO2 mass flow in grams per second |
| exhaust_c | Exhaust temperature in degrees Celsius |

CSV estimates NOx mass, uses a temperature proxy for cold operation and lacks calibration and regeneration flags. The Data studio mapping dialog can translate supported units. A saved mapping is scoped to this filename in this campaign. Check it when the logger changes. Automatic conversion rounds to seconds, averages duplicates and leaves missing seconds blank. It never modifies the original file.

Optional numeric fields use exactly dpf_kpa, egr_cmd_pct, egr_actual_pct, def_gs, boost_kpa, fuel_gs, nox_in_ppm and cylinder_1_c through cylinder_6_c. The suffix denotes the unit. Inspect a trend or the EGR and cylinder spreads. No trained DPF, EGR, dosing, boost or injector failure diagnosis is implied. Plot points summarize up to one minute and require 30 readings. Eligibility of the model checks follows its separate five-minute rules.

For longitudinal review, keep dated runs in the same campaign. Enter a stable, de-identified engine ID, observation date and optional service context for each. Earlier runs must have an exact asset match and an earlier date. The later run shows the two NOx-to-CO2 ratios computed on common conditions. Bins span 25 °C and 5 g/s of CO2 flow between 250 and 400 °C. Each bin needs at least 120 eligible seconds per run, with at least 300 seconds of total matched exposure. Each pair uses the smaller bin duration as a weight. A different mix of shared conditions may apply to each pair. This is a descriptive comparison. Do not infer repair success, component life or causal degradation.

## Analytics and limits

- The frozen classifier consumes 20 features and evaluates 600 trees. Its input and cutoff hashes are verified at loading. The software retains the 1.4 analytical gates and the MATLAB-compatible 2.0 inference function. See VERSION_1_4.md for locked results.
- At the peak check, one group of features at a time is replaced with its run median. The table shows the original score minus the rescored result. Negative values are allowed. Replacement can create unusual combinations. Unlike additive decompositions, these values need not sum to the peak.
- Nearest profiles use Euclidean distance on three medians divided by fixed reference scales of 25 °C, 5 g/s CO2 and 20 ppm NOx. Matches are exploratory. An apparent neighbour is not a workshop-confirmed precedent.
- Forecast replay uses every fifth eligible window index after sufficient recent history. Targets start after the last input window and contain at least 20 complete windows wholly in the next 30 minutes. Values in the interface are multiples of the run median. Overlapping origins are correlated. The separately recorded retrospective study gives each truck equal weight and reports log error. Keep those measurements separate.
- The training-range warning checks median exhaust temperature, CO2 flow and NOx ratio. The scan history tracks eligibility, errors and alert counts. Changes in cohort composition affect those counts. The application does not estimate calibrated failure probabilities or remaining useful life.
- Prioritize independent confirmations before use on any fleet. The supplied examples and fault injections cannot substantiate field reliability, regulatory compliance or saved labour. The software has no connection to vehicle controls.

## Automation and review

**Refresh** hashes each supported recording and reuses unchanged successful analyses. A changed name, file, version or mapping changes the case identity. Corrected imports are retried. Archive a report before removing a file from the monitored folder. An error is visible in the queue, and a short recording stays unscored. Keep the logger's temporary copies outside the input directory.

For automatic checks while the desktop is open, save a polling interval in Automation. The monitor checks names, timestamps and sizes. Use manual refresh to detect a byte change with unchanged attributes. A saved reporting folder enables automatic output on scans, including manual refresh. Each batch gets a new directory with a fleet workbook, unresolved finding reports and a final complete.json marker. Treat directories with no completion marker as incomplete. Disable export by clearing the destination and saving. Monitor disk space.

For unattended runs, preview .\schedule_scan.ps1 -Folder 'C:\Engine logs' -At 07:00 from the Windows release. To register an approved daily task explicitly add -Install. The task runs in the same signed-in account. The --scan FOLDER command returns 0 on successful processing, 2 on partial import failure, 1 on an empty folder, export failure or other fatal error. The CLI writes no output files unless a report destination was configured. The separate --check FOLDER --out REPORT.csv path keeps its original behaviour.

The workbench uses local, self-attributed review entries. Record a verification step before marking a case resolved. Use Reopened for a previously closed investigation. The local workflow is flexible and does not enforce corporate authority. The optional PostgreSQL service has a distinct review log with role checks. There is no automatic synchronization. See service/README.md in the source package.

Review exports contain source names and may include notes, column names, error messages and attachment references. Review the output before sharing. Attachments remain in the local database. To exchange evidence follow an approved process separately. Original text and technical field names are preserved in German reports.

## Storage and privacy

The current Windows profile stores version 3 campaigns in %LOCALAPPDATA%\NOxPrint\queues-v3, one SQLite file per resolved folder. The database includes derived signal summaries, check features, metadata, attachment contents, user-entered names, review history and scan settings. It does not copy full raw trips. Storage relies on profile permissions. No additional encryption or authenticated local identity is provided. Use approved, restricted locations. SQLite serializes writes. After a conflict refresh, verify the current evidence and re-enter the note. Version 2 data stays in its own queues folder. No automatic migration is attempted.

## Rebuild and check

Use a dedicated 64-bit Python 3.11 environment on Windows with requirements.txt, requirements-dev.txt and PyInstaller 6.22.3. The optional service uses its own requirements. Tests use public samples. The current source bundle already contains the Blender frames and movie.

1. Run python -m pytest -q tests and python -m ruff check src tests tools experiments film run_app.py business powerbi service.
2. Run python experiments/diagnose_check.py with GNU Octave available. For MathWorks MATLAB follow matlab/README.md and run test_nox_diagnose. Record software versions separately.
3. Run .\tools\build_app.ps1 for the directory build. The script refuses to overwrite an existing build. Pass a separate release suffix when testing. Keep NOxPrint.exe with its _internal directory.
4. In an isolated Windows profile, run NOxPrint.exe --studio-check NEW_DIRECTORY with QT_QPA_PLATFORM=offscreen and QT_QPA_FONTDIR pointing to Windows Fonts. Verify nine images and six reports. Check import, review and replay interactively before a supervised trial.
5. Run python tools/windows_zip.py followed by .\tools\build_installer.ps1 for the 3.0.3 distribution and extraction self-test. A certificate holder must approve and sign a production build. Never bypass Windows protections. Run python tools/source_zip.py from an indexed checkout for the separate public source archive.

The optional desktop test uses the bundled samples. Do not use a profile containing private review notes for screenshots or shared exports. See RELEASE_3_PLAN.md for field evaluation and external sign-off.
