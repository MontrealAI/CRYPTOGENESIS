set -euo pipefail
g++ -std=c++17 -I/usr/include/opencv4 -O3 -ffast-math portrait.cpp -lopencv_imgcodecs -lopencv_imgproc -lopencv_core -o portrait
mkdir -p output/portrait
./portrait | ffmpeg -hide_banner -nostdin -loglevel error -xerror -y -f rawvideo -s 1080x1920 -pix_fmt bgr24 -r 24 -i - -an -vf "scale=1080:1920:out_color_matrix=bt709,setsar=1,format=yuv420p" -colorspace bt709 -color_trc bt709 -color_primaries bt709 -g 96 -force_key_frames '2.1667,4.75,7.2083,9.75,12.2083,14.9167,17,19.2917,20.6667' -c:v libx264 -preset veryfast -crf 16 -threads 4 phone.mp4
for lg in EN FR-QC; do
  out=output/portrait/The-Detour-Vertical-$lg.mp4
  orig=../screening/Vertical-$lg.mp4
  ffmpeg -nostdin -v error -y -i phone.mp4 -i "$orig" -map 0:v -map 1:a -map 1:s -c copy -movflags +faststart "$out"
  ffmpeg -nostdin -v error -xerror -i "$out" -f null -
  test "$(ffprobe -v error -select_streams v -show_entries stream=nb_frames -of csv=p=0 "$out")" = 576
  cmp <(ffmpeg -v error -i "$orig" -map 0:a -f s16le -) <(ffmpeg -v error -i "$out" -map 0:a -f s16le -)
  cmp <(ffmpeg -v error -i "$orig" -map 0:s -f srt -) <(ffmpeg -v error -i "$out" -map 0:s -f srt -)
  cp "../screening/Vertical-$lg.srt" "output/portrait/The-Detour-Vertical-$lg.srt"
  ffprobe -v error -show_streams -show_format -of json "$out" > "output/portrait/probe-$lg.json"
done
ffmpeg -v error -y -i output/portrait/The-Detour-Vertical-EN.mp4 -vf "select='eq(n,10)+eq(n,43)+eq(n,61)+eq(n,98)+eq(n,136)+eq(n,169)+eq(n,187)+eq(n,222)+eq(n,243)+eq(n,286)+eq(n,305)+eq(n,347)+eq(n,366)+eq(n,385)+eq(n,425)+eq(n,451)+eq(n,466)+eq(n,487)+eq(n,515)+eq(n,553)',scale=234:416:flags=lanczos,tile=5x4:padding=2:margin=2" -frames:v 1 -q:v 2 output/portrait/sequence.jpg
cd output/portrait && sha256sum *.mp4 *.srt *.json *.jpg > SHA256SUMS && sha256sum -c SHA256SUMS