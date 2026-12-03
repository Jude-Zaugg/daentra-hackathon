# Diabetes direction: decisions, cautions and data research

Written December 2, 2026. This picks up where `CONTEXT.md` ends. "Verified" means the source was actually visited and returned data that day.

---

## 1. What the team decided

- **Focus:** diabetes, especially undiagnosed diabetes.
- **Product:** a hospital enters its zip code and a few adjustable inputs. A model runs live on a back end. A 3D map shows where diabetes is concentrated and what share is probably undiagnosed.
- **Use:** the hospital decides where to set up screening clinics and outreach.
- **Which challenge problem:** problem 1 (communities whose care needs are overlooked), with a "what changes if" element from problem 2.
- **Presentation:** about one to two minutes, so one clear idea and a strong visual matter more than breadth.
- **Map idea:** type a zip code, the map zooms in at an angle, the zip is outlined, and stats appear beside it. General facts about the zip (population, income) can sit alongside the predictions.
- **Roles:** Jude builds the 3D map and design. The two teammates build the model.

## 2. Three cautions to settle before building

### Public data describes areas, not people

The features discussed by the team (a person's age, income, BMI, insurance, job) are individual-level. Zip-level public data only gives averages for the whole zip.

Two national health surveys publish individual records:

- **NHANES (CDC):** believed to include a blood test alongside the question "has a doctor told you that you have diabetes?" A person whose blood test indicates diabetes but who answers "no" is undiagnosed. This would make "undiagnosed" something we can observe and train on.
- **BRFSS (CDC):** a much larger phone survey with self-reported diabetes and risk factors, but no blood test.

Proposed approach: train on individual survey records, then apply the model to each zip code's population mix.

**Status: verified.** The survey approach is feasible. Details are in section 5.

### The accuracy trap

The best-known local diabetes figures, CDC PLACES, are produced by a model built from demographics. They are estimates, not counts.

- Training a model on demographics to predict PLACES diabetes would mostly re-learn the CDC's formula.
- The resulting accuracy figure would look impressive and mean little. A judge who knows the data would notice.
- PLACES diabetes is diagnosed diabetes only, so it says nothing directly about undiagnosed cases.
- Several other PLACES measures (obesity, sleep, checkups) come from the same modelling process, so using them as inputs carries the same risk.

### "Spike" is the wrong frame

Diabetes develops over years. There are no sudden surges to forecast. The stronger claim is a map of hidden diabetes: people who have it and do not know.

## 3. How the live inputs could work

Use the adjustable inputs as "what if" sliders. Example: the hospital raises the uninsured rate to simulate a local layoff, the model re-runs, and the map updates. This gives the live back end the team wants and reuses the layoff idea from `CONTEXT.md`.

## 4. Creative features: what is available (verified unless marked)

### Ranked shortlist

| Rank | Feature | What it captures | Source |
|---|---|---|---|
| 1 | Food store mix per zip | Share of dollar and convenience stores versus supermarkets | USDA SNAP Retailer Locator |
| 2 | Short sleep, loneliness, transport barriers | Daily-life strain | CDC PLACES (model-based) |
| 3 | Checkup rate and uninsured rate set against obesity | High risk with few doctor visits: a clue to undiagnosed cases | CDC PLACES (model-based) |
| 4 | Diabetes specialists and primary-care doctors per zip | Access to someone who would diagnose it | CMS Doctors and Clinicians file |
| 5 | Health center sites and shortage areas | Where low-cost care exists | HRSA downloads |
| 6 | No car, limited English, no internet at home | Barriers to getting tested | Census ACS |
| 7 | Air pollution (PM2.5) | Linked to diabetes risk in research (link not checked) | CDC tract and county files |
| 8 | Fast-food outlets and gyms per zip | Food and exercise environment | Census ZIP Business Patterns |
| 9 | Distance to SNAP-authorised stores | Food access | USDA SNAP-authorized Retailer Access Map |
| 10 | Walkability | Built environment | EPA Smart Location Database |

### Source details

| Source | Detail |
|---|---|
| USDA SNAP Retailer Locator | 247,274 stores with type, zip and coordinates, served 1,000 per page. No small-count suppression. Dollar General appears by name under type "Other". |
| CDC PLACES, zip level | 2025 release, dataset `kee5-23sr` on data.cdc.gov, 32,520 zip areas. Includes DIABETES, OBESITY, LPA (inactivity), SLEEP, CHECKUP, ACCESS2 (uninsured), FOODINSECU, LACKTRPT, FOODSTAMP, LONELINESS. Social-need measures cover only 24,234 zip areas. |
| Census ACS 5-year | Latest is 2020–2024. Covers 33,772 zip areas and 85,382 tracts. Useful tables: B01001 (age and sex), B03002 (race and ethnicity), B19013 (income), C17002 (poverty), B15003 (education), B27010 (insurance), B23025 (employment), B08201 (vehicles), B22010 (SNAP), B28002 (internet), B16002 (language). |
| CMS Doctors and Clinicians | 902 MB file with specialty and zip columns. Medicare-enrolled clinicians only; no pharmacies. |
| HRSA | Primary-care shortage areas (49 MB), health center sites (13 MB), medically underserved areas (9 MB). |
| Census ZIP Business Patterns 2023 | 15 MB download. Uses 2017 industry codes: 446110 pharmacies, 445120 convenience stores, 452319 dollar and general stores. |
| CDC PM2.5 | Tract file `vpk8-vfhm` (2021–22) and county file `53mz-4zqd` on data.cdc.gov. |
| CDC Social Vulnerability Index | 2022, by census tract. |

### Practical notes

- **The Census API now requires a free key.** Sign up at api.census.gov/data/key_signup.html. A bulk download that needs no key also exists, with one file per table (17–216 MB each).
- **ZIP Business Patterns hides small numbers.** A zip with fewer than three of a business type is left out, so a missing row means zero to two, not zero. Use the SNAP store list for dollar and convenience stores.
- **The USDA food-desert atlas was renamed.** It is now the "Large Retailer Access Map" (2019 data) plus the newer SNAP-authorised version (2025).
- **Tract and zip boundaries differ by year.** Some sources use 2010 tracts and others 2020. A Census crosswalk file between tracts and zip areas exists (24 MB, area-based).

### Mapping files

- **Zip boundaries:** Census file `cb_2020_us_zcta520_500k.zip`, 67 MB. This is the latest zip boundary file.

### Avoid

| Source | Why |
|---|---|
| Google Trends | Blocked for automated use; state or metro level only |
| Layoff notices at zip level | Locations are free text and often blank; state or county at best |
| OpenStreetMap public query server | Overloaded and timing out |
| FCC broadband API | Needs a login; use the Census internet table |
| Park access (ParkServe) | Blocks automated downloads |
| Full national provider registry | 1.1 GB; the CMS clinician file is easier |

## 5. Training data and proof (verified unless marked)

### Verdict

Feasible in two days. Train on the NHANES blood-test survey, then apply the model to each area's population mix. The biggest limit: nobody publishes undiagnosed diabetes locally, so the undiagnosed share cannot be checked against local facts anywhere. Only total or diagnosed burden can be validated.

### The headline number

From the CDC (page reviewed September 2026, figures for 2023):

| Measure | Figure |
|---|---|
| People with diabetes | 40.1 million (12.0%) |
| Diagnosed | 29.1 million |
| Undiagnosed | 11.0 million, 27.6% of adults with diabetes |
| Adults with prediabetes | 115.2 million |

So more than one in four adults with diabetes does not know they have it.

### Training data: NHANES (CDC)

- **What it is:** a national survey where each person answers questions and has blood drawn. Individual records, no account needed.
- **Why it matters:** it has both a blood sugar measure and the question "has a doctor told you that you have diabetes?", so undiagnosed cases can be observed directly.
- **Where:** `wwwn.cdc.gov/Nchs/Data/Nhanes/Public/{2017|2021}/DataFiles/<FILE>.xpt`
- **Two usable rounds:** 2017 to March 2020, and August 2021 to August 2023.

| Round | Adults with blood test and diagnosis answer | Diagnosed | Undiagnosed (blood sugar marker 6.5 or higher, no diagnosis) |
|---|---|---|---|
| 2017–Mar 2020 | 8,459 | 1,263 | 285 |
| 2021–2023 | 6,001 | 820 | 152 |

Variables confirmed:

| Variable | Meaning |
|---|---|
| `LBXGH` | Blood sugar marker (HbA1c) |
| `LBXGLU` | Fasting glucose (a subsample only) |
| `DIQ010` | Doctor told you that you have diabetes |
| `RIDAGEYR`, `RIAGENDR`, `RIDRETH3` | Age, sex, race and ethnicity |
| `INDFMPIR`, `DMDEDUC2` | Income relative to poverty line, education |
| `HIQ011` | Has health insurance |
| `BMXBMI`, `BMXWAIST` | BMI, waist size |
| `OCD150` | Employment |
| `FSDAD` | Food security (not confirmed in the 2021–23 round) |

Limits:

- **Few undiagnosed cases.** Only 437 across both rounds. Pool the rounds and keep the model simple; a large neural network would overfit.
- **No geography.** The public files do not say where a person lives.
- **Survey weights are needed** for national figures (`WTMECPRP` or `WTMEC2YR`; the 2021–23 blood test has its own weight, `WTPH2YR`).
- **Local variation will come mostly from demographics.** BMI is not published for small areas except through PLACES, which is model-based.

### Second survey: BRFSS 2025 (CDC)

- 356,158 records, 64 MB. Self-reported diabetes, prediabetes, a "blood sugar test in the past three years" question, age, income, BMI, insurance, employment.
- No blood test, so it cannot show undiagnosed cases directly.
- Geography is state only. California, Mississippi and Nevada are missing from 2025.

### CDC PLACES: use as a comparison, not as truth

- Latest release is 2025 (data year 2023). Dataset IDs on data.cdc.gov: zip level `qnzd-25i4` (and `kee5-23sr`, a wide-format version), tract `cwsq-ngmh`, county `swc5-untb`.
- Confirmed model-based: built from the BRFSS survey using age, sex, race, education and county poverty.
- Its diabetes measure is diagnosed only.

### Independent data to check our estimates against

| Source | What it offers | Limits |
|---|---|---|
| New York hospital data, dataset `5q8c-d6xq` on health.data.ny.gov | Observed rates of diabetes complications, uncontrolled diabetes and amputations by patient zip, 2009–2023 | New York State only |
| Medicare Geographic Variation file | Diabetes complication and amputation columns (`PQI03`, `PQI16`) by county, 2014–2024 | Medicare patients only; small counties blank |
| Medicare disparities tool | County rows for 2023 through an undocumented address | Diabetes code not confirmed |
| Medicare Part D prescriptions | Metformin and insulin prescriptions, 2013–2024 | 4 GB; records the prescriber's location, not the patient's; server unreliable |

Not independent, so avoid as proof: the CDC Diabetes Atlas county figures, which are modelled from the same survey as PLACES.

### What has already been done

- **Yang et al., Preventive Medicine Reports 2018:** trained on NHANES 2005–2012 and applied the model to simulated populations for 50 metro areas. Found 24–37% undiagnosed.
- **Dwyer-Lindgren et al., Diabetes Care 2016:** county-level estimates, 1999–2012 (seen in a search summary only).
- **No zip-level or neighborhood-level version was found.** That is the gap this project could fill.

## 6. Still open

- **Model design:** not yet agreed by the team. The data points toward a simple model trained on pooled NHANES rounds.
- **How to present accuracy honestly:** test on held-out survey respondents, then compare area estimates with the New York complication rates. State plainly that the undiagnosed share cannot be checked locally.
- **Which creative features can enter the model.** NHANES has no geography, so neighborhood features (food stores, doctors nearby, walkability) cannot be learned from it directly. They would have to act as a second layer or as map context.
- **Which area to demo.** New York has the best validation data; Utah is possible but has no local check.

## 7. State of the project folder

- **NYC downloads from the earlier ideas are shelved.** `data/raw` holds 112 of 417 ER-visit files, 72 months of ambulance calls and the weather file. The download scripts in `scripts/` are safe to re-run but are not part of the diabetes plan.
- **Nothing beyond `CONTEXT.md` and the README has been pushed to GitHub.**
- **Prelint is not set up yet.** The team planned to connect it once there is a spec.
