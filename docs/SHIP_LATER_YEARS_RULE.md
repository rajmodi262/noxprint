# The ship, later years: rules written before the result

Written 20 December 2026, after rules S1 and S5 failed on the hand-written rounds of 2022.

**What was known.** Yearly and 100-round averages of 2023 and 2024 had been looked at, so it was known that the cylinders drift little inside those years. No alarm method had ever been run on them. The method below was built on 2022 only, with 48 settings tried.

**Why the old method failed.** It judged averages of 12 rounds against the 5 most similar ones. People round the numbers and repeat them in more than half of the rounds, so a few values are too noisy. Its limit was 26 °C, which is above the 25 °C it had to find.

**New method.**
- A block is the average of 24 rounds, about one day of running.
- Each cylinder's gap to the other five is compared with a straight line in load (average temperature) and speed, fitted on the last 480 rounds, at least 240.
- The limit is the 99th percentile of the 2022 blocks. It is fixed before 2023 and 2024 are opened and is the same for both years.
- Every year starts again without a past.

| Rule | Pass |
|---|---|
| S7. 25 °C added to one cylinder (**simulated**) is found | at least 80% of blocks, in 2023 and in 2024 |
| S8. Unchanged blocks that alarm | at most 10%, in 2023 and in 2024 |

Also reported, no rule: 15 and 40 °C, the year 2025, which has too few rounds, and a change that grows slowly over 240 rounds.

S1, S3 and S5 stay failed, whatever comes out.
