# If it were used in service

Last changed: 20 December 2026. Nothing here has been tried with a customer. Numbers without a source are marked as my estimate.

## Why a trial, when products exist?

Products exist and are further along. I have not tested any of them.

| Product | What its maker says it does |
|---|---|
| [Cummins connected diagnostics](https://www.cummins.com/engines/heavy-duty-truck/fleet-management-resources) | Remote diagnosis and early warnings for its own engines |
| [Detroit Connect](https://www.fleetowner.com/equipment/article/21254372/aftertreatment-diagnostics-and-best-practices) | Tells a fleet about faults of different importance |
| [Noregon TripVision](https://www.fleetmaintenance.com/equipment/article/55304291/aftertreatment-system-diagnostic-tools-for-technicians) | Remote diagnosis for trucks of all makes |
| [Wärtsilä Expert Insight](https://www.wartsila.com/marine/services/lifecycle-agreements/expert-insight-service) | Rules, machine learning and experts for ship engines |
| [Everllence CEON](https://www.everllence.com/marine/solutions/digital-marine-products/ceon), formerly MAN | Collects and watches data of its ship engines |
| [Cat marine monitoring](https://www.cat.com/en_US/by-industry/marine/marine-product-support/marine-engine-monitoring.html) | Remote watching and help by the dealer |

NOxPrint is not a rival to these. It is a small, open test of one question: how much does an engine's own normal add? A trial is worth it only if that question matters for engines whose owner sees the raw data.

## Or simply change sensors by the calendar?

- **Calendar,** for each engine and year: price of a change ÷ years between changes.
- **Watching:** cost of all checks + false alarms × cost of a wasted look + missed faults × cost of a late repair.

The calendar wins with cheap sensors and a fixed visit anyway. Watching wins when the part is expensive, when a failure stops the engine, or when faults come at very different ages. I have no real prices, so no winner is named. [The calculator](<../business/Downtime calculator.xlsx>) takes yours.

## Work for one engineer

The computer needs about 13 seconds for 165 trips, so the person is the limit. 100 engines checked once a day with 5% alarms are five looks. At 5 minutes each (my estimate) that is 25 minutes.

The app's limit stays fixed, because all results belong to it. This is what another limit would do on the sealed engines. They had been seen, so it is not a new test:

| Limit | Nothing added | 5-point loss | 10-point loss |
|---|---|---|---|
| 0.90, more careful | 2% | 69% | 87% |
| 0.936, as published | 1% | 57% | 80% |
| 0.97, quieter | 0% | 35% | 60% |

## What can go wrong, by risk

Severity, frequency and "hard to notice" are my estimates from 1 (low) to 5 (high), and the risk is their product. A workshop must set its own.

| What goes wrong | Sev. | Freq. | Hidden | Risk | What helps |
|---|---|---|---|---|---|
| Fault was there from the first minute | 4 | 3 | 4 | 48 | Comparison with other engines, and an older recording |
| Sensor slowly reads too low | 4 | 3 | 4 | 48 | Not found. Compare with a second sensor once a year |
| Fault comes and goes | 3 | 3 | 4 | 36 | Not found unless it lasts about 15 minutes of each half hour |
| Weak catalyst and low sensor at once | 4 | 2 | 4 | 32 | Partly found: 72% of checks at 20% low, 40% at 50% low |
| The nightly check stops, and nobody looks | 4 | 2 | 4 | 32 | `NOxPrint log.txt` must have a new date each day |
| Alarm after a change of route | 2 | 4 | 3 | 24 | Look at load and route first |
| Wrong part named | 3 | 3 | 2 | 18 | Check the sensor before changing a part |
| New engine software changes the normal | 3 | 2 | 3 | 18 | Learn the normal again after an update |
| Exhaust or CO2 sensor dead | 3 | 2 | 1 | 6 | Named by the app since version 1.3 |

## Changing the model

Start when the share of trips flagged or not judged doubles against the month before, or after a change of sensor, recorder or engine software. The share of flagged trips where a repair found something is the third number to watch.

1. Write down what is wrong now, with numbers.
2. Add new engines for training. Set whole engine families aside, unopened.
3. Write the pass rules and lock their fingerprint.
4. Train, then freeze model, limits and code together with a new version number.
5. Open the sealed families once. Publish pass and fail.
6. Run both versions side by side for a month and compare every different answer.
7. Switch, or not. A person other than the author signs.

**What a safety engineer would still ask for:** written requirements with a test for each, an independent reviewer, a hazard analysis with the customer and a defined use. None of these exists yet.

## Privacy and data law

I am not a lawyer, so ask one before storing customers' data.

- NOxPrint sends nothing and reads only files that a person opens.
- **Trips can be personal data.** Times and speeds can show who drove and when. GDPR applies in Europe, the Digital Personal Data Protection Act in India.
- **Engine data belongs in the contract.** In the EU the [Data Act](https://digital-strategy.ec.europa.eu/en/policies/data-act) has applied since 12 September 2025. Users of connected products have a right to the data that they produce.
- **If a customer says no,** do not collect. One file can be checked on the customer's own computer.

## One page for a technician

**What the alarm means:** this engine lets out more NOx than it did a few hours ago, or its sensor behaves oddly. It does not mean that a part is broken.

| The app says | Look first at | Then |
|---|---|---|
| Less NOx being removed | Load and route of the second half. DEF level, quality and dosing | Exhaust leaks, then the catalyst |
| A drifting NOx sensor | The sensor against a reference or a new one | Its wiring |
| A stuck NOx sensor | Plug and wiring | The sensor |
| The reading never changes | The sensor and its plug | Record again |
| Not enough data | Was the drive long and warm enough? | Record at least 93 continuous warm minutes |

**Exercise, 20 minutes:** open Engine C and press "Hide a fault". Guess five times and note your score. Then open Engine B. It raises an alarm with nothing added. Say why you would not change a part.

**One sentence for the customer:** "We compared your engine with its own first hours. NOx per fuel [stayed the same / rose by a factor of …], so we [did nothing / checked …]."

## Other engines and places

Not tested, because no open data was found: rail, NOx of a generator at constant load (cold driving is rare there, so the cold reference is often missing), dust, biodiesel and other fuels, hybrid trucks, warranty claims. Road tests up to 40 °C are in the data, and heat raised no more alarms.
