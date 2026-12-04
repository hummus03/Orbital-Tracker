#!/usr/bin/env python3
"""
Build web-sized images, og-image.jpg and card-square.jpg from the real screenshots.

    python3 promo/tools/make-images.py

Only crops, scales and adds a plain title strip; the app content is untouched.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

PROMO = Path(__file__).resolve().parent.parent
SHOTS = PROMO / "media" / "screenshots"
WEB = PROMO / "media" / "web"
BG = (11, 15, 20)
TEXT = (232, 237, 244)
MUTED = (139, 156, 179)
ACCENT = (61, 157, 255)
FONT_DIR = Path("/usr/share/fonts/opentype/inter")


def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    for name in (f"Inter-{weight}.otf", "Inter-Regular.otf"):
        p = FONT_DIR / name
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)


def web_versions() -> None:
    WEB.mkdir(parents=True, exist_ok=True)
    for png in sorted(SHOTS.glob("*.png")):
        im = Image.open(png).convert("RGB")
        if png.name.startswith("desktop"):
            w = 1920
            q = 82
        else:
            w = im.width  # phone shots are already 780 px (390 @2x)
            q = 85
        h = round(im.height * w / im.width)
        out = WEB / (png.stem + ".jpg")
        im.resize((w, h), Image.LANCZOS).save(out, quality=q, optimize=True, progressive=True)
        print(f"web/{out.name} {w}x{h} {out.stat().st_size // 1024} KB")


def og_image() -> None:
    W, H = 1200, 630
    src = Image.open(SHOTS / "desktop-02-pass-predictor.png").convert("RGB")
    shot = src.resize((W, round(src.height * W / src.width)), Image.LANCZOS)  # 1200x675
    canvas = Image.new("RGB", (W, H), BG)
    canvas.paste(shot.crop((0, 0, W, H)), (0, 0))
    # Title strip with a soft fade above it, over the bottom of the map.
    band_h = 150
    fade = Image.new("L", (W, band_h + 60), 0)
    fd = ImageDraw.Draw(fade)
    for y in range(band_h + 60):
        fd.line([(0, y), (W, y)], fill=min(255, int(255 * y / 60)) if y < 60 else 252)
    overlay = Image.new("RGB", (W, band_h + 60), BG)
    canvas.paste(overlay, (0, H - band_h - 60), fade)
    d = ImageDraw.Draw(canvas)
    d.text((48, H - band_h + 10), "Orbital Tracker", font=font("Bold", 54), fill=TEXT)
    d.text((48, H - band_h + 80), "Live satellite tracking, pass prediction, 3D orbits and launch outcomes",
           font=font("Medium", 26), fill=MUTED)
    d.rectangle([48, H - band_h - 2, 128, H - band_h + 2], fill=ACCENT)
    out = PROMO / "og-image.jpg"
    canvas.save(out, quality=88, optimize=True, progressive=True)
    print(f"{out.name} {canvas.size} {out.stat().st_size // 1024} KB")


def card_square() -> None:
    S = 1080
    canvas = Image.new("RGB", (S, S), BG)
    d = ImageDraw.Draw(canvas)
    d.rectangle([60, 64, 140, 68], fill=ACCENT)
    d.text((60, 88), "Orbital Tracker", font=font("Bold", 64), fill=TEXT)
    d.text((60, 172), "Where is the ISS now, and when does it pass overhead?", font=font("Medium", 30), fill=MUTED)

    # Main image: the zoomed pass track over Europe with the sidebar readout.
    src = Image.open(SHOTS / "desktop-03-pass-track-zoom.png").convert("RGB")  # 3840x2160
    crop = src.crop((0, 0, 2880, 2160))  # sidebar + western half of the map, 4:3
    main_w = S - 120
    main = crop.resize((main_w, round(crop.height * main_w / crop.width)), Image.LANCZOS)  # 960x720
    top = 240
    shadow = Image.new("RGBA", (main.width + 40, main.height + 40), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rectangle([20, 20, main.width + 20, main.height + 20], fill=(0, 0, 0, 150))
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))
    canvas.paste(shadow, (60 - 20, top - 12), shadow)
    canvas.paste(main, (60, top))
    d.rectangle([60, top, 60 + main.width - 1, top + main.height - 1], outline=(36, 48, 68), width=2)
    d.text((60, top + main.height + 28), "Flask · Skyfield (SGP4) · Leaflet · Three.js · Chart.js",
           font=font("Medium", 26), fill=MUTED)
    out = PROMO / "card-square.jpg"
    canvas.save(out, quality=88, optimize=True, progressive=True)
    print(f"{out.name} {canvas.size} {out.stat().st_size // 1024} KB")


if __name__ == "__main__":
    web_versions()
    og_image()
    card_square()
