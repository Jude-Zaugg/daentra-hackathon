# Daentra Hackathon: team context

Everything we know so far, in one place: the challenge, what the hosts said they want, the ideas we brainstormed, and what we found when we checked the data behind each one.

Nothing here is a final decision. The combined concept in section 6 is a proposal, not a plan.

Data checks were run on December 1, 2026. "Verified" means we actually hit the source and got data back. "Unverified" means it comes from a description page or from memory.

---

## 1. The challenge

**Core problem (from the hosts):** Hospitals must decide what care their communities need, where to deliver it, and which providers can deliver it. Use public data to build a product, model or research demo that helps a hospital answer a specific part of that problem.

**Host:** Daentra, founded by Justin Fleagle. The company does "visual intelligence for healthcare": sensors in operating and treatment rooms that record what was actually done. The hackathon problem is separate from their product but shares the theme of getting ground-truth data to make healthcare spending smarter.

**Two tracks, four starter problems.** We can pick one, combine them, or bring our own idea.

| Track | Problem | Example from the brief |
|---|---|---|
| Population health | 1. Find communities whose care needs are overlooked | Combine health estimates, population data and service locations to target outreach |
| Population health | 2. Anticipate changes in demand for care | Forecast respiratory admissions a week ahead; test whether wastewater or weather improves the forecast |
| Provider networks | 3. Find gaps in access to providers | Map one specialty against population need |
| Provider networks | 4. Compare changes to a provider network | Simulate a clinic closure and show who is affected |

### Judging criteria

- **Creativity with data.** Unexpected sources, or combinations of datasets that reveal something neither shows alone.
- **Original modeling.** A model we train ourselves on real data that does something useful. A neural network "would be impressive" but is not required.
- **Useful results.** What the work reveals and why it matters to a hospital.

### What a strong submission shows (from the brief)

- **Problem and user:** the question, the hospital team that would use it, and the decision it supports.
- **Evidence:** for predictions, a comparison with a simple baseline on data not used for training. For simulations or research, the methods and assumptions.
- **Data and limits:** source, dates and geographic coverage. Label what is observed, estimated or synthetic, and separate findings from assumptions.

### Deadlines and deliverables

| When | What |
|---|---|
| Friday, December 4, noon | Short memo (what we made, data used, scope), GitHub repo link, Loom video |
| Saturday, December 5, 9am | Finalists present a live demo and take questions |

- The dates assume kickoff was Tuesday, December 1.
- **Loom length is unclear.** The written brief says two minutes; the slides say one. Confirm on Discord.
- If there are more teams than presentation slots, Friday's submissions decide who presents.

### Prelint (co-sponsor)

- A tool that connects to the GitHub repo and checks each pull request to see whether AI-written code drifted from what was intended.
- Each team gets $250 in credits; the winners get $1,000 in credits. Using Prelint is required to be eligible for the credits prize.
- One credit is one pull request. Signup code and instructions are on Discord.
- We agreed to set it up later, once we have a repo and a written spec for it to check against.

---

## 2. What the hosts said at kickoff

Paraphrased from our recordings.

### Justin (Daentra founder)

- **The Pentagon pizza analogy.** Spikes in pizza deliveries near the Pentagon have been used to predict military strikes. His point: the data that predicts something may sit somewhere you would not think to look. Our reading is that he does not require a strange signal, only a real one.
- **The goal.** Work out who is going to get sick, where, and with what, early enough to act, so healthcare money goes to the right people.
- **The user.** A "population manager" inside a health system: the person who decides how much staff and capacity a city or county needs.
- **The action matters as much as the insight.** He described three steps: organize the data, get the insight, then do something with it. That last step could be a dashboard, or an agent that contacts the hospital or the patient directly. He mentioned Twilio.
- **Signals he looks for himself.** Population surges, and counties where a share of claims look fraudulent.
- **On constraints.** He said not to take his framing as gospel and to pursue a better idea if we have one. He also said not to let privacy rules limit our thinking at this stage. We are using public data only, so that question does not come up.

### Organizers

- **Both ends of the range are valid:** heavy modeling with a light app, or a polished app with lighter analysis. Justin's own prototype is a 3D map of US health data you can zoom into by zip code, in the style of a city-builder game.
- **Reproducibility counts.** A very accurate model built on data that is expensive or hard to get is not useful.
- **A product angle helps.** Their example: a hospital enters its zip code and the analysis runs for its area.
- **A saved model and its results are acceptable.** It does not have to run live on new data, though that would go further.

