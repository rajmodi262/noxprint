# An unseen engine with unseen faults: rules written before the results

Written 20 December 2026. The engine is a 6-cylinder marine diesel, type L6160, 220 kW (Xie, Mo and Jia, Scientific Data 2026, figshare record 31998342). It has 10 induced faults at 4 loads: 40 fault runs and 4 normal runs.

**Opened before writing this:** the paper's text and the 4 normal runs. **Not opened:** all 40 fault runs. File hashes are in `experiments/unseen_engine_hashes.txt`.

**What the files really hold.** The paper describes about 36,000 rows per file. The published files have 15 rows, taken from one engine cycle, and one row of performance values. So each run is a snapshot of a steady engine. Nothing can be said about how early a fault is found. The authors call these files bench measurements. That cannot be checked from here.

## Method
Each fault run is compared with the normal run of the same engine at the same load. The signs are physical, as in the second marine method: boost pressure, pressure lost in the air cooler, heat made by the compressor, exhaust heat, pressure behind the turbine, peak cylinder pressure, peak temperature, power and fuel per kWh. The expected direction of each sign for each fault was written from engine theory, before any fault run was opened. Nothing is learned from a fault run.

- **Alarm:** one sign moves by more than its limit. The limit is 4 times the noise of the normal runs, and at least 1%.
- **Name:** the fault whose expected directions fit best.
- **System:** the named fault's system. Air path: compressor, air cooler, turbine. Fuel: early injection, blocked nozzle, one weak cylinder, late combustion. Wear: exhaust valve timing, cylinder leak, low compression.

## Rules
| Rule | Pass |
|---|---|
| U1. Fault runs with an alarm | at least 32 of 40 |
| U2. Normal runs with an alarm (odd rows against even rows, 4 runs) | 0 of 4 |
| U3. The right system is named | at least 26 of 40 (always guessing fuel gives 16) |
| U4. The right fault out of 10 is named | at least 16 of 40 (guessing gives 4) |

## Second test: two blocked-injector runs of the first marine engine
These two files (one hole blocked, two holes blocked) were on disk since the first test but had never been opened, because they have no normal part. **Known before writing this:** the authors' paper says that the nozzle was in cylinder 3 and that its peak pressure is lower. So the choice of the sign is not blind. The size of the drop and whether it passes the limit were not known.

The method is the ship idea: compare one cylinder with the others, against how it usually is at this load. "Usual" comes from the reference run and the 13 normal parts. The limit is 1.2 times the largest drop in the normal parts, when each is left out in turn. A load step is at least 5 minutes at one torque, in steps of 500 Nm.

| Rule | Pass |
|---|---|
| N1. Injector load steps with an alarm on cylinder 3 | at least 70% |
| N2. Normal parts that alarm | at most 2 of 13 (known before locking: 0) |
| N3. Parts with another fault that are called a weak cylinder | at most 2 of 13 (known before locking: 0) |
