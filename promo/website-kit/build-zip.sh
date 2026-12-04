#!/usr/bin/env bash
# Zip the promo kit (showcase page, social images, media and website-kit docs) into one file.
#
#   bash promo/website-kit/build-zip.sh [output.zip]
#
# Default output: promo/dist/orbital-tracker-promo-kit.zip
set -euo pipefail

KIT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # promo/
OUT="${1:-$KIT_DIR/dist/orbital-tracker-promo-kit.zip}"
case "$OUT" in /*) ;; *) OUT="$PWD/$OUT" ;; esac
NAME="orbital-tracker-promo-kit"

command -v zip >/dev/null || { echo "zip is not installed" >&2; exit 1; }

required=(
  index.html og-image.jpg card-square.jpg
  website-kit/WEBSITE_PROMPT.md website-kit/PROJECT_FACTS.md website-kit/COPY.md website-kit/CREDITS.md
  media/video/desktop-walkthrough.mp4 media/video/desktop-walkthrough.webm media/video/desktop-walkthrough-poster.jpg
  media/video/feature-pass-predictor.mp4 media/video/feature-pass-predictor.webm media/video/feature-pass-predictor-poster.jpg
  media/video/phone-tour.mp4 media/video/phone-tour.webm media/video/phone-tour-poster.jpg
)
for f in "${required[@]}"; do
  [[ -f "$KIT_DIR/$f" ]] || { echo "missing: $f" >&2; exit 1; }
done

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
mkdir -p "$STAGE/$NAME"
cp "$KIT_DIR"/index.html "$KIT_DIR"/og-image.jpg "$KIT_DIR"/card-square.jpg "$STAGE/$NAME/"
cp -R "$KIT_DIR/media" "$STAGE/$NAME/media"
mkdir -p "$STAGE/$NAME/website-kit"
cp "$KIT_DIR"/website-kit/*.md "$KIT_DIR"/website-kit/build-zip.sh "$STAGE/$NAME/website-kit/"

mkdir -p "$(dirname "$OUT")"
rm -f "$OUT"
# Media are already compressed; store them, deflate the text.
(cd "$STAGE" && zip -q -r -n .mp4:.webm:.jpg:.png "$OUT" "$NAME" -x '*.DS_Store')

echo "wrote $OUT ($(du -h "$OUT" | cut -f1), $(unzip -Z1 "$OUT" | grep -vc '/$') files)"
