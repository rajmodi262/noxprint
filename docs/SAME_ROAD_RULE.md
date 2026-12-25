# Same Road score: rules written before the results

Written 25 December 2026, before this method was run on the exam recordings.

**The question.** Two trucks drove different trips. Which one really makes more NOx, and which one only had an easier road? A fair score should give the **same truck** the same level in cool and in hot driving.

**The score**

1. NOx per CO2 is measured in five-minute windows, as in the app.
2. A gradient boosting model learns how it moves with the driving **inside** a recording: CO2 flow, exhaust heat, power, boost, speed and temperatures. Each truck's own level is taken out before learning.
3. That effect is subtracted. The middle of what is left is the truck's score.

**The check.** Each recording is cut in two in three ways: cool and hot exhaust, light and heavy work, slow and fast. Each half needs 15 windows, and a recording needs 40. The gap between the halves should shrink. The faults of a truck are not known, and nothing is simulated.

**Exam.** EPA recordings of 2017, 2019 and 2021, once. Copies are left out, and so is every engine family the model learned from (CFMXH06.7B23).

| | Rule |
|---|---|
| R1 | The typical gap between cool and hot driving gets at least 15% smaller (in logarithms) |
| R2 | Mean change of the gap over the three ways is below zero, with its whole 95% range over engine families |
| R3 | At most 25% of recordings get a gap more than 1.1 times larger |

**What was known before**

- Everything was chosen on 185 recordings from 2011 to 2016 and 2018, 33 engine families. There the cool/hot gap fell from 1.40 to 1.26 times, 32% smaller. The gap got smaller in only 61% of the recordings.
- Exhaust heat alone, as a model or as a simple curve, did less.
- **The exam recordings are not new to the project.** They were opened before to test the fault alarm. They were never used for this question or for choosing this method, but a truly unopened year would be stronger evidence.
- A smaller gap shows a fairer comparison. It does not show that a truck is broken or sound.
