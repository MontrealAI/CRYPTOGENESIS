#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
sha256sum --strict --quiet -c SHA256SUMS
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export XDG_DATA_HOME="$work/xdg" XDG_CACHE_HOME="$work/cache"
mkdir -p "$XDG_DATA_HOME/fonts"
cp fonts/*.ttf "$XDG_DATA_HOME/fonts/"
fc-cache -f "$XDG_DATA_HOME/fonts"
fc-match 'Cormorant Garamond:style=Bold'
fc-match Jost
cp chronos.cc build.sh "$work/"
for f in art/*.jpg; do
  output="$work/$(basename "$f" .jpg).rgb"
  ffmpeg -v error -nostdin -threads 1 -i "$f" -filter_threads 1 -frames:v 1 -c:v rawvideo -threads 1 -pix_fmt rgb24 -f rawvideo "$output"
  test "$(stat -c %s "$output")" = 4720056
done
(cd "$work"; bash build.sh)
mkdir -p output
dst="$PWD/output/SOVEREIGN-Chronos-Vertical.mp4"
(cd "$work"; ./chronos) | ffmpeg -v error -nostdin -y -threads 1 -f rawvideo -pixel_format rgb24 -video_size 1044x1856 -framerate 24 -i pipe:0 -i chronos.m4a -i en.srt -i fr.srt \
  -map 0:v -map 1:a -map 2 -map 3 -map_metadata -1 \
  -filter_threads 2 -vf 'scale=1080:1920:flags=lanczos:out_color_matrix=bt709:out_range=tv,format=yuv420p' \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:v libx264 -preset fast -crf 16 -pix_fmt yuv420p \
  -c:a copy -c:s mov_text -disposition:s:0 0 -disposition:s:1 0 -metadata:s:s:0 language=eng -metadata:s:s:1 language=fra \
  -metadata:s:a:0 language=eng -metadata title="CHRONOS ∞ | A Thousand Possible Futures" -metadata artist="MONTREAL.AI" -movflags +faststart -t 34 "$dst"
ffprobe -v error -show_streams -show_format -of json "$dst" >output/tracks.json
python3 - <<'PY'
import json
media = json.load(open("output/tracks.json"))
v, a, en, fr = media["streams"]
if (v["width"], v["height"], v["nb_frames"], v["r_frame_rate"], a["codec_name"], en["tags"]["language"], fr["tags"]["language"]) != (1080, 1920, "816", "24/1", "aac", "eng", "fra") or abs(float(media["format"]["duration"]) - 34) > .06:
    raise SystemExit("Incomplete trailer")
PY
ffmpeg -nostdin -v error -xerror -i "$dst" -map 0:v -map 0:a -f null -
(cd output; sha256sum SOVEREIGN-Chronos-Vertical.mp4 > SHA256SUMS)