---

## 3. Ideas we set aside

- **Respiratory surge forecaster** (hospital enters a zip, gets a flu/COVID/RSV forecast). Too close to the example shown at kickoff; other teams will likely build it.
- **Smoke and air-quality predictor for asthma.** Many existing tools already do this.

---

## 4. The four ideas we checked

All four use signals nobody collects for health reasons.

| Idea | Signal | What it would predict | Verdict |
|---|---|---|---|
| A. City Pulse | 311 complaints, subway ridership, school attendance | ER visits by zip, days ahead | Feasible; school attendance is history-only |
| B. Money calendar | Benefit and payday dates | Drug emergencies at the start of the month | Half feasible; the start-of-month effect is visible in real data |
| C. Layoff warning | Mass-layoff notices filed 60 days ahead | Insurance loss and hospital unpaid care, by county | Feasible; strongest for finances, weak for deaths |
| D. Crowd radar | Games and large events | Illness bumps one to two weeks later | Weak; expect a small effect or none |

### A. City Pulse

**Idea:** everyday city data moves before ER visits do.

**Outcome data (verified):**
- NYC publishes daily ER visits for 141 zip areas, from January 2016 through late November 2026, split by syndrome and age group.
- **Reliable at zip level:** asthma, flu-like illness, vomiting. Zip totals match citywide totals 94–97%.
- **Not reliable at zip level:** respiratory (about 13% of the citywide total from 2017) and diarrhea (58–80%). Skip these.
- **Access:** an unofficial export from the city's EpiQuery tool. About 20 seconds and 2.5 MB per zip-and-syndrome request, so roughly 420 requests and 2.5 hours for the three good syndromes. Pull it early.
- The last two weeks of data are provisional.

**Signals (verified):**
- **Subway ridership** by station and hour: January 2017 to November 2026.
- **311 complaints** by zip and time: 2010 to today.
- **Daily school attendance** by school: ends June 25, 2021. No newer daily feed exists. Usable for a historical test only.
- **Also available:** traffic collisions (2012 on), Citi Bike trips (2013 on), restaurant inspections (recent inspections only).

**Overlap:**
- All four main sources together: January 2017 to June 2021. Only up to about March 2020 is free of COVID distortion.
- Without school attendance: January 2017 to November 2026, nearly ten years.

**Risks:**
- The ER export is undocumented and could change or break.
- No national equivalent at this level of detail. CDC's county-level ER data starts October 2022, is a percentage of visits (not counts), and has no values for NYC counties.

### B. Money calendar

**Idea:** the financial calendar of low-income households predicts a monthly rhythm in emergencies.

**Published research:**
- **Seligman et al., Health Affairs 2014:** low-blood-sugar hospital admissions were 27% higher in the last week of the month than the first, for low-income patients only (California, 2000–2008).
- **Dobkin & Puller, Journal of Public Economics 2007:** drug-related admissions rise 23% in the first five days of the month, driven by disability-benefit recipients (California).
- **Phillips, Christenfeld & Ryan, NEJM 1999:** about 14% more substance-related deaths in the first week of the month than the last week of the prior month.

**What we saw in real data (verified, raw counts, no statistical testing yet):**

| Place | Data | Start of month vs mid-month |
|---|---|---|
| New York City | Ambulance calls coded as drug emergencies, 2023 | Day 1 about 12% higher |
| Cook County (Chicago) | Medical examiner overdose deaths, 2015–2025 | Days 1–4 about 20% higher |
| Connecticut | Accidental drug deaths, 2012–2024 | Days 1–5 about 15% higher |

**What does not work:**
- **Low blood sugar.** No public source gives daily ER visits by diagnosis. The only stand-in, Cincinnati ambulance calls for "diabetic problems," looks flat.
- **National death data.** CDC public files give month and weekday only, not the exact date.

**Signal data:**
- Food-benefit payment schedules by state are published by the USDA as a PDF only. About an hour to hand-code.
- States differ: some pay everyone on one day (AK, ND, RI, VT on the 1st), others spread payments across 20 or more days (FL, TX, AL, GA, OH). NYC spreads payments across 13 days in the first half of the month.
- Disability payments go out on the 1st (unverified; from memory).

