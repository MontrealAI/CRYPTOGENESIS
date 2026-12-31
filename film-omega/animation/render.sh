set -euo pipefail
g++ -std=c++17 -I/usr/include/opencv4 -O3 -ffast-math cinema.cpp -lopencv_imgcodecs -lopencv_imgproc -lopencv_core -o cinema
mkdir -p output/draft
./cinema 234 426 768 19
./cinema 1623 1776 768 16
./cinema 3936 4044 768 7
(./cinema 234 426 1280; ./cinema 1623 1776 1280; ./cinema 3936 4044 1280) | ffmpeg -loglevel error -y -f rawvideo -pix_fmt bgr24 -s 1280x720 -r 24 -i - -an -vf format=yuv420p -c:v libx264 -crf 17 -movflags +faststart output/acting.mp4
