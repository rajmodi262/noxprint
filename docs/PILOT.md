# NOxPrint 3.0.1 pilot toolkit

This companion adds offline recovery, a blinded evaluation workflow, MATLAB verification and team service checks to the Windows Studio release. The installer, model and decision threshold are unchanged. Run the commands from the extracted source root with the project's Python dependencies installed. The enterprise owner still decides whether any site may use real records.

## Before a shift

Use completed, approved and de-identified recordings. Keep originals and backups in access-controlled storage. Do not put the backup in a watched folder. Close Studio and pause scheduled scans before a recovery drill. Use a new backup name every time.

~~~powershell
python tools/queue_recovery.py backup "D:\Backups\shift-001" "D:\Logs\campaign"
python tools/queue_recovery.py verify "D:\Backups\shift-001"
python tools/queue_recovery.py restore "D:\Backups\shift-001" "D:\Logs\recovery-test"
~~~

The last directory must exist and have no Studio queue. On Windows use a local NTFS profile. The tool makes a SQLite snapshot and checks table names, JSON, attachment hashes, evidence references, row counts and a file digest. It refuses to replace a queue. Trust the backup source separately. This digest detects corruption and cannot authenticate a backup. The backup contains private case notes, filenames and attachment bytes in plain form. Retain the original recording files separately.

For a drill, copy the original inputs with their same names into the new directory before opening Studio. Restore the queue, rescan and inspect a known note and attachment. Changed inputs acquire new identities. The bundled demo path has its own identity, so use an ordinary campaign for migration. Automatic export and folder watching stay off after recovery. Windows Task Scheduler jobs are managed separately. If the drill fails, keep the existing queue intact and investigate the discrepancy.

## Run the MATLAB check

The companion ZIP contains only model constants, test functions, derived public sample features and reference outputs. Keep the ZIP in a new MATLAB Drive folder. In MATLAB Online run the following commands from that folder. Use an empty destination each time.

~~~matlab
unzip('NOxPrint_Verify301.zip')
cd NOxPrint_Verify301
report = verify_studio
~~~

The function compares all four class scores and flags on 228 scenario checks, then timestamps, scores and flags on 500 checks from six sample exports. The two sets can include the same source trip. The four-panel figure separates the unchanged Engine C recording from three simulations. The console also runs older baseline and forecast arithmetic tests. Save the console output with the runtime version for the evidence record. Numerical parity does not measure field performance.

To recreate the archive locally use `python tools/matlab_pack.py --octave --out NEW.zip`. Omit the Octave option to build without running it. The packager uses a disposable profile.

## Supervised field evaluation

1. Agree on exclusions, minimum coverage, acceptable misses and false alerts with the engineering lead before revealing any outcomes. Reserve complete new engines. Exclude demos and training trips. Each case represents one trip, or a single failed import when no trip could be read.
2. The coordinator runs the preparation command below and saves the printed checksum separately before obtaining labels. Use a new output directory outside the campaign.
3. Keep coordinator.json restricted. It contains trip names, predictions and the private case map. Provide a technician with reviewer.csv and separate approved, de-identified evidence labelled by the same trial IDs. Never give the technician the private map or model outputs during labelling.
4. The reviewer records one outcome per row. Use confirmed_fault or confirmed_control with an independent evidence reference. Use unknown when unresolved. Preserve all IDs, including failed imports. Obtain the returned CSV before evaluating.
5. Run evaluation with the previously saved checksum, then inspect every miss and abstention. Use a new output file for each assessment.

~~~powershell
python tools/field_trial.py prepare "D:\Logs\campaign" "D:\Trials\trial01"
python tools/field_trial.py evaluate "D:\Trials\trial01\coordinator.json" "D:\Trials\returned.csv" SAVED_CHECKSUM "D:\Trials\outcomes.json"
~~~

Sensitivity is alerted confirmed faults divided by scored confirmed faults. The false alert rate is alerted confirmed controls divided by scored confirmed controls. A null rate has no denominator. The high peer comparison alone does not count as a change alarm. Unknown outcomes and unscored cases stay visible. The coordinator must check engine independence, duplicates across files, genuine evidence and blinding. The script cannot establish those conditions. No field performance, time savings or repair authorization follows from the rehearsal.

## Team service and release boundary

See [the service guide](../service/README.md) for the isolated PostgreSQL drill, access rules, paging and readiness endpoints. Run a restoration exercise under the site's own policies before a shared rollout. Obtain managed identity, TLS, request limits, approved logging and retention, recovery targets, signed distribution, data-owner approval, incident ownership and a separate engineering review. The supplied test cluster is disposable and isolated from configured databases.
