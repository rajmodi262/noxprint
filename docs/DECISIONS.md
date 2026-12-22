# Decisions

The choices that shaped the project, grouped by subject.

## Testing honestly

1. **The first method failed.** It beat a fixed limit by 14 points on the 2018 trucks and lost by 14 on the 2016 trucks ([result](../experiments/final_2016.txt)). The 2016 files then became training data, and the 2019 and 2021 files stayed sealed.
2. **A result was too good.** The first classifier found 72% of 5-point losses. It was partly reading decimals that the simulation had added. All readings are now rounded to 1 ppm, which cut the result to 57%. A test guards this.
3. **Frozen, then opened.** Model, limits and four pass rules are in `models/frozen.json` with file hashes. The first run crashed before giving a result, and the second passed all four rules.
4. **Copied recordings were removed after the tests.** One sealed truck repeated another, and the recall files held six copies. The results were calculated again, and no rule changed.
5. **The better model was not swapped in.** Random forest found 56% of 5-point losses in cross-validation, the chosen model 51%. Changing it after the sealed test would make that test worthless. The same holds for later ideas.
6. **Failed rules were studied, not hidden.** Better methods were found for naming and for the ship. They are marked "not a new test", because the data had been seen. The ship method got two new exams. It failed the first (38% instead of 80%) and passed the second after a change (97%).
7. **Weak data stays in, with a warning.** The files of the second marine diesel are far smaller than its paper says. Leaving them out after a bad result would be dishonest.
8. **Every small test shows its range.** 10 of 13 sounds like 77%, but anything from 50 to 92% fits it.
9. **The recordings were made worse on purpose**, and harder faults were added. The bad numbers are shown.

## What the result may say

10. **Two views of one engine.** The model compares an engine only with itself, so it misses a fault that was there from the first minute. The app therefore also compares it with 146 others.
11. **Truck results and ship data never stand together.** The ship files have no NOx, so they test only the idea.
12. **The Cold-Start Key is an explanation.** Removing it costs about 2 points of detection.
13. **A second pattern is named when the app is less than 75% sure.** For the second marine diesel, a shortlist may say "cannot tell".
14. **mtu type tests are used only for the limit.** They are averages of healthy engines and cannot show a fault.
15. **The calculator claims no saving.** The share of failures prevented is an input, marked as a guess until a field trial.

## The app

16. **The engine is the subject, in 3D.** A normal dashboard and a flat drive were tried first and were dull. The view is drawn with OpenGL, and a flat view stays as a backup. The ship engine shows no maker's design.
17. **The forecast was replaced once.** The first version was worse than repeating the last half hour when nothing changed.
18. **Dead sensors are refused.** A recording full of zeros once got "No unusual pattern found". The same check found a dead recording inside the recall result.
19. **A very clean truck is not a stuck sensor.** The model called one so. The app now adds that possibility to its text.
20. **The model file is checked before it is opened.** A saved model can run code, so a file with another fingerprint is refused.
21. **The check without a window never waits for a click.** An emoji in a file name once stopped it.
22. **Local storage.** There is no list of recent files. Version 1.4 keeps workbook imports in memory. Explicit exports, the batch log and any crash diagnostics remain on disk.
23. **English only,** with one German page. A second language doubles every text and its tests.

## Left out

24. **One data set.** EngineFaultDB has no time and no run number, so an engine cannot be compared with its own past.
25. **Four files at once.** 32 trips took 5.9 seconds instead of 4.3.
26. **One feature.** "NOx follows CO2" was dropped, because simulated losses follow CO2 too neatly.
27. **Cleaning in Python for the report.** It is now in SQL, where anyone can read each rule. All 88 measures of the report stayed the same. Of 6,432 ship temperatures, 11 changed by 0.1 °C through rounding.
28. **A start picture.** It stayed on top of other windows.
