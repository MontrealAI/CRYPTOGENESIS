// THE DETOUR  |  alternate portrait camera • 24 seconds at 24 fps
#define main landscape
#include "cinema.cpp"
#undef main

// The motion stand is sized for landscape cels. Set one window of the portrait on it at a time.
void portraitWindow(Mat &a,int top){
 copyMakeBorder(a(Rect(0,top,941,H)),pic,0,0,0,W-941,BORDER_CONSTANT);
}
void strike(Mat &a,int top){pic(Rect(0,0,941,H)).copyTo(a(Rect(0,top,941,H)));}
void finish(Mat x){
 Mat y;resize(x,y,Size(1080,1920),0.,0.,INTER_LANCZOS4);
 if(fwrite(y.data,1,1080*1920*3,stdout)!=1080*1920*3)exit(4);
}
void portrait(int entry,int length){
 cache.clear();Mat bg=board(entry);CV_Assert(bg.cols==941&&bg.rows==1672);
 for(int i=0;i<length;i++){
 n=i;t=i/24.;span=length/24.;u=(i+.5)/length;Mat a=bg.clone();seconds=t;
 if(entry==51){
 portraitWindow(a,0);
 stars(51,36,136,651,706,.83);
 double b=blink({.49,1.79});double k=s(.11,1.42);
 lens({250,594},65,81,.16,b,.9-.45*k,.66*k-.52);
 lens({369,558},21,73,-.10,b,.75,.27);
 glare({486,653},.48+.17*cos(t*6)+.33*k,sun,137);
 for(int j=0;j<16;j++){
 double f=(t-.22-j*.026)/1.48; if(f<=0||f>=1)continue;
 P p=curve({{487,655},{479,535},{522,491},{591,545},{552,596},{529,567},{594,491},{725,442}},f);
 sparkle(p,1.7+4.3*(1-j/16.),milk,pow(sin(pi*f),.47));}
 faintpetals(34,.88,217);strike(a,0);
 portraitWindow(a,731);glow({499,722},119,sun,.46+.24*cos(4*t));
 Path street={{820,386},{658,413},{452,436},{306,466},{229,496},{231,539},{338,559}};
 for(int j=0;j<10;j++)sparkle(curve(street,clip(.08+u*.86-.014*j)),j?2:6,sun,.79);
 dust(50,125,200,772,702,milk,-12,46);strike(a,731);
 }else if(entry==52){
 portraitWindow(a,0);stars(139,5,4,931,740,1.05);
 P p(470,649);
 for(int j=0;j<5;j++){
 auto pos=[&](double l){return p+rot(P((306+j*62)*cos(l),(46+j*16)*sin(l)),-.34+.04*j);};
 for(int k=0;k<16;k++){
 double f=T*(t*(.129-j*.012)+k*.0625+j*.138);P v=pos(f);
 if(norm(v-p)<134&&sin(f)<0)continue;
 double r=(.178+.081*cos(j+k))*(.9+.26*sin(f));
 expose(sail(),{1512,478},v,.72*cos(f)+.19*sin(7*t+k),r);
 sparkle(v,14.2*r,milk,.72);}
 }
 for(int j=0;j<2;j++){
 Path curve1={{469,549},{491,428},{589,298},{735,208},{893,213},{933,303},{854,446},{679,563},{563,605}};
 if(j==1)for(auto &x:curve1)x.x=942-x.x;
 trail(curve1,t*.39-.16*j,t*.39-.16*j-.35,sun,4.6,.92);}
 glare({468,648},.1+.42*beat(2.56,.34),sun,294);
 strike(a,0);portraitWindow(a,731);
 stars(125,14,367,900,527,.84);
 for(int j=0;j<17;j++){
 double f=phase(t*.22+noise(j));
 double sz=.097+.67*pow(1.-f,2)*(1+noise(j+81));
 P p=curve({{-302,923},{196,798},{678,598},{825,461},{594,429},{224,583},{-181,693}},f);
 p+=P(0,noise(5*j)*157-81);
 expose(sail(),{1512,478},p,-.8+.8*sin(t+j),sz);
 sparkle(p,8.14*sz,sun,.85);
 }strike(a,731);
 }else{
 portraitWindow(a,0);stars(76,220,13,698,129);
 meteor({{447,5},{381,36},{262,62}},.26,1.25,1.22,milk);
 water(407,708,11,72);water(609,642,24,92);
 Path track={{184,736},{137,712},{153,693},{198,669},{267,650},{337,642}};
 for(int j=0;j<18;j++)sparkle(curve(track,clip(.11+t*.315-.013*j)),j?2.03:6.17,sun,.71);
 glare({561,822},.45+.21*sin(4*t),sun,78);
 sparkle({687,252},8.1,sun,beat(.84,.21));
 sparkle({263,838},6.28,lilac,beat(1.68,.26));
 strike(a,0);portraitWindow(a,731);
 double z=blink({.67,1.93,2.21});
 lens({303,354},60,66,-.25,z,.82-s(1.2,1.6),-.44-.56*s(.21,.68));
 lens({402,325},29,55,-.44,z,.81-s(1.2,1.6),-.75);
 water(681,214,54,162);water(851,446,24,114);
 Path f={{990,287},{772,433},{628,362},{675,261},{801,260},{903,337},{988,277}};
 fly(curve(f,u),.33,t*2.06,true,.28*cos(t*4),0);
 faintpetals(27,.72,129);strike(a,731);
 if(t>2.94)a.convertTo(a,-1,1-s(2.94,3.34));
 }
 finish(a);
 }
}
void closeup(int entry,int first,int count,int x,int frames){
 cache.clear();shot=entry;art=board(entry);string fn=format("empty%d.png",entry);
 emptyplate=art;
 if(ifstream(fn).good()){Mat raw=read(fn);Mat tmp;copyMakeBorder(raw,tmp,0,max(0,H-raw.rows),0,max(0,W-raw.cols),BORDER_REPLICATE);emptyplate=tmp(frame).clone();}
 for(int i=0;i<count;i++){
  n=i+first;t=n/24.;u=(n+.5)/frames;span=frames/24.;seconds=t;
  pic=art.clone();draw();finish(pic(Rect(x,6,522,928)));
 }
}
int main(){
 cv::setNumThreads(1);init();
 portrait(51,52);                 // spark to arc
 closeup(10,39,62,901,192);       // she approaches and returns
 closeup(29,0,59,197,117);        // from Pip's eyeline
 closeup(29,56,61,1117,117);      // to the solar sail
 closeup(30,15,59,572,129);       // match cut to heart of star
 portrait(52,65);                 // orbit becomes wing
 closeup(31,16,50,967,126);       // the same light caught in water
 closeup(5,9,55,34,78);           // a quiet no
 closeup(10,126,33,379,192);      // he lowers the lamp
 portrait(53,80);                 // title
 return 0;
}