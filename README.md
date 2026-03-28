# Orbital Dashboard

Flask app: satellite tracking (CelesTrak TLE + SGP4), pass prediction, mission launch outcomes (Launch Library 2), and a Three.js 3D orbit view.

## Run

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000 — `/missions` and `/orbit3d` for other pages.

First use of subsolar sun position may download JPL `de421.bsp` once (~17 MB) into this folder.

## Data

CelesTrak, The Space Devs (Launch Library), OpenStreetMap tiles. See app footer for links.
