# Test rule: can NOxPrint see a real catalyst defect?

Written on 20 December 2026, **before** any EPA file of test years 2011 to 2015 was opened.

## The real fault

In 2018 Cummins recalled more than 500,000 trucks of model years 2010 to 2015 because their NOx catalysts wore out too early. The California Air Resources Board (CARB) lists the [engine families](https://ww2.arb.ca.gov/truck-bus-cummins-recall-truckstop). The label belongs to an engine family. It does not prove that one tested engine had a bad catalyst on the test day.

## The groups

- **Recalled:** ACEXH0408BAH, ACEXH0408BAL, ACEXH0540LAR, BCEXH0505CAC, BCEXH0540LAQ, BCEXH0912XAQ, BCEXH0729XAC. These are all listed families with a file in those years, except ACEXH0912XAP and BCEXH0912XAP: their catalysts are replaced only after they fail.
- **Comparison:** engines of the same years from other makers that also use an SCR catalyst: Detroit (ADDXH14.8EED, CDDXH12.8FED), Volvo (AVPTH12.8S01, BVPTH10.8S01, CVPTH16.1S01), Hino (BHMXH07.7JVC), Isuzu (BSZXH05.23FA), Ford (CFMXH06.7B23), GM (BGMXH06.6590), Paccar (BPCRH12.9M01). Navistar is left out, because its engines of these years had no SCR catalyst.

## The measurement

Grams of NOx per kilogram of CO2 while the exhaust is at 250 to 300 °C, with at least 120 usable seconds. Comparing at one temperature keeps a cool exhaust from looking like a bad catalyst. Each engine counts once (the middle value of its trips).

This measurement was chosen after looking at one recalled family from the 2016 files (DCEXH0408BAP). That family is therefore not part of this test.

## The peer limit

An engine is "unlike its peers" if it is above the 95% point of the diesel engines from test years 2016 to 2021 that were already open, without DCEXH0408BAP and without the gas engines ECEXH0729XBA. `experiments/recall_test.py limit` writes it to `experiments/peer_limit.json` before any new file is opened.

## What counts as a pass

1. **Separation.** A random recalled engine is higher than a random comparison engine in at least 70% of pairs, and the 95% range from redrawing engine families stays above 50%.
2. **Peer limit.** At least 25% of recalled engines are above the limit, and at least twice the share of the comparison engines.
3. **Wear.** Inside the recalled families, NOx rises with mileage (rank correlation above zero, 95% range above zero).

Every result is reported, also a fail. The frozen within-trip model is run on both groups and reported, but it has no pass rule: a catalyst that is worn all day does not change during a trip, so few alarms are expected.

## Known weak points

- All recalled engines come from one maker, and all comparison engines from others. A difference between makers can look like a defect.
- Makers could certify families at different NOx levels.
- Some recordings may have been made before the catalysts wore out. That makes a pass harder.

## Notes added later

- 20 December 2026, after reading column headers and mileage only, before any NOx result: some 2011 sheets have another layout. They have NOx mass without the humidity correction and no "cold" flag. They are kept. Their cold driving is marked by the 250 °C limit behind that flag, which does not touch the 250 to 300 °C measurement.

- 20 December 2026, after the test: one 2012 workbook repeats the recordings of four trucks under the name of a fifth, and one 2011 recording was stored twice. The first run counted these copies as six extra trips. They are removed (115 trips, not 121). The three rules use one middle value per engine and did not change. The alarm count of the within-trip model did: 10 of 43 judged comparison trips, not 14 of 48.
