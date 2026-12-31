set -euo pipefail
g++ -std=c++17 -I/usr/include/opencv4 -O3 -ffast-math cinema.cpp -lopencv_imgcodecs -lopencv_imgproc -lopencv_core -o cinema
mkdir -p output/draft
./cinema 0 234 672 31
./cinema 1776 2040 672 13
./cinema 3333 3441 672 13
./cinema 3768 3936 672 24
./cinema 6033 6096 672 10
