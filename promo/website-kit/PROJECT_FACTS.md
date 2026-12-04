# Orbital Tracker: verified project facts

Everything here was checked against the code in this repository (commit history up to the promo kit) or
observed in the running production build on **4 December 2026 (UTC)**. If a claim is not on this page,
don't make it.

## One-line summary

A Flask web app that tracks satellites from CelesTrak TLEs with SGP4 (via Skyfield), predicts passes over any
location, draws the orbit in 3D, and charts recent launch outcomes from Launch Library 2.

## What it is

| | |
|---|---|
| Type | Personal / portfolio web app, single Flask service |
| Repository | https://github.com/hummus03/Orbital-Tracker (**currently private**) |
| Deployment | **Not deployed anywhere.** No hosting config in the repo. Do not say "live at…" |
| Users / traffic | None measured. **Do not state user numbers, uptime or performance metrics.** |
| Size | `app.py` 741 lines; 3 Jinja templates (index 658, missions 345, orbit3d 331 lines) |
| Tests | None in the repo |
| Licence | **No LICENSE file** in the repo |
| Accounts, database, API keys | None. All data sources are public and keyless |

## Stack (from `requirements.txt` and templates)

- **Backend:** Python 3, Flask 3 (3.1.3 installed when captured), requests, Skyfield 1.55 (uses the `sgp4` package), gunicorn for production.
- **Frontend:** server-rendered HTML + vanilla JavaScript and CSS, no build step.
  - Leaflet 1.9.4 (unpkg CDN) with OpenStreetMap tiles
  - Three.js 0.160.0 with OrbitControls (unpkg CDN, ES module import map)
  - Chart.js 4.4.1 (jsDelivr CDN)
- **External data:** CelesTrak GP data (TLE format), Launch Library 2 v2.2.0 (The Space Devs), JPL DE421 ephemeris (downloaded once by Skyfield, ~17 MB, gitignored), OpenStreetMap tiles.

## Pages and API (from `app.py`)

| Route | What it does |
|---|---|
| `/` | Tracker: search, live position, ground track, pass predictor, subsolar marker |
| `/orbit3d` | 3D orbit viewer |
| `/missions` | Launch outcome charts and tables |
| `GET /api/search?q=` | CelesTrak name search; up to 100 results with NORAD id; cached 30 min; retries dropped connections 3× |
| `POST /api/position` | Sub-satellite lat/lon, altitude, UTC time, TLE epoch and age; `tle_stale` when older than 14 days |
| `POST /api/orbit` | Ground track for one orbital period (period from the TLE mean motion, clamped to 85–700 min); UI asks for 200 samples |
| `POST /api/orbit3d` | One revolution of geocentric positions in km plus current position, altitude and TLE age |
| `POST /api/passes` | Rise / culmination / set via Skyfield `find_events`; min elevation 0–90°, 1–14 days, up to 50 passes (UI asks 25); azimuth at each event |
| `POST /api/pass-ground-track` | Sub-satellite path between rise and set (max 3 h) for the map |
| `GET /api/subsolar` | Point where the Sun is at the zenith, from JPL DE421 |
| `GET /api/launch-outcomes` | Aggregates Launch Library `launch/previous`: monthly success / failure / partial / other, success rate, top 12 providers, up to 40 recent holds/failures; 6–60 month window, 100–2000 launch cap (UI: 12/24/36/48 months, 400 launches); cached 15 min |

## Behaviour worth knowing

- The tracker re-fetches position and orbit every 60 s and the subsolar point every 60 s.
- The best pass is the one with the highest maximum elevation; it is drawn in orange.
- Passes are geometric (above a minimum elevation). The app does **not** check whether the satellite is sunlit or the sky is dark, so do not say "visible passes" or "when you can see it".
- The 3D Earth is a plain shaded sphere with a wireframe (no texture), drawn in an inertial (non-rotating) frame. The page itself calls it an "approximate visualization".
- If the launch cap runs out before the window start, the missions page says how many months are covered instead of showing empty months.

## Fixes made while preparing this kit (commits on this branch)

