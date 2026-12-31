set -euo pipefail
g++ -std=c++17 -I/usr/include/opencv4 -O3 -ffast-math cinema.cpp -lopencv_imgcodecs -lopencv_imgproc -lopencv_core -o cinema
mkdir -p reel
cuts=(0 1296 2577 3936 5238 6600)
n="$1"
first=${cuts[$n]}
last=${cuts[$n+1]}
keyframes=$(awk -v a="$first" -v b="$last" '($1*24>=a)&&($1*24<b){printf "%s%.6f",s,$1-a/24;s=","}' ../cut.txt)
printf 'Reel %s  Frames %s–%s   Cuts %s\n' "$n" "$first" "$last" "$keyframes"
format=(-c:v libx264 -preset veryfast -threads 4 -video_track_timescale 24000 -color_range tv -color_trc bt709 -color_primaries bt709 -colorspace bt709 -pix_fmt yuv420p -force_key_frames "$keyframes" -x264-params 'keyint=360:scenecut=0:rc-lookahead=30:aq-mode=3')
./cinema "$first" "$last" | ffmpeg -hide_banner -nostdin -y -nostats -f rawvideo -pix_fmt bgr24 -s 1672x941 -r 24 -i - \
  -filter_complex "[0:v]scale=3840:2160:flags=lanczos+accurate_rnd:out_color_matrix=bt709:force_original_aspect_ratio=increase,crop=3840:2160,setsar=1,format=yuv420p,split=2[print][light]" \
  -map '[print]' -an "${format[@]}" -crf 16 reel/art-$n.mp4 \
  -map '[light]' -an "${format[@]}" -crf 17 -maxrate 2530k -bufsize 5850k reel/web-$n.mp4
for f in reel/*.mp4; do
  test "$(ffprobe -v error -select_streams v -show_entries stream=nb_frames -of csv=p=0 "$f")" = "$((last-first))"
  ls -l "$f"
done
