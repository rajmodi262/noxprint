# NOxPrint 3.0 | Product and verification plan

## Decision and scope

Give a shift engineer a repeatable path from completed heavy-duty diesel logs to a documented investigation. The first five minutes should show a real alert, a known miss, the limits of a forecast, and an actionable review request. Keep offline use independent of the server. A successful demo shows provenance, uncertainty and abstention as clearly as an alarm.

## Release sequence

| Order | Product work | Acceptance check |
|---|---|---|
| 1 | Versioned data layer, CSV mappings, data quality, asset and run identity | Rescan without double counting. A changed file or mapping creates new evidence. Conflicting metadata is rejected. The 2.0 queue remains available separately. |
| 2 | Telemetry, explanation, similarity and longitudinal comparisons | Link each model check to its measurement window. Compare like temperature and load only on the same explicitly assigned asset. Disclose coverage, missing channels and exclusions. |
| 3 | Forecasts and validation | Compare the frozen model against persistence on forward-only targets. Report interval coverage and how many origins were excluded. Keep the original model decision and sample counts reproducible. |
| 4 | Command center, engine explorer, diagnostics, forecasting, data studio, automation, investigations, reports and validation | All use the same selected case. Test filtering, empty folders, malformed input, light and dark, playback, manual mapping and switching views on a small screen. Preserve the simulation lab. |
| 5 | Shift workflow and automation | Save priorities, assignment, evidence, attachments, UTC history and verification. Reject stale edits. Make automated exports opt-in, separate from inputs, repeatable and traceable. |
| 6 | Delivery | Export portable HTML, PDF, Excel and MATLAB inputs. Provide English and German reporting. Verify a Windows distribution, optional per-user installation and a clean source archive. |
| 7 | Optional collaboration | Give an authorized peer a scoped API for an explicitly published case. Test access boundaries and concurrent updates against an isolated store. Keep the desktop useful with no service. |
| 8 | Supervised pilot | Have reviewers assess unseen cases and log their decisions before disclosing labels. Measure time and errors against a matched manual process. A developer cannot supply independent sign-off. |

## Design decisions

- One analyst, one campaign folder per local queue. No cloud upload on startup. A new version gets its own database namespace. An explicit engine ID and observation date are required for trend analysis. Filenames alone are unreliable.
- Preserve the classifier, cutoff, quality gates and 30-minute forecast. Show measured data and simulated interventions separately. Feature sensitivity measures model response to a controlled substitution. It cannot establish a physical cause.
- Show missing or out-of-domain evidence in the same workspace as the finding. No numerical component health grades without ground truth. Additional channels can support inspection before a validated fault detector exists.
- Keep roles at the service boundary. Local notes are self-attributed. An approved deployment needs enterprise identity, certificate management, logging policy, retention, backup, restore tests and an IT owner.
- Test import, review and report workflows with public recordings and controlled fixtures. Never use personal notes, invented reviewers or fabricated savings as product evidence.

## Decisions requiring field evidence

Before any operational decision, agree acceptable missed-event and false-alert rates with the engineering lead, freeze the model and hold out complete engines. Stratify by duty cycle, logger type and ambient conditions. Collect independent work orders, dosing records, confirmed service events, sensor reference checks and censoring dates. Estimate time-to-failure only after that study. Validate each new hardware model separately. Stop the pilot if alerts are treated as automatic work orders or an unscored recording is counted as healthy.

The initial target for automation is to eliminate repeat analysis of unchanged files. Measure active minutes and elapsed minutes separately, including failed imports and verification. Use the paired trial template in PRODUCT_PLAN.md. Require reproducible exports, identifiable sources, no silent errors and a review of every known miss before moving from a local evaluation to a site trial.
