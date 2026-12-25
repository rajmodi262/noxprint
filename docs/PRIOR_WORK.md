# What others have done

Found with a short search on 20 December 2026. This is not a full patent or literature search, so NOxPrint should not be called the first of its kind.

| Work | What it does | What is different here |
|---|---|---|
| [Pillai and others, 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC9016636/) | Deep networks predict engine-out and tailpipe NOx from on-board signals. They suggest the gap as a fault check | They trained on dynamometer data and need many engine signals. NOxPrint uses four signals from road trips |
| [Ge and others, 2023](https://www.mdpi.com/2073-4433/14/4/651) | Machine learning watches truck NOx from remote on-board data | NOxPrint compares each truck with itself and names the fault pattern |
| [McKinley and others, PHM Society 2020](https://papers.phmsociety.org/index.php/phme/article/download/1267/phmec_20_1267) | XGBoost predicts NOx sensor failures from repair records and engine snapshots, with explanations | They had real failures, which is stronger evidence. NOxPrint uses one trip and no repair history |
| [Ford patent application, 2010](https://patents.justia.com/patent/20100257846) | Sends outside air past a NOx sensor to find its zero offset | It needs extra valves. NOxPrint changes no hardware |
| Monitors that learn one engine's normal: [US 5309379](https://patents.google.com/patent/US5309379A/en), [US 11300069](https://patents.google.com/patent/US11300069B2/en) | Patents on learning what is normal for a single engine | **So "each engine has its own normal" is not my idea.** I only measure how much it adds for NOx |
| [Faults from the unit's own data only, 2019](https://arxiv.org/abs/1907.06481) | Compares unit-only methods with methods that borrow from similar units | It explains a weakness that I also found: a short normal does not cover all later conditions |
| [Rögnvaldsson and others, 2018](https://link.springer.com/content/pdf/10.1007/s10618-017-0538-6.pdf) | Finds odd vehicles by comparing a bus with its fleet | The opposite choice. NOxPrint uses the own past for the alarm and other engines only as a second view |
| [Cross-sensitivity of NOx sensors, SAE 2013](https://saemobilus.sae.org/papers/cross-sensitivities-nox-sensors-scr-operation-2013-01-1512) | Shows that NOx sensors also react to ammonia | NOxPrint cannot tell the two apart. Too much DEF could look like less NOx removed |
| Production trucks | Compare sensors before and after the catalyst. Some engines calculate the first value instead ([trade article](https://www.fenderbender.com/running-a-shop/operations/article/33026849/diesel-nox-sensor-technology)) | So estimating engine-out NOx without a sensor is not new |

**What is new in this project, stated carefully:** the combination of an engine's own normal level, its own cold driving as the reference, fault patterns from one tailpipe sensor, a frozen test on public road data, and a check on recalled engine families with rules written first. I did not find this combination. Each part alone has been done before.

The same marine runs were also studied in [turbocharger-test-bench-diagnostics](https://github.com/venu131995/turbocharger-test-bench-diagnostics). That project reports physical signs that find 11 of 11 faults and name 10. I read it before making the second naming method here, so physical signs on this data are not a new idea.

**The same idea in medicine.** A blood value inside the normal range can still be unusual for one person. Laboratories call this a [personal reference interval](https://doi.org/10.1093/clinchem/hvaa233). It is the clearest comparison for people without a technical background.

**Why the failed tests are shown.** Others have warned that results on faults in time series are often too good to be true: [flawed test data](https://arxiv.org/abs/2009.13807), [a scoring habit that rewards random guessing](https://arxiv.org/abs/2109.05257) and [simple methods that beat complex ones](https://arxiv.org/abs/2405.02678). So this project locks its rules first, uses no point adjustment and always prints a simple method next to its own.

**Products.** Engine makers and others sell remote monitoring. [A short list](IN_SERVICE.md#why-a-trial-when-products-exist) is in another document. None was tested here.

## Data from others

| Data | Licence |
|---|---|
| [EPA in-use tests of trucks](https://www.epa.gov/compliance-and-fuel-economy-data/manufacturer-run-use-testing-program-data-heavy-duty-diesel), [EPA type tests](https://www.epa.gov/compliance-and-fuel-economy-data/engine-certification-data) | [Free for non-commercial and educational use](https://www.epa.gov/web-policies-and-procedures/epa-disclaimers). Raw files are not republished. Ask EPA before commercial use |
| [Gloria ship records](https://zenodo.org/records/18307281), [ship sensors](https://zenodo.org/records/18330661) | CC BY 4.0 |
| [Marine engine faults](https://zenodo.org/records/19857425), arXiv 2607.19444 | CC BY 4.0 |
| [Scania Component X](https://researchdata.se/en/catalogue/dataset/2024-34) | CC BY 4.0 |
| [Gas turbine CO and NOx](https://doi.org/10.24432/C5WC95), UCI | CC BY 4.0 |
| [EPA power plant files](https://campd.epa.gov/data/bulk-data-files), hourly | Public US government data, not republished |
| Second marine diesel: Xie, Mo and Jia, [Scientific Data 2026](https://www.nature.com/articles/s41597-026-07924-7), [files](https://doi.org/10.6084/m9.figshare.31998342) | None stated, so the files stay local |
| Petrol engine: [LiU diagnostic competition](https://vehsys.gitlab-pages.liu.se/diagnostic_competition/) | Not republished |
| Generator outages: [INL/RPT-23-73954](https://www.osti.gov/biblio/2301185) | Public report |
