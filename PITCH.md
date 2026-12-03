# The pitch, and the model behind it

*A one-page framing for the live demo. The step-by-step script is in `DEMO.md`; the full write-up is in `MEMO.md`.*

## One sentence

We show a hospital where in its neighbourhoods adults are likely to have diabetes without knowing it, so it knows where to send screening.

## The problem

A hospital's outreach team has to decide where to hold screening events. The public map they have today, CDC PLACES, gives one number per census tract and counts only diabetes that a doctor has already diagnosed. The people a screening is meant to find are exactly the ones that map leaves out. Nobody publishes undiagnosed diabetes by neighbourhood.

## What the judges will see

Three neighbouring Hayward zip codes (94541, 94544, 94545) on a 3D map, with a heat map draped over the city.

1. **The headline.** About 4,220 adults in these three zip codes likely have diabetes and don't know it.
2. **The map.** Colour is the estimated share of adults with diabetes, from about 12% (blue) to 22% (dark red). Solid dark blue is where nobody lives.
3. **A click.** Any spot shows its estimate and how much each factor (age, race and ethnicity, income, education, insurance, work, food stamps) pushes it up or down, next to what we track nearby.
4. **The switches.** Swap the census figure for the latest official one (unemployment, food stamps), or drag to test your own, and all three zips update.

## The model, in plain language

**What it learned from.** The CDC's NHANES survey interviews people and also draws their blood. If someone's blood sugar marker (HbA1c) is 6.5 or higher and they say no doctor has told them they have diabetes, they have it without knowing. That gives us real, measured cases of undiagnosed diabetes: 436 of them among 13,843 adults, alongside 2,079 diagnosed.

**What it is.** Two small XGBoost models (a standard method that combines many simple decision trees). One estimates the chance an adult has diabetes at all; the other, the chance they have it undiagnosed.

**What it uses.** Eight facts about a person: age, sex, race and ethnicity, income relative to the poverty line, education, health insurance, employment and food stamps. We chose these because the Census publishes the same facts for every neighbourhood, so the model can be applied anywhere.

**How it reaches the map.** For each spot about 200 metres across, the Census tells us the mix of adults living there. We apply the model to that mix to get the spot's estimated rate.

**How we tested it.** Every adult in the survey was scored by a version of the model that never saw them (5-fold cross-validation). We compare with a simple baseline that uses age and sex only. The score is AUC: 0.5 is a coin flip, 1.0 is perfect.

| Target | Our model | Age and sex only |
|---|---|---|
| Any diabetes | 0.753 | 0.720 |
| Undiagnosed diabetes | 0.671 | 0.634 |

The gain over the baseline is modest but real. Age carries most of it (63% of the model's gain for diabetes, 47% for undiagnosed).

**How the colours are drawn.** Between the model's spots, each point on the map takes a distance-weighted average of its six nearest spots. This is for drawing only. It plays no part in the prediction.

## What it is not

- **Not a count of patients.** Everything on the map is an estimate.
- **Not checked street by street.** Nobody measures undiagnosed diabetes locally, which is the gap we fill. The model is tested on the national survey.
- **Not a forecast.** The switches replace a 2020–24 census figure with a current one and re-run the estimate. They show associations, not causes.
- **Not about individuals.** It describes areas, never a person or a household.

## If a judge asks

- **"Is the data free?"** Yes, all of it: CDC NHANES, US Census, and state and federal agency figures. The table is in `MEMO.md`.
- **"Did you train on CDC PLACES?"** No. PLACES is itself a model's output, so matching it would not be accuracy. We use it only as a cross-check and for context.
- **"Why these three zips?"** They touch each other, so a hospital sees one continuous service area. Six zips are built; adding one is a line of configuration and four script runs.
- **"What would make it better?"** Adding obesity. In our tests it was the only extra input that helped (undiagnosed AUC 0.671 to 0.739). We left it out because the only local obesity figure is a CDC estimate, not a measurement.
