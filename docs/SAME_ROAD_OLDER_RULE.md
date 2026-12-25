# Same Road score, second try on older trucks: rules written before the results

Written 25 December 2026. Eight EPA workbooks had been downloaded, and none had been opened.

**Why a second try.** The first version [failed two of three rules](SAME_ROAD.md) on recordings of 2017, 2019 and 2021. That result stands. Nineteen variants were then compared on the opened recordings. **None helped the newer trucks**, where the driving moves NOx little. On recordings of 2011 to 2015 most of them helped. So the question is now narrower: does the score work for **older trucks with a catalyst**?

**What changed**

- Only **half** of the learned effect is taken out. It was chosen because it made few recordings worse and gave the clearest answer in a simulated exam of eight families.
- The model learns from all 276 opened recordings.
- The main measure is the mean gap over the three ways of cutting a trip, not the typical cool/hot gap alone. The typical gap jumped too much from group to group. Under the first measure this version would do poorly: 1.25 to 1.23 times on seen data.

**Exam, once.** All EPA workbooks of 2011 to 2015 from trucks with a catalyst that were never opened: ASZXH05.23FA, BFMXH06.7B23, ACEXH0912XAP, CFMXH06.7A24, CHMXH05.1JTP, CFPXH03.0F1B, DNVXH07570SB, BCEXH0912XAP. Copies are left out. A recording needs 40 windows and each half 15.

| | Rule |
|---|---|
| O1 | Mean gap at least 10% smaller (in logarithms) |
| O2 | Mean change below zero, with its whole 95% range over engine families |
| O3 | At most 15% of recordings get a gap more than 1.1 times larger |

**What was known before**

- On 110 seen recordings of 2011 to 2015: 17% smaller, range -0.139 to -0.026, 5% worse. Three of 18 families give most of it.
- Drawing eight of those families at random, all three rules would pass in about 83 of 100 cases.
- Two pairs of exam families are close to each other or to families in the training data (the 15-litre Cummins and the 6.7-litre Ford). They count as different recordings, and pairs that differ only by year count as one family in O2.
- Whatever comes out, it says nothing about trucks from 2017 on.
