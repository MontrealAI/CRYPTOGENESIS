set -eu
g++ -std=c++17 -Ofast -fopenmp -march=native -ffast-math -Wall -Wno-misleading-indentation chronos.cc -l:libpangocairo-1.0.so.0 -l:libpango-1.0.so.0 -l:libgobject-2.0.so.0 -l:libcairo.so.2 -o chronos
