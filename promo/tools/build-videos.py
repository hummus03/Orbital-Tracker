#!/usr/bin/env python3
"""
Turn screencast frames recorded by capture.js into trimmed MP4 + WebM + poster.

    python3 promo/tools/build-videos.py [name ...]

Each recording's timeline.json holds the real timestamp of every frame Chrome
painted, plus "cut" windows where the script was waiting on the network. Every
frame is shown for exactly as long as it was on screen, minus any time inside a
cut window. No frames are invented or reordered; loading time is just removed.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

PROMO = Path(__file__).resolve().parent.parent
RAW = PROMO / ".raw"
OUT = PROMO / "media" / "video"
FPS = 30

# Where to take each poster from, as a fraction of the trimmed duration.
POSTER_AT = {
    "desktop-walkthrough": 0.44,
    "feature-pass-predictor": 0.98,
    "phone-tour": 0.40,
}


def overlap(a0: float, a1: float, cuts: list[list[float]]) -> float:
    total = 0.0
    for c0, c1 in cuts:
        lo, hi = max(a0, c0), min(a1, c1)
        if hi > lo:
            total += hi - lo
    return total


def build(name: str) -> None:
    src = RAW / name
    tl = json.loads((src / "timeline.json").read_text())
    frames, cuts, end = tl["frames"], tl["cuts"], tl["end"]
    if not frames:
        raise SystemExit(f"{name}: no frames")
    entries = []
    for i, f in enumerate(frames):
        t0 = f["t"]
        t1 = frames[i + 1]["t"] if i + 1 < len(frames) else end
        dur = (t1 - t0) - overlap(t0, t1, cuts)
        if dur > 0.0005:
            entries.append((f["file"], dur))
    total = sum(d for _, d in entries)

    concat = src / "concat.txt"
    lines = []
    for file, dur in entries:
        lines.append(f"file '{(src / file).as_posix()}'")
        lines.append(f"duration {dur:.4f}")
    lines.append(f"file '{(src / entries[-1][0]).as_posix()}'")  # concat demuxer needs the last file twice
    concat.write_text("\n".join(lines) + "\n")

    OUT.mkdir(parents=True, exist_ok=True)
    w, h = tl["size"]["width"], tl["size"]["height"]
    vf = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad=ceil(iw/2)*2:ceil(ih/2)*2,fps={FPS},format=yuv420p"
    master = src / "master.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat),
         "-vf", vf, "-c:v", "libx264", "-preset", "slow", "-crf", "12", "-an", str(master)])

    mp4 = OUT / f"{name}.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(master), "-c:v", "libx264", "-preset", "slow",
         "-crf", "21", "-profile:v", "high", "-level", "4.2", "-pix_fmt", "yuv420p",
         "-movflags", "+faststart", "-an", str(mp4)])
    webm = OUT / f"{name}.webm"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(master), "-c:v", "libvpx-vp9", "-crf", "33", "-b:v", "0",
         "-row-mt", "1", "-deadline", "good", "-cpu-used", "2", "-pix_fmt", "yuv420p", "-an", str(webm)])
    poster = OUT / f"{name}-poster.jpg"
    at = total * POSTER_AT.get(name, 0.5)
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{at:.2f}", "-i", str(master), "-frames:v", "1",
         "-q:v", "3", str(poster)])
    kept = len(entries)
    removed = sum(c1 - c0 for c0, c1 in cuts)
    print(f"{name}: {total:.1f}s from {kept}/{len(frames)} frames, {removed:.1f}s of waiting cut "
          f"-> {mp4.name} {mp4.stat().st_size/1e6:.1f} MB, {webm.name} {webm.stat().st_size/1e6:.1f} MB")


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg not found")
    names = sys.argv[1:] or sorted(p.name for p in RAW.iterdir() if (p / "timeline.json").exists())
    for n in names:
        build(n)
