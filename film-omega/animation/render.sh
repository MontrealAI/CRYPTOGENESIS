set -euo pipefail
g++ -std=c++17 -I/usr/include/opencv4 -O3 -ffast-math cinema.cpp -lopencv_imgcodecs -lopencv_imgproc -lopencv_core -o cinema
mkdir -p output/draft
./cinema 426 1623 560 27
./cinema 3768 3936 560 19
./cinema 4269 4368 560 27
