# Two-minute demo

**One sentence:** type a zip code and see where diabetes is going undiagnosed, block by block, and the three places a screening clinic would reach the most people.

## Before you start

1. Run `python3 zipmap/server.py` and open http://127.0.0.1:8767 (needs internet for the 3D city).
2. Load http://127.0.0.1:8767/#94544 once beforehand so the 3D tiles are warm, then go back to the plain address.
3. Full-screen the browser.

## The script

| Time | Do | Say |
|---|---|---|
| 0:00 | Start on the county view. | "More than one in four Americans with diabetes don't know they have it. No one publishes where those people are. A hospital deciding where to run screenings is guessing." |
| 0:15 | Type `94544`, press Go. The camera flies into Hayward and the heat map drapes over the city. | "A hospital types its zip code. We estimate, spot by spot, how many adults have diabetes. Red is where the most people are affected." |
| 0:35 | Point at the two numbers on the left. Click **Undiagnosed**. | "In this one zip code, about 10,000 adults have diabetes and about 1,800 of them don't know it yet." |
| 0:50 | Click **Where should we screen?** Three circles and numbered pins appear. | "This is the answer the hospital came for. Three sites that put half of those undiagnosed people within a 10-minute walk." |
| 1:10 | Click site 1 in the list. The camera moves there and the panel opens. | "For any spot we show why the estimate is what it is, and what we track there: sleep, checkups, cars, internet, doctors, food stores, air." |
| 1:30 | Open **What if things change?**, tick Unemployment, drag the slider. | "The tool pulls current local figures from official sources every time it starts. Move one and the whole map updates live." |
| 1:45 | Open **About these estimates**. | "It is trained on the CDC's blood-test survey, tested on people it never saw, and it beats the age-and-sex baseline. Everything is public, free data, and everything on screen is labelled as an estimate." |

## If a judge asks

- **How accurate is it?** On people the model never saw: 0.753 for diabetes against 0.720 for age and sex alone, and 0.671 against 0.634 for undiagnosed (0.5 is a coin flip, 1.0 is perfect). Modest but real.
- **Can you check the map against reality?** Not for undiagnosed diabetes; nobody measures it locally, which is the gap. For diagnosed diabetes our zip figure is 13.3% and the CDC's own estimate is 11.9%.
- **Do fast food and gyms drive the prediction?** No. The survey has no locations, so the model cannot learn from them. We track them and show them as context.
- **Where does the data come from?** CDC (NHANES survey, PLACES, air pollution), Census, Bureau of Labor Statistics, USDA, HRSA, California state agencies, the federal doctor registry, and OpenStreetMap. All free and public.
- **Is this live?** The demo loads a saved snapshot so it is fast. `scripts/fetch_dynamic.py` is the real fetch and runs in under a minute.
- **Does it work for other zips?** The 3D map covers Alameda County. The diabetes layer is pre-computed for Hayward 94544; another zip is three script runs.

## What can go wrong

- **No internet:** the 3D city will not load. There is no offline fallback.
- **First load is slow:** warm it up before presenting (step 2 above).
