# Orbital Tracker: copy

Every line here is backed by PROJECT_FACTS.md. Don't add numbers (users, speed, accuracy) that aren't there.

## Project name

Orbital Tracker

## Taglines (pick one)

- Where is the ISS right now, and when does it pass over you?
- Live satellite tracking and pass prediction, from raw orbital elements to a map.
- From a two-line element set to a ground track, a pass table and a 3D orbit.

## One sentence (cards, resume line, meta description, ≤160 chars)

> A Flask app that tracks satellites from CelesTrak TLEs with SGP4, predicts passes over any location and charts recent launch outcomes.

## Short description (project card, ~45 words)

Orbital Tracker pulls current orbital elements from CelesTrak and propagates them with SGP4 (Skyfield) to show
a satellite's live position and next orbit on a map. Enter any location to get upcoming passes, with the best
one drawn as a ground track. Includes a Three.js 3D orbit view and launch outcome charts.

## Long description (project page, ~150 words)

Orbital Tracker is a Python/Flask web app for following satellites. Search CelesTrak by name and it fetches the
satellite's latest two-line element set (TLE), propagates it with the SGP4 model through Skyfield, and shows the
live sub-satellite point, altitude and the age of the orbital data, plus one full orbit as a ground track on a
Leaflet/OpenStreetMap map.

The pass predictor takes any latitude and longitude and lists rise, peak and set times for the next 1–14 days
above a chosen minimum elevation, then draws the best pass on the map. A Three.js page renders one revolution of
the orbit in 3D, and a missions page aggregates recent launches from The Space Devs' Launch Library 2 into
monthly outcome charts and a provider table.

The backend is a small JSON API with in-memory caches for the rate-limited public data sources; the frontend is
plain JavaScript with no build step.

## "What I built / learned" bullets (first person; edit to match your experience)

- Built a Flask JSON API around Skyfield's SGP4 propagation: live position, ground tracks, 3D orbit samples and pass events.
- Predicted satellite passes for any observer with Skyfield's `find_events`, and drew the best pass as a ground track.
- Handled real-world data issues: stale TLEs (age warning), ground tracks crossing the antimeridian, rate-limited and flaky public APIs (caching and retries).
- Visualised the same orbit three ways: a Leaflet map, a Three.js scene and Chart.js launch statistics.

## Resume line

**Orbital Tracker** (Python, Flask, Skyfield/SGP4, Leaflet, Three.js): web app that tracks satellites from live
TLE data, predicts passes over any location, and visualises orbits in 2D and 3D.

## Feature list (short labels)

- Live satellite position (SGP4)
- One-orbit ground track
- Pass predictor (rise / peak / set, azimuths)
- Best-pass ground track on the map
- Subsolar point (JPL DE421)
- 3D orbit viewer (Three.js)
- Launch outcome charts (Launch Library 2)
- Responsive down to phone width
- Optional: provider filter, browser geolocation, custom TLEs

## Video captions

- Walkthrough (32 s): "Search, live position, pass prediction, 3D orbit and launch charts: a real recording of the production build."
- Main feature (19 s): "Predicting ISS passes over Greenwich and drawing the best pass over London."
- Phone (15 s): "The same three pages at phone width."

## Words to avoid

- "Visible passes" or "when you can see it": the app does not check sunlight or darkness. Say "passes overhead" or "passes above N° elevation".
- "Real-time" for the 3D view: it shows one revolution computed when the page loads. The map position refreshes every 60 s, so say "live (updates every minute)".
- "Deployed", "used by", "production traffic": not true yet.
- "Accurate to X km": not measured.
