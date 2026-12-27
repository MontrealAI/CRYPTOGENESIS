// Intermediate UHD picture only, with no soundtrack or live interface.
#define main portraitMain
#include "chronos.cc"
#undef main
int main(int argc, char** argv){
 if (argc != 3) return 1;
 const int start = stoi(argv[1]), end = stoi(argv[2]);
 if (start < 0 || start >= end || end > 1488) return 2;
 portraitOverlay=true;
 for(int i = start; i < end; ++i) {
   frame(i);
   if(fwrite(pix,1,sizeof(pix),stdout)!=sizeof(pix))return 3;
 }
 return 0;
}