1. Production run: gunicorn added; Flask debug mode (which exposed the Werkzeug debugger on 0.0.0.0) is now opt-in via `FLASK_DEBUG=1`. `.env` files are gitignored.
2. Subsolar longitude had the wrong sign (sun marker mirrored east/west); now matches Skyfield's own geodesy within ~0.4°.
3. 3D viewer auto-loaded a hard-coded March 2026 ISS TLE (~8 months stale); it now fetches the latest ISS TLE and shows TLE age.
4. Missions page defaulted to a 36-month window but the 400-launch cap only reached back ~15 months, so most of the chart showed zero launches; the fetch now stops at the window start and flags partial coverage. Default window is 12 months.
5. CelesTrak search is cached for 30 min (CelesTrak asks clients not to repeat identical downloads) and retries dropped connections.
6. Ground tracks crossing ±180° longitude drew a line across the whole map; longitudes are now unwrapped.
7. Mission tables were clipped (not scrollable) on phones; they now scroll sideways.
8. On phones the map could zoom out to level 0, leaving an empty band under the world; minimum zoom is now 1.

## What the demo shows (inputs and captured values)

- Satellite: **ISS (ZARYA)**, NORAD 25544. TLE epoch 2026-12-04 13:17:03 UTC (≈0.4 days old when captured).
- Observer: **Royal Observatory Greenwich**, 51.4769° N, 0.0005° W (public landmark; nobody's home).
- Missions: default 12-month window, all providers. On capture day Launch Library 2 returned 291 launches for Jan–4 Dec 2026, 97.3 % success, 8 failures. **These are Launch Library's figures for that day, not metrics about this app**, and they change over time.

## Not shown in the media (call these optional)

- Provider filter and 24/36/48-month windows on the missions page.
- "My location" (browser geolocation) and "Map center" buttons.
- Picking another search result (e.g. a Starlink satellite) from the dropdown.
- Pasting a custom TLE or changing the sample count in the 3D viewer.
- The subsolar-marker toggle in the map key (the marker itself is shown).

## How the media were made

- App run with `gunicorn -w 1 --threads 8 app:app` (production mode, no debug), live network data.
- Screenshots: Playwright + Chromium; desktop 1920×1080 viewport at 2× (3840×2160 PNG), phone 390×844 at 2× (780×1688 PNG). `media/web/` holds JPEG copies for the web.
- Videos: Chrome DevTools screencast frames with real timestamps (`promo/tools/capture.js`). Time spent waiting on the network was cut (`promo/tools/build-videos.py`); no frames were added or reordered. Before recording, the same flow ran once unrecorded so map tiles were in the browser cache, as for a returning visitor.
- The white dot in the desktop videos is a pointer overlay added during capture (headless Chrome draws no cursor). The phone video has no pointer.
- 3D scenes were rendered with software WebGL (SwiftShader), so the 3D view looks the same as on a real GPU but may be smoother in a real browser.

## Media files and suggested alt text

All paths are relative to the kit root (`promo/`).

| File | Size | Suggested alt text |
|---|---|---|
| `media/video/desktop-walkthrough.mp4` / `.webm` | 1920×1080, 31.9 s, H.264 / VP9, no audio | Walkthrough: searching for the ISS, predicting passes over Greenwich, rotating the 3D orbit and scrolling the launch outcome charts. |
| `media/video/desktop-walkthrough-poster.jpg` | 1920×1080 | ISS ground track on a world map with pass predictions for Greenwich listed in the sidebar. |
| `media/video/feature-pass-predictor.mp4` / `.webm` | 1920×1080, 19.1 s, no audio | Searching for ISS (ZARYA), seeing its live position and orbit, entering the Greenwich coordinates, predicting passes, and zooming into the orange ground track over London. |
| `media/video/feature-pass-predictor-poster.jpg` | 1920×1080 | Map of Europe with the orange ground track of the best ISS pass crossing London, beside the pass table. |
| `media/video/phone-tour.mp4` / `.webm` | 780×1688 (390 px @2×), 14.7 s, no audio | Phone tour: tracker with pass results and map, the 3D orbit viewer, and the launch outcome charts on a 390 pixel wide screen. |
| `media/video/phone-tour-poster.jpg` | 780×1688 | Phone view of the pass table above a map showing the ISS orbit and the Greenwich pass track. |
| `media/screenshots/desktop-01-tracker-live.png` | 3840×2160 | Orbital Tracker dashboard: live ISS position readout beside a world map showing the ISS marker and its next orbit as a blue ground track. |
| `media/screenshots/desktop-02-pass-predictor.png` | 3840×2160 | Pass predictor results for an observer at the Royal Observatory Greenwich: a table of upcoming ISS passes and the best pass drawn as an orange ground track. |
| `media/screenshots/desktop-03-pass-track-zoom.png` | 3840×2160 | Map zoomed in on Western Europe showing the orange ground track of the highest ISS pass crossing over London, with the observer marked in green. |
| `media/screenshots/desktop-04-orbit-3d.png` | 3840×2160 | 3D orbit viewer: a dark-blue globe with one revolution of the ISS orbit drawn as a blue ring and the current position as a white dot. |
| `media/screenshots/desktop-05-missions.png` | 3840×2160 | Mission outcomes page: summary cards, a monthly stacked bar chart and a doughnut chart of launch outcomes for 2026 from Launch Library 2. |
| `media/screenshots/desktop-06-missions-full.png` | 3840×3018 | Full mission outcomes page including the top providers table and the table of recent launch failures with notes. |
| `media/screenshots/phone-01-tracker.png` | 780×1688 | Phone view of the tracker: search box, live ISS position readout and the pass predictor form with results. |
| `media/screenshots/phone-02-map.png` | 780×1688 | Phone view of the map with the ISS orbit, the Greenwich pass track and the map key. |
| `media/screenshots/phone-03-pass-table.png` | 780×1688 | Phone view of the pass prediction table listing ISS passes over Greenwich for the next 7 days. |
| `media/screenshots/phone-04-orbit-3d.png` | 780×1688 | Phone view of the 3D orbit viewer with the ISS orbit around the globe and the TLE epoch status line. |
| `media/screenshots/phone-05-missions.png` | 780×1688 | Phone view of the mission outcomes summary cards and the monthly bar chart. |
| `media/screenshots/phone-06-missions-charts.png` | 780×1688 | Phone view of the monthly outcomes chart and the total-mix doughnut chart. |
| `media/web/*.jpg` | desktop 1920 px wide, phone 780 px wide | Same alt text as the PNG with the same name. |
| `og-image.jpg` | 1200×630 | Orbital Tracker dashboard showing the ISS ground track on a world map and pass predictions for Greenwich. |
| `card-square.jpg` | 1080×1080 | Orbital Tracker: map of Europe with the best ISS pass over London next to the live position and pass table. |

## Things I'm not sure about (verify before relying on them)

- **CelesTrak connectivity.** From the capture environment about 2 in 3 connections to celestrak.org were reset during the TLS handshake (likely that network's shared egress, possibly CelesTrak throttling). The retry and cache work around it. It may not happen on your host.
- **Launch Library rate limit.** The free API is rate-limited per IP (15 requests/hour for anonymous use, as I understand The Space Devs' docs; check before deploying). One uncached missions load uses up to 4 requests. Running more than one gunicorn worker splits the cache.
- **OpenStreetMap tiles.** The public tile servers have a usage policy that discourages heavy production traffic. A portfolio demo is probably fine, but check https://operations.osmfoundation.org/policies/tiles/ if it gets real traffic.
- **Licence of the screenshots.** They contain OSM map imagery. Keep the "© OpenStreetMap contributors" credit wherever they're shown; see https://www.openstreetmap.org/copyright for the exact terms.
- **Launch Library data terms.** I didn't verify The Space Devs' terms for redistributing their data in images; the screenshots credit them.
- **Known UX quirk (not fixed):** the 60-second auto-refresh re-fits the map to the orbit, so a zoomed-in view jumps back after up to a minute. The UTC readout also shows microseconds.
