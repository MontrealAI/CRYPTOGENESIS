#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
sha256sum --strict --quiet -c SHA256SUMS
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export XDG_DATA_HOME="$work/xdg" XDG_CACHE_HOME="$work/cache" OMP_WAIT_POLICY=PASSIVE
mkdir -p "$XDG_DATA_HOME/fonts"
cp fonts/*.ttf "$XDG_DATA_HOME/fonts/"
fc-cache -f "$XDG_DATA_HOME/fonts"
cp chronos.cc reels.cc "$work/"
sed 's/chronos.cc/reels.cc/' build.sh > "$work/build.sh"
for f in art/*.jpg; do
  output="$work/$(basename "$f" .jpg).rgb"
  ffmpeg -v error -nostdin -threads 1 -i "$f" -filter_threads 1 -frames:v 1 -c:v rawvideo -threads 1 -pix_fmt rgb24 -f rawvideo "$output"
  test "$(stat -c %s "$output")" = 4720056
done
(cd "$work"; bash build.sh)
mkdir -p output
shots=(258 360 438 542 653 732 864 915 1029 1110 1170 1256 1316 1488)
for ((i=0;i<${#shots[@]}-1;i++)); do
 a=${shots[i]}
 b=${shots[i+1]}
 dst="$PWD/output/$a-$b.mp4"
 echo "Compositing frames [$a, $b)"
 (cd "$work"; ./chronos "$a" "$b") | ffmpeg -nostdin -v error -y -threads 1 -f rawvideo -pixel_format rgb24 -video_size 3840x2160 -framerate 24 -i pipe:0 -an -filter_threads 2 -vf 'scale=iw:ih:out_color_matrix=bt709:out_range=tv,format=yuv420p' -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:v libx264 -preset veryfast -threads 3 -crf 15.8 -x264-params 'rc-lookahead=7:bframes=2:ref=2:keyint=72' -video_track_timescale 24000 "$dst"
 test "$(ffprobe -v error -select_streams v:0 -show_entries stream=nb_frames -of csv=p=0 "$dst")" = "$((b-a))"
done
(cd output; sha256sum *.mp4 > SHA256SUMS)
