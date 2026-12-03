# Finding undiagnosed diabetes, block by block

## The problem and the user

**Problem (Track 1, problem 1: overlooked care needs).** Hospitals can't see where adults have diabetes and don't know it. The public map, CDC PLACES, counts only diagnosed cases, one number per census tract.

**User.** A hospital's population health or community health team.

**Decision.** Where to send mobile screening and outreach.

## What we built and the evidence

**The tool.** A 3D city map with a heat map of the estimated share of adults with diabetes, or with undiagnosed diabetes. Click a spot to see what drives its estimate and the local barriers (limited English, no car, distance to a health center). Switch in current unemployment or food-stamp figures to see the estimate change. In three Hayward zip codes (94541, 94544, 94545) it estimates about 4,220 adults have diabetes and don't know it.

**The model.** Two small XGBoost models trained on the CDC's NHANES survey, which draws blood and so records real undiagnosed diabetes (436 of 13,843 adults). They use eight facts the Census publishes for every neighbourhood: age, sex, race and ethnicity, income, education, insurance, employment and food stamps.

**Does it work?** Given one adult who has the condition and one who doesn't, how often does it pick the right one? Tested on people the model never saw; a coin flip scores 50%. We compare with age and sex only because age is the strongest predictor of diabetes: a hospital could already guess from that alone, so the model has to beat it to be worth using.

| Condition | Our model | Age and sex only |
|---|---|---|
| Any diabetes | 75% | 72% |
| Undiagnosed diabetes | 67% | 63% |

## Data, limits and assumptions

All public and free. No synthetic data.

| Source | Dates | Coverage | Kind |
|---|---|---|---|
| CDC NHANES (survey with blood tests) | 2017–Mar 2020, Aug 2021–Aug 2023 | National | Observed |
| US Census (block counts, ACS) | 2020; 2020–24 | Block, block group | Observed; survey estimate |
| CDC PLACES (context only) | 2025 release | Census tract | Estimated |
| HRSA health center sites | Current list, Dec 2026 | Site address | Observed |
| BLS, California DHCS and CDSS | Monthly, to Oct 2026 | City, zip, county | Observed |

**Coverage.** Six Alameda County zip codes, built for the demo. The estimate can be built for any US zip code, because its inputs come from the national Census.

**Finding.** On the national survey, the model beats the age-and-sex comparison on people it never saw.

**Assumptions.** Local residents resemble survey respondents with the same profile. Undiagnosed diabetes is not measured locally, so the map cannot be checked street by street.

**Limits.** The map shows estimates for areas, not counts of patients. The switches show associations, not forecasts.

**Repo:** https://github.com/Jude-Zaugg/daentra-hackathon · **Loom:** [add link] · **Team:** [add names]
