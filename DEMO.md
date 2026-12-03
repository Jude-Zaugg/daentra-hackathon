# Two-minute demo

**One sentence:** type a zip code and see where diabetes is going undiagnosed, block by block, so a hospital knows where to send screening and outreach.

## Before you start

1. Open https://judezaugg.github.io/zipmap/ (the hosted copy; works on any computer with internet). To run it from the code instead, run `python3 zipmap/server.py` and open http://127.0.0.1:8767.
2. Load the page once beforehand so the 3D tiles are warm. The plain address opens on the three-zip view by itself; adding `#94544` opens one zip.
3. Full-screen the browser.

## The script

| Time | Do | Say |
|---|---|---|
| 0:00 | Reload the page. It opens on the whole county for a few seconds. | "More than one in four Americans with diabetes don't know they have it. No one publishes where those people are. A hospital deciding where to run screenings is guessing." |
| 0:12 | Nothing to click: the camera flies to Hayward by itself and the headline counts up to 4,220. Let it finish. | "Three neighbouring zip codes in Hayward. About 4,200 adults here likely have diabetes and don't know it." |
| 0:30 | Point at the colours and the borders. | "Colour is the estimated share of adults with diabetes, from about 12% in blue to 22% in dark red. Solid dark blue is where nobody lives. The CDC's public map gives one number per census tract and only counts diagnosed cases. Ours shows the undiagnosed, block by block." |
| 0:50 | Scroll to zoom in on a dark red area (or click a zip's name tag to move the camera there). All three zips stay on screen. | "Zoom in anywhere." |
| 1:05 | Click a dark red spot. The panel on the right shows its numbers. | "Click a spot and see why: how much age, race, income and the rest each add or remove here, plus what we track nearby." |
| 1:25 | Close the panel (×). Switch on **On food stamps** and drag. Read the Effect line. | "The estimate starts from census figures. Switch on the latest official figure, or test your own, and all three zips update." |
| 1:50 | Open **How we know**. | "It is trained on the CDC's blood-test survey, tested on people it never saw, and it beats the age-and-sex baseline. Everything is free public data, and everything on screen is labelled as an estimate." |

## If a judge asks

- **How accurate is it?** On people the model never saw: 0.753 for diabetes against 0.720 for age and sex alone, and 0.671 against 0.634 for undiagnosed (0.5 is a coin flip, 1.0 is perfect). Modest but real.
- **Can you check the map against reality?** Not for undiagnosed diabetes; nobody measures it locally, which is the gap. For diagnosed diabetes our zip figure is 13.3% and the CDC's own estimate is 11.9%.
- **Do fast food and gyms drive the prediction?** No. The survey has no locations, so the model cannot learn from them. We track them and show them as context.
- **Where does the data come from?** CDC (NHANES survey, PLACES, air pollution), Census, Bureau of Labor Statistics, USDA, HRSA, California state agencies, the federal doctor registry, and OpenStreetMap. All free and public.
- **Is this live?** The demo loads a saved snapshot so it is fast. `scripts/fetch_dynamic.py` is the real fetch and runs in under a minute.
- **Does it work for other zips?** The 3D map covers Alameda County. The diabetes layer is pre-computed for six zips: Hayward 94541, 94544 and 94545 (the three in the overview), Oakland 94601, San Leandro 94577 and Fremont 94538. Another zip is one line in `scripts/demo_zip.py` and four script runs.
- **Do the switches forecast anything?** No. They swap a census figure for the latest official one, for the whole zip, and re-run the estimate. The changes are small.

## What can go wrong

- **No internet:** the 3D city will not load. There is no offline fallback.
- **First load is slow:** warm it up before presenting (step 2 above).
