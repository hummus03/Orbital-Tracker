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
(`python app.py` is for local use; set `FLASK_DEBUG=1` to enable the debugger.)

### Production

```bash
gunicorn -w 1 --threads 8 -b 0.0.0.0:8000 app:app
```

One worker keeps the in-memory Launch Library cache shared (the free API is rate limited).
No API keys, database or `.env` are needed.

First use of subsolar sun position may download JPL `de421.bsp` once (~17 MB) into this folder.

## Data

CelesTrak, The Space Devs (Launch Library), OpenStreetMap tiles. See app footer for links.
