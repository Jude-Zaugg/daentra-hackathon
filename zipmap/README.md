# Alameda County zip code 3D map

Type an Alameda County zip code and the camera glides down into Google's photorealistic 3D city, with a glowing border around that zip code.

## Run it

```bash
python3 zipmap/server.py
```

Then open http://127.0.0.1:8767. A link like http://127.0.0.1:8767/#94612 opens straight on that zip.

It needs a free Cesium ion token in `zipmap/.env`:

```
CESIUM_ION_TOKEN=eyJ...
```

`.env` is git-ignored, so each person who runs it adds their own token. Get one at ion.cesium.com under Access Tokens; the free account is enough. Don't commit the token or paste it in chat.

## How it works

- **3D city:** Google Photorealistic 3D Tiles, streamed live through Cesium ion (asset 2275207). The free tier covers about 1,000 page loads a month for non-commercial use. Google's terms don't allow saving the 3D data, so nothing is pre-downloaded.
- **Smooth flights:** before each flight, an invisible second camera loads the destination. The flight only starts once it's ready, which takes 1 to 2 seconds. On Jude's Mac the flight then holds 60 frames per second.
- **Zip shapes:** `web/zips.json` holds 48 Alameda County zip codes from the US Census Bureau's 2020 ZIP Code Tabulation Areas (public domain). A zip is included when at least half its area is inside the county; 94550 and 94551 (Livermore) and 94588 (Pleasanton) extend past the county line. City names come from Census place boundaries. The Oakland and Berkeley neighbourhood labels are our own.
- **Big zips:** Livermore's 94550 covers 704 km². The border wall gets taller and the camera pulls further back for zips that large.
- **Border:** a glowing wall that follows the ground along the zip outline. Ground heights come from the 3D city itself, by looking straight down at points about 25 m apart.
- **Libraries:** three.js r180 and 3d-tiles-renderer 0.5.4 (NASA JPL, Apache-2.0) live in `web/vendor`, so no build step is needed.

## Hooking in the model

From the page or the browser console:

```js
zipmap.show('94612')   // fly to a zip (returns a promise)
zipmap.city()          // fly back out to the whole county
zipmap.zips            // the 48 zips: { zip, name, city, landKm2, inCounty, lat, lng, radius, ring }
```

The card at the bottom-left is where model results (estimated diabetes rate, likely-undiagnosed share) can go. Label them as estimates.

## The diabetes layer (pre-computed for 94541, 94544, 94545, 94601, 94577 and 94538)

Open http://127.0.0.1:8767/#94544. A heat map is draped over the 3D city like a blanket: every roof, wall and street takes the colour of the spot it stands in, from blue (a low estimated share of adults with diabetes) to dark red (a high share). Click anywhere in the zip for that spot's numbers and the main reasons. 

The pane on the right has no dropdowns. It lists the three switches (unemployment, uninsured, food stamps) with the effect of each, the other tracked signals. The screening-site picker (sites that reach the most people, with a printable plan) is still in `layer.js` but switched off in the page; a comment there says how to bring it back.

`scripts/explore_features.py` tests whether other inputs would predict better (it prints a table and changes nothing).

An opening headline counts up the zip's undiagnosed estimate when the map lands (any click skips it). Colour shows the estimated rate (the share of adults nearby with diabetes, or with undiagnosed diabetes). To colour the ground between the model's spots, each point takes a distance-weighted average of its six nearest spots; this is for drawing only and plays no part in the prediction. The whole zip is coloured, sliding to dark blue where nobody lives. Colours follow rank, so the map uses the whole scale from blue to dark red; the legend gives the real range. `http://127.0.0.1:8767/#demo` shows Hayward 94541, 94544 and 94545 together, each with its border, a name tag and one shared colour scale. Clicking a spot and the "what if" switches work there too, across all three zips; a name tag moves the camera to that zip.

To add a zip, add an entry to `scripts/demo_zip.py` and run the last four scripts below with the zip code as an argument. The two-minute demo script is in `DEMO.md` at the top of the project.

How the draping works: `layer.js` draws the heat map on a hidden canvas and adds a few lines to the 3D city's own shader, which look up each point's colour by its position on the ground. This is the same idea as deck.gl's "drape" mode and CesiumJS imagery draping, done directly in three.js.

Everything shown is an estimate, and the page says so. To rebuild it, run these in order from the project folder:

```bash
.venv/bin/python scripts/train_person_model.py   # trains the model on the CDC NHANES survey, writes test results
.venv/bin/python scripts/pull_places.py          # fast food, gyms, supermarkets ... from OpenStreetMap
.venv/bin/python scripts/pull_context.py         # tracked features: CDC, HRSA, USDA, doctor registry
.venv/bin/python scripts/build_zip_layer.py      # census data per cell -> web/data/94544.json
.venv/bin/python scripts/fetch_dynamic.py        # live signals from official sources -> web/data/dynamic-94544.json
```

- **Model:** two small XGBoost models trained on 13,843 adults with a blood test. Tested on people the model never saw: 0.753 for diabetes (age and sex alone score 0.720) and 0.671 for undiagnosed diabetes (age and sex alone: 0.634), where 0.5 is a coin flip and 1.0 is perfect.
- **People per cell:** 2020 Census block counts, described with the Census ACS 2020-2024 survey for their block group.
- **Nearby places are context, not model inputs.** The survey has no location, so the model cannot learn what a fast-food outlet nearby does.
- **Live signals:** `fetch_dynamic.py` is the piece the full tool would run at every start-up. The demo loads its saved snapshot so nothing waits on the internet.
- **Another zip:** add it to `scripts/demo_zip.py` and re-run the last three scripts with the zip as an argument.
