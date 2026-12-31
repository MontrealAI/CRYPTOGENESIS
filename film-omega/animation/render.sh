set -eu
mkdir -p output/layout
g++ -std=c++17 -I/usr/include/opencv4 -O3 -ffast-math cinema.cpp -lopencv_imgcodecs -lopencv_imgproc -lopencv_core -o cinema
./cinema
for f in ../screening/*-4K.mp4; do ffprobe -hide_banner "$f" 2>&1 | grep -E 'Duration|Stream'; done
