# San Francisco zip code 3D map

Type a San Francisco zip code and the camera glides down into Google's photorealistic 3D city, with a glowing border around that zip code.

## Run it

```bash
python3 zipmap/server.py
```

Then open http://127.0.0.1:8767. A link like http://127.0.0.1:8767/#94110 opens straight on that zip.

It needs a free Cesium ion token in `zipmap/.env`:

```
CESIUM_ION_TOKEN=eyJ...
```

`.env` is git-ignored, so each person who runs it adds their own token. Get one at ion.cesium.com under Access Tokens; the free account is enough. Don't commit the token or paste it in chat.

## How it works

- **3D city:** Google Photorealistic 3D Tiles, streamed live through Cesium ion (asset 2275207). The free tier covers about 1,000 page loads a month for non-commercial use. Google's terms don't allow saving the 3D data, so nothing is pre-downloaded.
- **Smooth flights:** before each flight, an invisible second camera loads the destination. The flight only starts once it's ready, which takes 1 to 2 seconds. On Jude's Mac the flight then holds 60 frames per second.
- **Zip shapes:** `web/zips.json` holds the 27 residential San Francisco zip codes from the US Census Bureau's 2020 ZIP Code Tabulation Areas (public domain). It leaves out 94128 (SFO airport, in San Mateo County) and 94188 (PO boxes only). The neighbourhood names are our own labels.
- **Border:** a glowing wall that follows the ground along the zip outline. Ground heights come from the 3D city itself, by looking straight down at points about 25 m apart.
- **Libraries:** three.js r180 and 3d-tiles-renderer 0.5.4 (NASA JPL, Apache-2.0) live in `web/vendor`, so no build step is needed.

## Hooking in the model

From the page or the browser console:

```js
zipmap.show('94110')   // fly to a zip (returns a promise)
zipmap.city()          // fly back out to the whole city
zipmap.zips            // the 27 zips: { zip, name, landKm2, lat, lng, radius, ring }
```

The card at the bottom-left is where model results (estimated diabetes rate, likely-undiagnosed share) can go. Label them as estimates.
