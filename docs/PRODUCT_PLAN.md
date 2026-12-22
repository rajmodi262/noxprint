# NOxPrint 2.0 | Engineering product plan

## The decision this tool supports

A test engineer returns from a heavy-duty diesel trial with a folder of exhaust recordings. Before the next shift starts, which runs deserve investigation, what should the next engineer check, and which recordings need collecting again? The unit of work is **one trip in one version of one input file**. An alarm is evidence for review. A technician confirms the cause independently.

## Design around the shift

1. The analyst drops completed files into a local folder. Scan once or use a scheduled Windows job under the same account. Keep originals untouched. Do not require an administrator, network, BI server or MATLAB to use the desktop tool.
2. Look first at persistent changes, then signals the instrument cannot judge and elevated same-temperature readings. Keep all quiet trips visible. Search by run and filter unresolved work. Treat a missing forecast as missing evidence.
3. Read the plot, quality warnings, baseline, skipped checks, alternative explanations and next check together. Compare a known miss with an alert. Explore simulated changes in the separate engine lab without creating operational cases.
4. Assign an owner, decide a next step, record evidence and save. A different shift must be able to read the reasoning in an offline report. The local analyst records the returning review with UTC time. Review the report for identifying details before approved sharing.
5. Repeat the scan. Reuse unchanged analyses. Changed content must go through review again, even under the same filename. Preserve earlier decisions for audit.

## Acceptance and evidence

| Internship activity | Product capability | Test for release | Evidence still needed for adoption |
|---|---|---|---|
| Engine telemetry | Import 1 Hz logs with quality checks and separate peer comparison | A mixed folder with a damaged file still returns other cases. A short drive cannot pass as quiet. | Agree channel definitions, units, operating regimes and exclusions with the data owner. |
| Python and MATLAB diagnostics | Frozen four-class model, persistent change and engineering checks | Compare class scores and threshold decisions on identical feature rows, including simulated scenarios. | Run on the team's MATLAB release. Independently label real faults. |
| Forecasting | Conditional 30-minute NOx per CO2 outlook with a range | Withhold stale forecasts. Retain gap and target separation tests and publish eligible counts. | Compare error, interval coverage and availability against persistence on new engines. |
| Windows tools and automation | Offline queue, incremental folder scan, scheduled command, existing CSV export | Package on Windows, repeat scan without duplicating work, check changed inputs and error exits. | Test IT policy, signing, unattended permissions and larger folders on the target devices. |
| Engineering communication | Owner, disposition, UTC history and one-case HTML handoff | Reload a decision, reject stale edits, read exported evidence offline and escape pasted markup. | Have a second person interpret the handoff, record feedback with consent and repeat after fixes. |

## Implementation order and boundaries

**Release 2.0.** Keep the validated research files and forecast evaluation separate from interface work. Wrap the Python analysis with a versioned local case store. Use one desktop and scheduled scan path. Bind review history to input content and analysis version. Serialize competing writes. Report errors separately from scientific abstentions. Keep the 3D lab and legacy CSV command. Add a portable MATLAB tree evaluator and a reproducible parity test. Ship a demo, operating guide and source alongside the Windows build.

**First supervised trial.** A data owner approves de-identified recordings and retention. A calibration engineer reviews units and conditions. A technician independently labels outcomes before seeing the model. Run in parallel with current work. No alerts go to vehicle controls or maintenance systems. If identifying data is exposed, a known-missing channel is treated as healthy, or a reviewer interprets a signal as authority to replace hardware, stop and correct the workflow.

**Evaluation.** Reserve entire engines for testing. Separate simulated changes, unchanged recordings, recorded fault codes and workshop-confirmed failures. Count scored and unscored trips, false alerts per engine-hour, misses by fault, detection delay, and forecast coverage by duty cycle. Record sample sizes and uncertainty. Agree acceptable trade-offs with the engineering lead before opening labels. Revisit the silent-failure case even if average performance improves.

**Scale only on evidence.** Prioritize the highest-cost source of rework from the trial. For multi-site use, define authenticated identities, access controls, conflict resolution, retention, model approval and rollback with IT first. The current local history does not authenticate reviewers. A signed installer, shared server, ECU integration, compliance claims and production deployment are outside this release.

## Measuring impact without inventing it

Give reviewers equivalent batches in alternating order, once with their existing process and once with NOxPrint. Start when inputs arrive and stop when a peer can identify the next check. Log hands-on minutes, elapsed minutes, skipped files, wrong decisions, clarification requests and reviewer confidence. Include setup and corrections. Compare paired median differences and show all pairs. A repeat scan benchmark measures software latency only.

| Trial ID | Role and time zone | Set / order | Manual min | Tool min | Correct actions / eligible | Misses | Handoff questions | Change and retest |
|---|---|---|---|---|---|---|---|---|

**Review prompts.** Which run would you inspect first and why? When would you reject this forecast? What additional measurement would change your conclusion? Could a colleague in another time zone act on the report without a call? Record disagreements and the decision owner. Use a real review only with permission. Leave the table empty until then.
