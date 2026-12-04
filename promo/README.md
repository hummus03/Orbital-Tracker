# Promo kit: Orbital Tracker

Real screenshots and screen recordings of the running app, plus everything needed to put it on a website.

- `index.html`: standalone showcase page (open it directly or serve the folder).
- `og-image.jpg` (1200×630), `card-square.jpg` (1080×1080): social images cropped from the screenshots.
- `media/`: `screenshots/` (2× PNG originals), `web/` (JPEG for the web), `video/` (MP4 + WebM + posters).
- `website-kit/`: `WEBSITE_PROMPT.md`, `PROJECT_FACTS.md`, `COPY.md`, `CREDITS.md`, `build-zip.sh`.

## Rebuilding the media

```bash
pip install -r requirements.txt
gunicorn -w 1 --threads 8 -b 127.0.0.1:8000 app:app   # production server, from the repo root
node promo/tools/capture.js all        # screenshots + raw video frames (needs Playwright + Chromium)
python3 promo/tools/build-videos.py    # trimmed MP4/WebM/posters (needs ffmpeg)
python3 promo/tools/make-images.py     # web JPEGs, og-image, card-square (needs Pillow)
bash promo/website-kit/build-zip.sh    # -> promo/dist/orbital-tracker-promo-kit.zip
```

The Launch Library API is rate-limited, so run the missions captures within one 15-minute cache window.
