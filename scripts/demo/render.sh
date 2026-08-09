#!/usr/bin/env bash
# render.sh <cast> <outdir> — render gif-preview + mp4 from an asciicast.
# Same pipeline as the shared mkdemo.sh, but with IDLE_LIMIT configurable so
# recorded pauses survive rendering (mkdemo hardcodes 0.12s, which collapses
# a ~25s session into ~3s of video).
set -euo pipefail
CAST="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
OUT="$(cd "$2" && pwd)"
IDLE_LIMIT="${IDLE_LIMIT:-3.0}"
AGG=/Users/x/.cargo/bin/agg
FF=$("$MEDIA_VENV/bin/python" -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())")
cd "$OUT"
echo "== rendering 30fps source (for mp4)"
"$AGG" --theme dracula --cols 100 --rows 30 --fps-cap 30 --idle-time-limit "$IDLE_LIMIT" --speed 1.0 --last-frame-duration 1.5 "$CAST" /tmp/raw30.gif
echo "== transcoding to mp4 (h264, yuv420p, faststart)"
"$FF" -y -i /tmp/raw30.gif -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2" -c:v libx264 -preset slow -crf 20 -pix_fmt yuv420p -movflags +faststart -an demo.mp4
echo "== rendering preview gif (first 12s, 10fps)"
"$AGG" --theme dracula --cols 100 --rows 30 --fps-cap 10 --idle-time-limit "$IDLE_LIMIT" --speed 1.5 --last-frame-duration 1.5 --select ..12 "$CAST" demo.gif
rm -f /tmp/raw30.gif
echo "== results"
"$FF" -i demo.mp4 2>&1 | grep -E "Duration|Video:" || true
ls -la demo.gif demo.mp4
