# Memo: where is diabetes going undiagnosed?

*Draft for the Friday noon submission. Team names, the repo link and the Loom link still need adding at the bottom.*

## What we made

A hospital types its zip code. A 3D map of the city shows, block by block, how many adults are estimated to have diabetes and how many of them likely don't know it. Clicking any spot shows why its estimate is high or low, and switches let the hospital swap in the latest official local figures.

It answers starter problem 1: find communities whose care needs are overlooked.

## Who it is for

The population health team at a hospital or health system. The decision it supports: **where do we put screening events and outreach this quarter?**

Today that team has the CDC's map, which gives one number per census tract and only counts diabetes that has already been diagnosed. The people a screening is meant to find are the ones that map leaves out.

## How it works

1. **A model learned from blood tests.** The CDC's NHANES survey interviews people and draws their blood. Someone whose blood sugar marker (HbA1c) is 6.5 or higher, and who says no doctor has told them they have diabetes, has it without knowing. We trained two small XGBoost models on 13,843 adults: the chance of having diabetes at all, and the chance of having it undiagnosed. 2,079 of those adults were diagnosed and 436 were undiagnosed.
2. **Applied to who lives where.** The model only uses facts the Census also publishes for neighbourhoods: age, sex, race and ethnicity, income, education, health insurance, employment and food stamps. We apply it to the Census description of each 100-metre spot in the zip.
3. **Shown where a hospital can act on it.** The estimate is draped over the 3D city as a heat map, so the team can see which neighbourhoods hold the most undiagnosed people. Clicking a spot shows what drives its estimate and what gets in the way there, such as limited English or no car.

## Evidence

Every adult in the survey was scored by a model that never saw them (5-fold cross-validation). We compare with a simple baseline that uses age and sex only. The score is AUC, where 0.5 is a coin flip and 1.0 is perfect.

| Target | Our model | Age and sex only |
|---|---|---|
| Any diabetes | 0.753 | 0.720 |
| Undiagnosed diabetes | 0.671 | 0.634 |

The gain over the baseline is modest but real. Age carries most of the prediction (63% of the model's gain for diabetes, 47% for undiagnosed), followed by race and ethnicity, education and employment.

As a sanity check, our estimate of *diagnosed* diabetes in Hayward 94544 is 13.3% of adults and the CDC's own estimate is 11.9%. Across that zip's 19 census tracts the two have a correlation of 0.81. Both draw on Census facts, so this is a cross-check, not proof.

## Data

All of it is public and free.

| Source | Used for | Kind |
|---|---|---|
| CDC NHANES, 2017–Mar 2020 and Aug 2021–Aug 2023 | Training and testing the model | Observed (survey with blood tests) |
| US Census, 2020 block counts and ACS 2020–24 | Who lives in each spot | Observed counts and survey estimates |
| CDC PLACES | Cross-check; sleep, checkups, obesity and other context | Estimated by the CDC's own model |
| HRSA | Health center sites, shortage areas | Observed |
| USDA food-stamp retailer list, OpenStreetMap | Food stores, fast food, gyms | Observed (OpenStreetMap may miss some) |
| CMS NPI Registry | Doctors with a practice address in the zip | Observed |
| CDC tracking network, EPA AirNow | Air pollution | Estimated yearly average; observed hourly readings |
| Bureau of Labor Statistics, California DHCS, CDSS and EDD | Current unemployment, Medi-Cal, food stamps, layoff notices, grocery prices | Observed, monthly |

Coverage: the 3D map covers Alameda County, California. Estimates are pre-computed for six zip codes: Hayward 94541, 94544 and 94545, Oakland 94601, San Leandro 94577 and Fremont 94538. Adding a zip is one line of configuration and four script runs.

## Limits

- **Everything on the map is an estimate, not a count of patients.** The page says so throughout.
- **Undiagnosed diabetes cannot be checked locally.** Nobody measures it by neighbourhood, which is the gap the tool fills. The model is tested on the national survey, not on these streets.
- **The model describes areas, not individuals.** It assumes a person in Hayward resembles a person in the national survey with the same profile.
- **It is not a forecast.** The "what if" switches replace a 2020–24 census figure with the latest official one for the whole zip and re-run the estimate. The changes are small, and they are associations, not causes.
- **Neighbourhood features do not drive the estimate.** Food stores, air quality, sleep and the rest are shown for context. The survey has no locations, so the model could not learn from them.
- **Colours show rank within the view.** Places are coloured from the lowest estimated rate to the highest among the zips on screen, and the legend gives the real range. Rates only differ between census block groups, so the colour patches are neighbourhood-sized, not house-sized.
- **We did not train a model to predict CDC PLACES.** Those values are themselves model output, so matching them would not be accuracy.

## Run it

`python3 zipmap/server.py`, then open http://127.0.0.1:8767. Setup and the full rebuild steps are in `zipmap/README.md`. The two-minute demo script is in `DEMO.md`.

## Links

- Repo: https://github.com/Jude-Zaugg/daentra-hackathon
- Loom: *to add*
- Team: *to add*