**Risks:**
- We cannot tell which payment drives the spike. Disability checks, food benefits, rent and paychecks all cluster near the 1st.
- Outcome data with exact dates exists for only a few places, and none of it includes income. Zip code is the only stand-in.

### C. Layoff early warning

**Idea:** companies must file a public notice 60 days before a mass layoff. Use those notices to warn hospitals about what follows.

**Signal data (verified):**
- A free combined file from Big Local News: about 90,000 notices, 43 states plus DC, refreshed every few hours. 37 states have notices for every year from 2016 to 2025.
- **Missing states:** AR, MN, NC, NH, NV, WV, WY. Pennsylvania starts in 2023.
- **Fields:** company, number of jobs (96% filled), notice date (90%), effective date (80%), location text (89%), closure flag (only 25%).
- **No county code.** Location is free text. Nine states have a county column in their raw files: CA, TX, NY, IL, GA, TN, MI, PA, OH. Other states need a city-to-county lookup.
- **2020 is an outlier:** about 18,600 notices against roughly 3,000 in a normal year.
- Two fuller datasets exist (layoffdata.com, warntracker.com) but both need a paid subscription.

**Outcome data by county:**

| Outcome | Frequency | Years | Notes |
|---|---|---|---|
| Unemployment rate (BLS) | Monthly | to Sep 2026 | Good sanity check; needs a free key for bulk pulls |
| Uninsured rate (Census SAHIE) | Yearly | 2008–2024 | Modelled estimates with margins of error |
| Hospital unpaid-care cost (CMS cost reports) | Yearly | 2011–2024 | About 6,100 hospitals a year, already cleaned; has county name, not code |
| Overdose deaths (CDC provisional) | Monthly, rolling 12-month | Jan 2020–Mar 2026 | About half of county values hidden for privacy; starts on the COVID spike |
| Deaths by cause (CDC WONDER) | Yearly | 2018–2024 | County level needs manual export from the website |
| Medicaid enrollment | n/a | n/a | No national county-level source found |

**Usable overlap:** 2016–2024 for uninsured rate and unpaid care. That allows training on 2016–2021 and testing on 2022–2024.

**Published research:**
- **Venkataramani et al., JAMA Internal Medicine 2020:** five years after an auto-plant closure, opioid overdose deaths were 85% higher in the affected counties. The effect builds over years two to five.
- **Sullivan & von Wachter, QJE 2009:** death rates for long-tenured men were 50–100% higher in the year after losing their job.
- **Hollingsworth, Ruhm & Simon 2017:** each one-point rise in county unemployment goes with 3.6% more opioid deaths and 7% more overdose ER visits.
- **Krolikowski & Lunsford 2024:** layoff notices lead state unemployment claims.

**How long effects take to show:**

| Effect | Typical delay |
|---|---|
| Unemployment rises | 0–6 months |
| People lose insurance | 1–2 years |
| Deaths rise | 1–5 years |

**Risks:**
- **Signal strength.** The plant-closure study involved thousands of jobs per event. Typical notices cover tens to hundreds of workers.
- **Cause and effect.** Layoffs tend to hit places already in decline. This would be a forecasting demo, not proof that layoffs cause the outcomes.
- **The defensible claim is financial and coverage strain on the hospital.** "How people get sick" would rest on the published research more than on our own model.

### D. Crowd radar

**Idea:** scheduled gatherings predict illness bumps afterward.

**Published research:**
- **Stoecker, Sanders & Barreca 2016:** counties that sent a team to the Super Bowl saw 18% more flu deaths among over-65s. Host cities showed no effect, which cuts against "a big event in your area means more ER load."
- **COVID-era studies are split.** Some found more cases after games with fans; another found nothing for limited-attendance games.

**Data:**
- **Sports schedules with attendance:** an unofficial ESPN feed (no key) covers NFL from 2005, NHL from 2010, college football from 2012, NBA from 2015. Baseball game logs with attendance go back decades via Retrosheet.
- **Concerts, festivals, conventions:** too sparse to use. Ticketing APIs appear to show upcoming events only (unverified).
- **Outcome:** local ER flu data starts October 2022, so only four flu seasons.

**Risks:**
- Regular-season games happen weekly in the same cities all winter, so the signal cannot be separated from flu season itself. Only playoff runs give a clean test, and there are few of them.
- If we keep it, it works best as one extra signal (home team in a playoff run) that the model can rank, not as a product of its own.

---

## 5. Where the data lives

