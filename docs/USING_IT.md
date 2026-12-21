# Using the app and the report

Last changed: 20 December 2026, for version 1.3.

## The app

| Place | What you can do |
|---|---|
| **Engine** | Choose one of five samples. Engine E has a real fault: an active catalyst code and a failed official NOx test |
| **Exhaust** | Watch the gas pass the catalyst and the sensor draw the engine's print. A wider ridge means more NOx than usual for this engine. Red is an alarm, and red stripes mean that the sensor itself may be wrong |
| **Mountains, Heat, Report card** | The same trip as a road, by exhaust temperature, and as a result card. "Save report" writes a web page |
| **Ship engine** | Real temperatures of a navy ship, the engine in parts, and the tests with real damage |
| **Details** | The exact values, the proof behind an alarm and a forecast for the next half hour |

- **Break a part:** click the catalyst or the sensor, again for more damage. Set the size with the slider and drag the yellow flag to move the start.
- **Hide a fault** and let someone guess. The answer also says when NOxPrint is wrong.
- **Right-click** to copy the result, keep this trip's line for comparison, or hear the trip as a tone.
- **Keys:** F1 help, F11 full screen, Ctrl+O open, Ctrl+S save the report, Page Up and Page Down for the parts of the ship engine.

The print, the mountains, the towers and the alarms come from the result. The gas, the broken parts and the ice only illustrate it.

## Your own files

"Open" takes one CSV file or a whole folder, and you can also drop them on the window. A file needs one reading per second, about 1.5 hours of warm driving and five columns: time, NOx after the catalyst (ppm), CO2 concentration, CO2 mass flow and exhaust temperature. `example.csv`, next to the program, shows the format. Semicolons with decimal commas work, too.

A folder gives one table with a row for every trip. A damaged file gets a row that says why. "Highest score" shows how close a quiet trip came to the limit of 0.94. You can stop the check, and the finished rows are saved.

Windows can run the folder check by itself, for example every night with Task Scheduler:

```powershell
& "C:\path\to\NOxPrint.exe" --check "C:\path\to\trips" --out "C:\path\to\table.csv"
```

`--out` is optional. Each run adds one line for every trip to `NOxPrint log.txt` next to the table. The exit code is 0 when the table is saved and 1 when the folder or file does not exist.

**Good to know**

- Everything stays on your computer. NOxPrint does not use the internet.
- It has been tested only on EPA recordings, so results from other files are trials.
- It needs OpenGL 3.3 and about 600 MB of memory. `--simple` opens a flat view for old graphics cards. The pages were checked at 100 to 200% screen scaling.
- When the alarms do not point clearly to one pattern, the text names a second one ([how well this works](../experiments/second_pattern.txt)).

## The Power BI report

There are two reports on the same data.

### Eight pages to present

![The eight pages](../powerbi/eight_pages.png)

Open `powerbi/NOxPrint dashboard.pbip`. Every page has the same parts: pages and filters on the left, the question and the finding in a box at the top, a moving 3D machine, three key numbers and one or two charts. Everything is linked. The colours are charcoal and gold; red means failed or missed.

- **Filter:** click a button on the left, or use the Filters panel on the right. Hold Ctrl for more than one.
- **Buttons in the 3D scene:** each one shows the machine another way: cut open, whole, pulled apart, close up.
- **Click the 3D scene:** a cylinder, a damaged part or a piston filters the page or shows its details. Click it again to undo.
- **Turn it:** drag with the mouse. The wheel moves closer or away.
- **Look deeper:** on the Ship engine page, the plus sign at a year opens the engine speeds.
- **Change page or clear all filters:** in Power BI Desktop, hold Ctrl when you click these buttons.

| Page | Question | What moves | Data |
|---|---|---|---|
| Ship engine | Which cylinder drifts away? | Pistons, valves and camshaft run; colours show hot and cool cylinders | Ship main engine, exhaust temperatures. No NOx |
| Injector | Can one blocked hole be seen? | Needle, coil and spray of a cut-open injector; blocked holes stay dark | Marine diesel on a test bench, real blocked holes |
| Exhaust | Who notices a weak catalyst? | NOx balls flow through filter, urea spray and catalyst | Truck engines. The faults are simulated |
| Faults | Is real damage found? | Turbocharger, cooler, pump and filter, cut open and damaged | Marine diesel on a test bench |
| Workshop | Which of 5,045 trucks first? | Trucks drive to the workshop, as many as the slider says | Truck fleet with real repairs |
| mtu engines | What is normal for them? | An engine builds itself with the cylinders of the chosen type | Official EPA type tests, no running data |
| SQL | What did the cleaning do? | Rows fall in, bad rows drop out, clean rows become views; below it the real SQL and its answer | PostgreSQL log of every cleaning step |
| Proof | What worked and what did not? | One piston per rule; failed rules stand still and are listed in words | All 29 rules, 20 passed, 9 failed |

Power BI has no 3D visual like this, so the project brings its own: [engine3d.js](../powerbi/visual/engine3d.js), written in WebGL without any library. It reads the same tables as every other visual. The engines come from Blender and are illustrations.

If a page shows a grey box instead of the engine, the security settings of Power BI block custom visuals.

### Seventeen pages with all details

![The seventeen pages of the Power BI report](../powerbi/pages.png)

Open `powerbi/NOxPrint.pbip` in Power BI Desktop. Every page has filters in two places: as buttons on the page and in the Filters panel on the right, where a filter that is on turns amber. The line at the bottom says which filters are on.

- **More than one value:** hold Ctrl.
- **Page buttons and "Clear filters":** hold Ctrl and click. "Clear filters" resets the buttons on the page. A filter set in the panel is cleared there, with its eraser.

| Pages | Question |
|---|---|
| Break it | What happens when you damage an engine, and which method notices? |
| Used or not | Which data, readings, methods and tools were used, dropped or never used, and why? |
| SQL | What did the cleaning change, and which SQL is behind the numbers? |
| Guess | Can you name the fault better than NOxPrint? It is right in 5 of these 8 trips |
| Ship engine, Ship sensors | How did each cylinder change over the years? |
| Real faults, Injector, New engine, More engines | What was found on engines with real damage, and what failed? |
| mtu engines | What is the normal NOx level of 16 mtu models? |
| Fleet, Downtime | How many repairs are found, and what does an outage cost? |
| Smoke, X-ray, NOx prints, Lamp wall | How do all the truck engines compare? |

### The SQL behind it

```
files  ->  raw tables  ->  clean tables  ->  33 views  ->  Power BI
           (all text)      1_clean.sql      2_report.sql
```

| File in `powerbi/sql` | What it does |
|---|---|
| `1_clean.sql` | Turns text into numbers and dates, removes or flags bad rows, and writes down how many and why |
| `2_report.sql` | One view for each table of the report |
| `3_questions.sql` | 22 questions with joins, window functions and common table expressions ([answers](../powerbi/answers.txt)) |

The report opens without a database: it then reads the same views, saved as files. To let it read PostgreSQL, close Power BI and run this. It asks for your PostgreSQL password and does not store it.

```powershell
python -X utf8 powerbi/database.py
```

Then open the report and press Refresh. The first time, Power BI asks for the user (`postgres`) and the password on the tab Database. It also says that the connection is not encrypted; this is fine here, because the database is on the same computer. To go back to the files, choose Transform data, Edit parameters, and set `Source` to `Files`.

The pictures, such as the NOx prints, are drawn in Python from the clean tables. After moving the project or changing data, run `python -X utf8 powerbi/build_kit.py`, which makes everything again. It also needs the database, and sets the report back to the files.
