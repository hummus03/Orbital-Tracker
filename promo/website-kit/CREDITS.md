# Credits

## Photos

**No photographs are used in this kit.** Every image and video is a screen capture of the Orbital Tracker app
running locally in production mode on 4 December 2026 (UTC). There were no CC0 / CC BY / CC BY-SA photos to
credit.

## Demo data

The inputs are demo data chosen for the recordings. There are no user accounts, people or personal data in the app.

| Input | Value | Why |
|---|---|---|
| Satellite | ISS (ZARYA), NORAD 25544 | Best-known satellite; public data |
| Observer | Royal Observatory Greenwich, 51.4769° N, 0.0005° W | Public landmark (not anyone's home) |
| Missions window | 12 months, all providers | App default |

The values on screen (positions, pass times, launch counts) are real public data as fetched on capture day.
They will be different when the app is run again.

## Data and map sources shown on screen

| What | Source | Credit / terms |
|---|---|---|
| Map imagery (tiles and map data) | OpenStreetMap | © OpenStreetMap contributors. Terms: https://www.openstreetmap.org/copyright. Keep this credit next to any screenshot or video that shows the map. |
| Orbital elements (TLEs) | CelesTrak, https://celestrak.org/ | Credit CelesTrak as the source |
| Launch records | Launch Library 2 by The Space Devs, https://thespacedevs.com | Credit The Space Devs |
| Sun position | JPL DE421 ephemeris (NASA JPL) via Skyfield | NASA JPL product |

## Software in the app

| Library | Licence |
|---|---|
| Flask | BSD-3-Clause |
| Skyfield | MIT |
| sgp4 (used by Skyfield) | MIT |
| requests | Apache-2.0 |
| gunicorn | MIT |
| Leaflet | BSD-2-Clause |
| Three.js | MIT |
| Chart.js | MIT |

## Kit assets

- `og-image.jpg` and `card-square.jpg` are crops of the real screenshots with a title set in Inter (SIL Open Font License).
- The white dot in the desktop videos is a pointer overlay added during capture; it is not part of the app.