### NYC

| Dataset | Link |
|---|---|
| ER visits by zip and day (EpiQuery) | https://a816-health.nyc.gov/hdi/epiquery |
| Ambulance dispatch calls | https://data.cityofnewyork.us/resource/76xm-jjuj.json |
| 311 requests, 2020 to present | https://data.cityofnewyork.us/resource/erm2-nwe9.json |
| 311 requests, 2010–2019 | https://data.cityofnewyork.us/resource/76ig-c548.json |
| Subway hourly ridership | https://data.ny.gov (dataset IDs `t69i-h2me`, `wujg-7c2s`, `5wq4-mkjj`) |
| Daily school attendance, 2018–2021 | https://data.cityofnewyork.us/resource/xc44-2jrh.json |
| Daily school attendance, 2015–2018 | https://data.cityofnewyork.us/resource/3y5p-x48f.json |
| Traffic collisions | https://data.cityofnewyork.us/resource/h9gi-nx95.json |

EpiQuery export pattern (one zip, one syndrome, daily):
`https://a816-healthtableau.nyc.gov/t/HDI-EPIQUERY/views/HDISurveillanceModules_syndromic/IndicatorbyNeighborhood.csv?Aggregate%20by=Day&Ind1Name=Asthma&Zip=10002&Dim2Value=All%20age%20groups`

### Other cities and states

| Dataset | Link |
|---|---|
| Cook County medical examiner cases | https://datacatalog.cookcountyil.gov/resource/cjeq-bs86.json |
| Connecticut accidental drug deaths | https://data.ct.gov/resource/rybz-nyjw.json |
| Cincinnati fire and ambulance incidents | https://data.cincinnati-oh.gov/resource/vnsz-a3wp.json |
| Seattle fire 911 calls | https://data.seattle.gov/resource/kzjm-xkqj.json |

### National

| Dataset | Link |
|---|---|
| Layoff notices, combined file | https://raw.githubusercontent.com/biglocalnews/warn-github-flow/transformer/data/warn-transformer/processed/integrated.csv |
| County overdose deaths (provisional) | https://data.cdc.gov/resource/gb4e-yj24.json |
| County ER visits for flu, COVID, RSV (weekly) | https://data.cdc.gov/resource/rdmq-nq56.json |
| State hospital respiratory admissions (weekly) | https://data.cdc.gov/resource/ua7e-t2fy.json |
| Food-benefit payment schedules | https://www.fns.usda.gov/snap/monthly-issuance-schedule |
| County uninsured rates | Census SAHIE (bulk files) |
| County unemployment | BLS Local Area Unemployment Statistics |
| Hospital cost reports | CMS "Hospital Provider Cost Report" on data.cms.gov |

The hackathon brief also lists about 50 optional sources (CDC PLACES, wastewater, Google Trends, weather, and others). See the participant brief PDF.

**Practical notes:**
- None of the city and CDC links above needed an account or key when tested.
- Large tables (311, subway, ambulance calls) time out on unfiltered queries. Filter and aggregate in the request.
- The Cook County file has at least one future-dated row. The Connecticut date field is occasionally not the date of death.

---

## 6. A possible way to combine them (not decided)

One early-warning product with three time horizons. NYC would be the demo city, and the layoff model would be trained on counties nationwide.

| Horizon | Signal | What it predicts | Idea |
|---|---|---|---|
| Days ahead | 311 complaints, subway ridership, weather, playoff runs | ER visits for asthma, flu-like illness and vomiting, by zip | A + D |
| Within the month | Benefit and payday calendar | Drug-emergency ambulance calls, by zip | B |
| Months to years ahead | Layoff notices | Uninsured rate and hospital unpaid-care cost, by county | C |

A ranked list of signals would sit on top, showing which ones gave real warning and which gave none.

The reasoning behind this shape:
- It answers the four questions from kickoff: when (three horizons), how (which illness or strain), where (zip or county), and how the hospital finds out (an alert).
- NYC has the most detailed public outcome data, and A, B and D can all run on it.
- Most large cities publish similar 311, transit and ambulance feeds, so the approach could be repeated elsewhere.

---

## 7. Open questions

- Which idea or combination do we commit to?
- Is the Loom one minute or two?
- Do we demo on NYC, or is a Utah angle worth the weaker data?
- How much weight do we put on a trained model versus the product and alert?
- When do we set up the repo, the spec and Prelint?
