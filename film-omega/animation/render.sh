set -euo pipefail
g++ -std=c++17 -I/usr/include/opencv4 -O3 -ffast-math cinema.cpp -lopencv_imgcodecs -lopencv_imgproc -lopencv_core -o cinema
mkdir -p output/first
# 114 + 30 + 51 + 63 + 119 + 124 + 64 + 56 + 32 + 67 = 720
{
  ./cinema 234 348
  ./cinema 1710 1740
  ./cinema 1791 1842
  ./cinema 3805 3868
  ./cinema 5661 5780
  ./cinema 5780 5904
  ./cinema 5907 5971
  ./cinema 6037 6093
  ./cinema 6133 6165
  ./cinema 6533 6600
} | ffmpeg -nostdin -loglevel error -y -f rawvideo -s 1672x941 -pix_fmt bgr24 -r 24 -i - -an -vf "scale=1920:1080:flags=lanczos:out_color_matrix=bt709,setsar=1,format=yuv420p" -colorspace bt709 -color_trc bt709 -color_primaries bt709 -g 120 -force_key_frames '4.75,6,8.125,10.75,15.708,20.875,23.54167,25.875,27.208' -c:v libx264 -preset veryfast -crf 16 -threads 4 trailer.mp4
for lg in EN FR-QC; do
  out=output/first/The-Detour-Trailer-$lg.mp4
  orig=../screening/Trailer-$lg.mp4
  ffmpeg -nostdin -v error -y -i trailer.mp4 -i $orig -map 0:v -map 1:a -map 1:s -c copy -movflags +faststart "$out"
  ffmpeg -nostdin -v error -xerror -i "$out" -f null -
  ffprobe -v error -show_entries stream=codec_name,nb_frames,duration -of compact "$out"
  test "$(ffprobe -v error -select_streams v -show_entries stream=nb_frames -of csv=p=0 "$out")" = 720
done
cd output/first && sha256sum *.mp4 > SHA256SUMS
