// THE DETOUR / LE DÉTOUR    •   24 frames per second, locked rostrum
// Positions are in the painter's original pixel coordinates. Every cel has a
// single registration peg. Only whole cel movement, never mesh interpolation.
#include <opencv2/imgproc.hpp>
#include <opencv2/imgcodecs.hpp>
#include <array>
#include <cmath>
#include <vector>
#include <map>
#include <algorithm>
#include <fstream>
#include <iostream>
using namespace cv;
using namespace std;
using P=Point2d;
using Path=vector<P>;
using Col=Vec3d;
const double pi=CV_PI,T=2*pi;
const Col sun(89,182,255), milk(194,235,255), lilac(255,117,214), sky(255,194,112);
const int W=1672,H=941;
const Rect frame(0,0,W,H);
Mat art,emptyplate,pic;
double t,u,span,seconds;
int shot,n;
double clip(double a){return clamp(a,0.,1.);}
double phase(double x){return x-floor(x);}
double ease(double x){x=clip(x);return x*x*(3-2*x);}
double s(double a,double b){return ease((t-a)/(b-a));}
double hump(double a,double b){return pow(sin(pi*clip((t-a)/(b-a))),2);}
double beat(double a,double d){double x=(t-a)/d;return exp(-x*x);}
double noise(int i){return phase(45342.8591*sin(i*89.5431+.23));}
P at(P a,P b,double f){return a+(b-a)*f;}
P dir(double angle){return {cos(angle),sin(angle)};}
P rot(P q,double d){return {q.x*cos(d)-q.y*sin(d),q.y*cos(d)+q.x*sin(d)};}
P curve(const Path& v,double q){int k=v.size()-1;double pos=clip(q)*k;int i=min(k-1,int(pos));double x=pos-i;P a=v[max(0,i-1)],b=v[i],c=v[i+1],d=v[min(k,i+2)];return b+((c-a)+((a*2-b*5+c*4-d)+(-a+b*3-c*3+d)*x)*x)*(.5*x);}
Mat read(string name,int f=1){Mat a=imread(name,f);if(a.empty())throw runtime_error(name);return a;}
Mat board(int k){return read(format("../images/%02d.%s",k,k<9?"jpg":"png"));}
void glow(P c,double r,Col col,double power=1,double aspect=1){
 if(r<=0||power<.002)return;
 double iw=1./r,ih=iw/aspect;int x1=max(0,int(c.x-r)),x2=min(W,int(c.x+r+1)),y1=max(0,int(c.y-r*aspect)),y2=min(H,int(c.y+r*aspect+1));
 if(x1>=x2||y1>=y2)return;
 for(int y=y1;y<y2;y++){auto row=pic.ptr<Vec3b>(y);double v=1-pow((y-c.y)*ih,2);
 for(int x=x1;x<x2;x++){double h=v-pow((x-c.x)*iw,2);if(h<=0)continue;
 double e=power*h*h*h; for(int j=0;j<3;j++){double l=col[j]*e;row[x][j]=saturate_cast<uchar>(row[x][j]+(l>0?l*(1-row[x][j]*.00245):row[x][j]*l/255));}}}
}
void sparkle(P p,double a,Col c=sun,double k=1){
 if(a<.1||k<=0)return;
 glow(p,8*a,c,.19*k);glow(p,3*a,c,.58*k);glow(p,a*1.13,milk,k*1.4);
 glow(p,6*a,milk,k*.65,.079);glow(p,.51*a,milk,k*.48,8);
}
void brush(P a,P b,double z,Col color,double alpha){
 Rect bnd=Rect(floor(min(a.x,b.x))-z-2,floor(min(a.y,b.y))-z-2,ceil(abs(a.x-b.x)+2*z+6),ceil(abs(a.y-b.y)+2*z+6))&frame;
 if(bnd.empty()||alpha<.005)return;P d=b-a;double isq=1/max(.01,d.dot(d));
 for(int y=bnd.y;y<bnd.br().y;y++){auto row=pic.ptr<Vec3b>(y);
 for(int x=bnd.x;x<bnd.br().x;x++){P w=P(x,y)-a;w-=d*clip(w.dot(d)*isq);double h=1-w.dot(w)/(z*z);if(h<=0)continue;double e=h*h*alpha;
 for(int j=0;j<3;j++)row[x][j]=saturate_cast<uchar>(row[x][j]+color[j]*e*(1-row[x][j]*.0026));}}
}
void ray(P a,P b,double power,Col color=sun,double w=1){
 int count=1+int(norm(b-a)/40);for(int i=0;i<count;i++){
 P q=at(a,b,i*1./count),r=at(a,b,(i+1.)/count);
 brush(q,r,w*10,color,.12*power);brush(q,r,w*3,color,.49*power);brush(q,r,w*1.15,milk,power);}}
void trail(const Path& path,double head,double tail,Col col=sun,double r=4,double power=1){
 if(head<=0||tail>=1||power<=.002)return;
 P p=curve(path,clip(tail));int m=max(3,int((clip(head)-clip(tail))*path.size()*11));
 for(int i=1;i<=m;i++){double h=clip(tail)+(clip(head)-clip(tail))*i/m;
 P q=curve(path,h);double f=clip((h-tail)/max(.0001,head-tail));brush(p,q,r,col,power*(.18+.82*f)*.44);brush(p,q,1.3,milk,power*f);p=q;}
 sparkle(p,r*1.75,col,power*(head<1?1:clip(1-(head-1)*3)));
}
struct Cel {Mat tile;P origin;};
map<string,Cel> cache;
Cel wing[8]; 
Cel matte(Mat source,Mat a,P origin,Rect crop){
 vector<Mat> c;split(source(crop),c);c.push_back(a(crop));Mat tile;merge(c,tile);return {tile,origin+P(crop.tl())};
}
void init(){Mat atlas=read("wings.png",-1);
 for(int i=0;i<8;i++){
 int k=i%4;
 int X[]={0,442,881,1334,1774},x=X[k],y=i<4?0:434;
 Mat tile=atlas(Rect(x,y,X[k+1]-x,i<4?430:453)).clone();
 for(int j=0;j<tile.rows;j++){auto row=tile.ptr<Vec4b>(j);
 for(int l=0;l<tile.cols;l++){auto &v=row[l];double a=v[3]/255.;v[3]=saturate_cast<uchar>(255*ease((a-.27)/.63));}}
 wing[i]={tile,P(x-(289+444*k),y-(i<4?294:698))};
 }}
const Cel& part(const string& key,const Path& pts,bool smooth=true,double feather=1.8,Mat src=Mat()){
 auto it=cache.find(key);if(it!=cache.end())return it->second;
 Mat a=Mat::zeros(H,W,CV_8U);vector<Point> p;
 if(smooth){
 Path g=pts;g.push_back(pts[0]);g.push_back(pts[1]);g.insert(g.begin(),pts.back());
 for(int i=0;i<int(pts.size())*7;i++)p.push_back(curve(g,(1.+i/7.)/(g.size()-1)));
 }else for(auto q:pts)p.push_back(q);
 fillPoly(a,vector<vector<Point>>{p},Scalar(255),LINE_AA);Rect b=boundingRect(p);
 b=Rect(b.x-8,b.y-8,b.width+16,b.height+16)&frame;
 if(feather>.05)GaussianBlur(a(b),a(b),{0,0},feather);
 return cache[key]=matte(src.empty()?art:src,a,P(),b);
}
const Cel& oval(string key,P center,double rx,double ry,double d=0,double f=1.1){
 auto it=cache.find(key);if(it!=cache.end())return it->second;
 Path p;for(int i=0;i<64;i++)p.push_back(center+rot(P(rx*cos(i*T/64),ry*sin(i*T/64)),d));
 return part(key,p,false,f);
}
void expose(const Cel& c,P peg,P target,double angle=0,double size=1,double a=1,bool left=false){
 if(a<.001||size<=0)return;
 double co=cos(angle)*size,si=sin(angle)*size,z=left?-1:1;
 auto xf=[&](P x){x+=c.origin-peg;return P(co*x.x*z-si*x.y,si*x.x*z+co*x.y)+target;};
 P tl=xf({0,0});vector<Point2f> v{tl,xf({0.,double(c.tile.rows)}),xf({double(c.tile.cols),0.}),xf({double(c.tile.cols),double(c.tile.rows)})};
 Rect rr=boundingRect(v)&frame;if(rr.empty())return;
 Mat q;
 // The only transforms are translation, whole cel turns and uniform size for depth.
 Matx23d move(co*z,-si,tl.x-rr.x,si*z,co,tl.y-rr.y);
 warpAffine(c.tile,q,move,rr.size(),size<.68?INTER_LINEAR:INTER_CUBIC,BORDER_CONSTANT);
 for(int y=0;y<rr.height;y++){auto o=pic.ptr<Vec3b>(rr.y+y)+rr.x;auto in=q.ptr<Vec4b>(y);
 for(int x=0;x<rr.width;x++){auto v=in[x];if(v[3]==0)continue;
 if(v[3]==255&&a>=1){o[x]={v[0],v[1],v[2]};continue;}
 double k=v[3]*a/255.;for(int i=0;i<3;i++)o[x][i]=saturate_cast<uchar>(o[x][i]+k*(v[i]-o[x][i]));}}
}
void fly(P eye,double scale,double clock,bool left=false,double d=0,double settled=0,double shade=1){
 double b=phase(clock),pos=.5-.5*cos(T*b);
 int plate=int(round((1-settled)*7*pos));plate=clamp(plate,0,7);P h=eye+P(0,(1-settled)*scale*9*cos(T*(b+.13)));
 glow(h+P(left?58:-58,-36)*scale,202*scale,lilac,.12*shade);
 expose(wing[plate],{},h,d,scale,shade,left);glow(h+P(-2,-4)*scale,5.8*scale,milk,.77*shade);
}
void dust(int count,double x,double y,double w,double h,Col c=sun,double wind=9,double rise=17,double r=3.4){
 for(int i=0;i<count;i++){double q=noise(i+101),z=noise(i+201),v=phase(q-t*rise*(.55+z)/h);
 P p(x+w*phase(noise(i)+wind*(z+.1)*t/w+.012*sin(t+T*q)),y+h*v);double f=sin(pi*v)*(.48+.4*cos(1.86*t+29*z));
 glow(p,(.46+z)*r,c,f*.79);glow(p,(1.5+z)*r,c,.14*f);}
}
void water(double x,double y,double w,double h){
 for(int i=0;i<42;i++){double q=noise(i),r=phase(noise(i+120)+(.47+q*.62)*t);P p(x+w*q-.08*w*sin(8*r+q),y+r*r*h);
 brush(p,p+P(0,h*.17*(.2+r)),.55+noise(i+21)*1.6,Col(222,209,204),.065*sin(pi*r));}
}
double blink(initializer_list<double> hits){
 double z=0;for(double a:hits)z=max(z,s(a-.11,a)*s(a+.23,a+.038));return z;
}
// A hand timed, polished brass eyelid travels across the glass. Only the
// shutter covers the lens. Neither the lens nor its reflection is stretched.
void lens(P c,double rx,double ry,double angle,double close,double gaze=0,double pitch=0){
 if(rx<2)return;double co=cos(angle),si=sin(angle);int r=ceil(max(rx,ry))+1;
 if(close>.005){
 for(int y=max(0,int(c.y-r));y<min(H,int(c.y+r));y++){auto row=pic.ptr<Vec3b>(y);
 for(int x=max(0,int(c.x-r));x<min(W,int(c.x+r));x++){
  double X=((x-c.x)*co+(y-c.y)*si)/rx,Y=((y-c.y)*co-(x-c.x)*si)/ry;
  double d2=X*X+Y*Y;if(d2>1)continue;
  double edge=(Y+1.1-2.22*close+.22*(1-X*X))*ry;
  if(edge>1)continue;
  double l=.4+.26*(1-d2)+.26*Y-.12*X+.36*exp(-65*pow(Y-.45*X+.57,2))+.14*sin(Y*9.2+X*6.4);
  Col brass=Col(46,119,208)*max(0.,l)+Col(135,156,186)*exp(-800*pow((X+.38*Y+.43),2));
  if(edge>-3)brass=milk*.85;else if(edge>-6)brass=Col(8,13,24);
  double a=clip((1-d2)*rx*.48)*clip(1-edge);for(int k=0;k<3;k++)row[x][k]=saturate_cast<uchar>(row[x][k]*(1-a)+a*brass[k]);
 }}}
 P here=c+rot({(.44*gaze)*rx,(.4*pitch)*ry},angle);
 double o=1-close;
 glow(here,rx*.51,Col(230,129,255),.31*o);glow(here,rx*.147,lilac,.67*o);
 glow(here,rx*.082+1.25,milk,o);glow(here+P(.122*rx,-.09*ry),rx*.043+1,milk,.88*o);
}
void faintpetals(int count,double f=1,double speed=86){
 for(int i=0;i<count;i++){double a=noise(i+93),v=phase(noise(i+35)+t*(speed/H)*(.43+.79*a));
 double w=.7+a*a*3.4,r=t*(2+a)+i*76.2;
 P p(W*phase(noise(i*4+9)-.18*v+.042*sin(r*.65)),H*v);
 P b=dir(r*.74)*w;double m=f*sin(pi*v);
 brush(p-b,p+b,w*(.6+.6*abs(sin(r))),Col(224,111,243),m*.68);
 brush(p-b,p,w*.62,milk,m*.84);
 }
}


void offer(){
 // Geographical left remains the butterfly's side of the frame.
 pic=emptyplate.clone();dust(35,120,30,1490,811,lilac);
 double nod=.092*cos(t*1.8)-.084*beat(1.6,.68)+.11*s(4.55,5.8);
 P neck(1262,556);
 const Cel& body=part("torso",{{1214,531},{1136,583},{1085,588},{1087,623},{1130,621},{1165,730},{1207,774},{1186,810},{1148,837},{1148,868},{1245,873},{1282,835},{1270,876},{1287,897},{1382,896},{1397,823},{1365,779},{1370,750},{1405,695},{1406,605},{1344,553},{1321,504}},true,2);
 expose(body,{},{});P shoulder(1229,606);
 double tilt=-.23+.23*s(.15,2.28)+.014*sin(t*3.4)-.103*s(4.7,6.21);
 auto hand=[&](P p){return shoulder+rot(p-shoulder,tilt);};
 P city=hand({827,467});
 const Cel& arms=part("arms",{{1238,574},{1167,553},{1111,580},{1042,590},{1002,614},{852,695},{860,718},{921,720},{1007,723},{1126,698},{1198,659},{1250,627}},true,1.5);
 expose(arms,shoulder,shoulder,tilt);
 const Cel& head=part("face",{{1063,328},{1109,254},{1155,237},{1203,214},{1302,205},{1346,221},{1354,186},{1327,102},{1256,58},{1263,21},{1359,3},{1420,14},{1440,56},{1492,86},{1556,182},{1540,204},{1438,157},{1383,181},{1358,223},{1419,267},{1476,354},{1482,429},{1454,505},{1395,538},{1315,554},{1212,536},{1151,500},{1102,448},{1065,435}},true,2.2);
 expose(head,neck,neck,nod);
 auto h=[&](P p){return neck+rot(p-neck,nod);};
 double z=blink({.56,3.2,5.52});
 lens(h({1115,341}),39,83,.34+nod,z,-.65+1.05*s(2.1,2.48),.36-.95*s(2,2.5)+.89*s(4.1,4.4));
 lens(h({1232,416}),66,88,.39+nod,z,-.83+.7*s(1.9,2.46),.56-.98*s(2,2.48)+1.08*s(4.1,4.52));
 const Cel& ball=oval("world",{827,469},250,239,0,1.35);
 expose(part("hook",{{748,249},{777,210},{792,163},{825,160},{839,210},{898,244},{873,259}},true,1.5),shoulder,shoulder,tilt);
 expose(ball,shoulder,shoulder,tilt);
 expose(part("thumb",{{910,691},{975,665},{970,629},{996,626},{1047,651},{1030,715},{937,718}},true,1.45),shoulder,shoulder,tilt);
 glow(city,409,sun,.14+.071*cos(2.5*t));sparkle(hand({733,360}),10+6*hump(.6,2.66),sun,.81);
 for(int i=0;i<14;i++){P p=city+dir(i*T/14+t*.06)*(247-6*sin(i*T/7));sparkle(p,3.8,sun,.49*pow(clip(cos(t*2.5-i*2.3)),8));}
 // A cautious arc, a look, a retreat and a turn, cut on the held refusal.
 double r=s(.42,1.92),back=s(3.6,5.6),up=s(.41,1.12)-s(4.38,5.82);
 double turn=s(4.03,4.43);
 P eye(436+250*r-412*back,460-up*130-96*sin(3.1*t-.6)*up+38*back);
 eye.y+=13*beat(.38,.14)+14*beat(5.7,.14);
 double fold=1-s(.24,.79)+s(5.04,5.98);
 fly(eye,1.02-.32*r+.35*back,2.1*t+.31*sin(2.1*t)+.5,turn>.5,-.1+.29*up*sin(2.7*t)+.16*back,fold*.89);
 faintpetals(10,.51);
}
void light(){
 pic=emptyplate.clone();
 double close=blink({.84,3.09,5.31,5.77,7.65});
 double nod=.2-.24*s(.1,1.52)+.068*sin(2*t)-.15*beat(3.13,.4)+.20*s(4.52,5.95);
 double lift=.49*(1-s(.12,1.7))+.044*sin(t*2.6)-.1*beat(2.7,.51)+.51*s(4.08,6.55);
 P neck(382,563),shoulder(588,539),palm=shoulder+rot(P(790,424)-shoulder,lift);
 double swing=-.19*cos(t*5.72)*exp(-t*.6)+.15*beat(5.54,.81)*sin(5.9*t);
 P pivot(790,424),lamp=palm+rot(P(804,586)-pivot,swing);
 expose(part("base",{{279,523},{177,585},{211,643},{129,693},{160,733},{211,699},{230,720},{244,701},{320,736},{327,751},{281,749},{236,804},{229,862},{302,870},{380,858},{448,845},{413,788},{405,751},{492,699},{523,632},{502,515}},true,1.85),{},{});
 expose(part("fore",{{507,528},{597,513},{621,511},{691,448},{722,438},{777,398},{805,417},{806,442},{785,437},{739,457},{724,466},{669,535},{626,548},{579,562},{515,558}},true,1.6),shoulder,shoulder,lift);
 const Cel& bulb=part("bulb",{{767,444},{784,428},{815,434},{820,465},{812,486},{852,512},{845,525},{867,563},{862,613},{845,634},{852,652},{752,653},{756,636},{728,590},{744,528},{745,512},{787,487},{767,466}},true,1.45);
 expose(bulb,pivot,palm,swing);
 double strength=.73+.19*sin(t*7)+.08*sin(t*18)-.46*s(3.9,6.1);
 glow(lamp,240,sun,.31*strength);sparkle(lamp,19,sun,strength);
 auto h=[&](P p){return neck+rot(p-neck,nod);};
 expose(part("head",{{184,349},{222,288},{292,235},{359,213},{433,204},{421,179},{357,146},{274,167},{265,126},{281,74},{307,44},{359,20},{409,20},{419,55},{448,23},{500,42},{550,119},{534,139},{488,137},{448,179},{452,205},{505,211},{588,258},{615,250},{662,301},{677,382},{655,453},{627,475},{553,551},{471,572},{327,553},{255,552},{195,497},{177,428}},true,1.82),neck,neck,nod);
 double look=.7-.94*s(1.53,1.93)+1.02*s(3.23,3.53)-.58*s(5.7,6.08);
 lens(h({529,380}),85,107,-.18+nod,close,look,.54-1.14*s(2.1,2.48)+.88*s(3.16,3.53));
 glow(h({582,408}),42,sun,.48*strength*(1-close));
 double flight=s(.3,1.24)-s(2.19,3.72);
 P eye(1228-176*flight+70*s(3.36,4.66),483-153*flight+33*sin(t*4.4)*flight+6*beat(3.7,.23));
 double fold=1-s(.19,.79)+s(2.9,4.11);
 fly(eye,.682,t*2.29+.15*sin(t*4.3),true,-.06+.23*sin(t*2)*flight-.13*s(3.8,4.9),fold*(.86+.12*s(3.3,4.2)));
 glow({1278,381},228,Col(-140,-160,-176),.86*s(4.4,7.14));
 dust(41,223,74,885,671,sun,-14,21);faintpetals(11,.49,80);
}
void market(){
 pic=emptyplate.clone();
 double phase1=(t-.16)*T*1.53;
 P hip(993,723),floorpoint(140+t*372,854);
 P pos=floorpoint+P(0,-126-15*pow(cos(phase1),2)+10*beat(2.36,.15));
 double d=.056*sin(phase1)-.059-.15*beat(2.29,.23)+.116*beat(2.54,.16);
 auto h=[&](P x){return pos+rot(x-hip,d);};
 glow(floorpoint+P(22,-2),213,Col(-140,-182,-175),.84,.21);
 auto step=[&](int i){
 double q=phase(phase1/T+i*.5),stride=q<.5?1-4*q:2*ease((q-.5)*2)-1;
 P foot=floorpoint+P(-15+stride*63+(i==1?54:-54),-26-(q>.5?55*sin(T*(q-.5)):0));
 P p(i==1?1060:908,721);
 P peg=i==1?P(1091,800):P(897,797);
 const Cel& boot=i==1?part("right",{{1038,706},{1070,711},{1090,741},{1145,744},{1157,771},{1115,825},{1061,837},{1035,787}},true,1.5):part("left",{{897,717},{942,725},{927,768},{942,819},{904,825},{870,817},{852,779},{866,746}},true,1.5);
 double rotfoot=atan2(foot.y-h(p).y,foot.x-h(p).x)-atan2(peg.y-p.y,peg.x-p.x);
 expose(boot,peg,foot,rotfoot*.55,1.025);
 };
 step(1);step(0);
 expose(part("round",{{810,578},{822,529},{884,455},{934,425},{901,378},{856,382},{873,341},{919,322},{962,343},{929,370},{947,412},{1045,431},{1102,455},{1114,504},{1187,512},{1212,600},{1191,576},{1197,669},{1144,712},{1073,722},{1009,735},{929,735},{861,692},{825,643}},true,1.6),hip,pos,d);
 double z=blink({.94,2.36,3.61});
 lens(h({960,516}),42,42,d,z,.95-1.35*beat(2.28,.48),.88*beat(2.24,.29)-.35);
 lens(h({1068,482}),24,38,d-.69,z,.68-1.05*beat(2.27,.41),-.12);
 sparkle(h({957,427}),5,sun,.65+.27*sin(5*t));
 faintpetals(42,.8,96);glow({1172,210},182,sun,.32+.09*cos(t*1.36));
}


P D(double x,double y){return {x*2,y*2};}
Path twice(Path p){for(auto& q:p)q*=2;return p;}
const Col night(-255,-255,-255);
const Cel& take(string name,Path path,double feather=1.42,bool smooth=true,Mat source=Mat()){
 return part(name,twice(path),smooth,feather,source);
}
void erase(string name,Path path,double f=3.8){expose(take(name,path,f,true,emptyplate),{},{});}
void glare(P p,double k,Col c=sun,double r=120){
 glow(p,r*2.65,c,k*.25);glow(p,r,c,k*.8);glow(p,r*.39,milk,k*.7);
 glow(p,r*2.6,c,k*.39,.05);sparkle(p,r*.17,c,k);
}
void glass(P q,double x,double y,double ang,double z,double gaze=0,double elev=0){
 lens(q,2*x,2*y,ang,z,gaze,elev);
}
void wheelface(P p,double r,double a){
 expose(oval("gear"+to_string(p.x),p,r,r,0,1.23),p,p,a);
}
void rain(double level=1,double dx=-.34){
 for(int i=0;i<1040;i++){double f=noise(903+i),speed=.88+f*1.46;
 double y=phase(noise(270+i)+speed*t);
 P q(1780*phase(noise(891+i)+y*dx*.58)-40,y*1060-60);
 P r=q+P(dx,1)*(17+61*f*f);
 brush(q,r,.87+f*f*.93,Col(247,220,201),level*(.063+.18*f));
 }
}
void fallout(P start,double t0,Col c=sun,double count=64,double amount=1,double speed=380){
 for(int i=0;i<count;i++){
 double age=t-t0-.27*noise(i+20);if(age<0||age>1.9)continue;
 P v=dir(T*noise(i+180))*(speed*(.12+.91*noise(i+309)));
 P q=start+v*age+P(0,430*age*age);
 double r=1.2+2*noise(i);double k=amount*pow(clip(1-age/(.25+1.65*noise(i+505))),2);
 brush(q,q+(v+P(0,860*age))*.026,r,c,k);glow(q,2.3*r,c,.4*k);
 }}
void meteor(Path path,double start,double end,double r=.85,Col c=milk){
 double q=(t-start)/(end-start);if(q<0||q>1.32)return;
 trail(twice(path),q,q-.31,c,r*2.8,.96);
}
void stars(int count,double x=0,double y=0,double w=W,double h=H,double lum=1){
 for(int i=1;i<=count;i++){
 double k=pow(clip(.53+.46*cos(t*(1.74+noise(i)*2)+i*31)),4);
 sparkle({x+w*noise(i*77),y+h*noise(i*13)},.9+4.3*noise(i+71),i%3?milk:lilac,k*.82*lum);
 }}
void underlight(P a,P b,double brightness,double r=1){
 ray(a,b,brightness,sun,1.21*r);
 for(int j=-5;j<=5;j++)ray(a,b+P(j*1.6,j*3.)*r,.042*brightness,sun,2.36*r);
 glare(b,brightness,sun,59*r);
}
void countLights(){
 // Restore the arc of the observatory. His legs swing in counterpoint to the count.
 pic=emptyplate.clone();
 stars(37,553,3,932,262);
 water(910,546,23,121);water(1403,191,16,213);water(681,447,26,142);
 meteor({{607,5},{555,37},{517,56}},.38,1.21,.7);
 Path winding=twice({{837,340},{809,329},{726,306},{694,281},{701,267},{737,254}});
 for(int j=0;j<11;j++)sparkle(curve(winding,phase(t*.153-.009*j)),(j==0?7:3.4),sun,.71);
 for(int j=0;j<79;j++){
 double time=.9+noise(j+23)*5.4;
 P p(653+930*noise(j+151),51+530*noise(j*3));if(p.x>1036&&p.x<1250&&p.y>194&&p.y<400)continue;
 glow(p,16,sun,s(time,time+.2)*.38);sparkle(p,4+noise(j)*4,sun,beat(time+.27,.48));}
 for(int j=0;j<2;j++){
 P peg=D(j?217:235,j?308:312);
 const Cel& foot=j?take("left",{{200,308},{212,294},{227,307},{232,338},{246,348},{249,363},{212,371},{209,331}}):take("right",{{223,302},{241,301},{247,343},{262,359},{247,366},{227,361}});
 double swing=(j?1:-1)*(.315*sin(t*4.04+.2*j)+.05*sin(7*t))*(1-.87*s(6.81,8.22));
 expose(foot,peg,peg,swing);}
 auto& body=take("core",{{111,219},{86,256},{84,302},{109,313},{176,316},{203,314},{224,316},{227,298},{199,292},{188,264},{179,229}});
 expose(body,{},{});
 auto& board=take("rail",{{244,177},{270,173},{288,163},{310,171},{337,179},{328,218},{306,305},{295,317},{237,310},{204,302},{231,228},{234,201}},1.4,false);
 expose(board,{},{});
 // One painted sun separates from a row, slides to the other stop, rings.
 auto slide=[&](int j,double x,double y,double x1,double y1,double time,double r){
 P a=D(x,y),b=D(x1,y1); double f=s(time,time+.65)-.045*beat(time+.755,.058);
 P p=at(a,b,f);string key="bead"+to_string(j);
 erase(key+"b",{{x-r,y-10},{x+r,y-10},{x+r,y+10},{x-r,y+10}},3);
 ray(a+P(-r*2,-1),a+P(r*2,1),.67,sun,1.45);
 expose(oval(key,a,r*2,r*2,0,1.1),a,p,f*2.1);
 glare(p,.83*beat(time+.645,.25),sun,46);
 };
 slide(1,274,206,315,207,1.53,8.1);slide(2,271,226,310,227,3.04,7.3);slide(3,288,246,238,244,4.41,7.5);slide(4,269,266,234,265,5.5,7.7);
 P shoulder=D(186,259);double b=.046*sin(3.1*t)-.27*beat(1.61,.3)+.28*beat(4.66,.5)+.53*s(5.5,6.44)-.28*s(7.06,7.89);
 expose(take("arm",{{173,258},{185,249},{214,263},{231,235},{251,227},{259,241},{236,256},{219,279},{185,270}}),shoulder,shoulder,b);
 P neck=D(144,236);double a=.03+.07*cos(t*4.17)+.105*beat(5.77,.54)-.24*s(6.37,7.46)+.139*s(8.18,9.01);
 expose(take("head",{{85,214},{80,186},{94,163},{134,150},{137,135},{115,111},{82,109},{91,87},{124,65},{154,63},{166,68},{181,67},{203,87},{207,115},{193,120},{160,119},{146,148},{177,142},{195,146},{212,142},{228,161},{234,194},{223,223},{208,221},{186,242},{161,241},{108,235}}),neck,neck,a);
 P q=neck+rot(D(218,182)-neck,a);glass(q,10.7,31,-.32+a,blink({1.39,3.48,5.6,6.73,8.9}),.9,.62-1.26*s(6.44,7.4));
 glow(D(580,151),143,lilac,.33*beat(8.71,.71));
 dust(43,52,0,689,772,sun,10,26,3);
 if(t<.74)pic.convertTo(pic,-1,.05+.95*s(0,.74));
}
void fall(){
 pic=emptyplate.clone();
 expose(take("hold",{{58,198},{102,157},{145,129},{148,175},{123,203},{79,205}}),{},{});
 P pivot=D(275,189);double angle=.18-.34*beat(1.31,.46)+.36*s(1.59,2.69)-.087*sin(t*6)*beat(1.62,.76);
 expose(take("fingers",{{262,186},{283,184},{313,213},{329,228},{369,240},{367,249},{341,243},{364,262},{358,269},{326,242},{311,269},{304,263},{309,231},{286,211},{265,201}},1.5),pivot,pivot,angle);
 P peg=D(379,352);
 double f=max(t-1.15,0.);double snap=beat(.55,.12)+.62*beat(.87,.12);
 P tips=pivot+rot(D(354,252)-pivot,angle);
 P target=tips+P(55,96)+P(92*f,81*f+107*f*f)+P(14*sin(t*3.6),-16*beat(.68,.32));
 double phi=-.52+f*1.77+.25*sin(4*t);
 expose(take("key",{{342,344},{349,323},{383,313},{406,328},{400,343},{412,358},{440,392},{450,388},{461,402},{443,421},{426,409},{418,385},{396,366},{375,368},{371,354}}),peg,target,phi,1-.114*f);
 glare(target+rot(P(-22,-42),phi),.8*beat(1.54,.72),sun,57);
 glass(D(241,161),36,23,-.58,blink({.69,1.03,3.06}),.44,.96);
 glass(D(303,161),26,13,-.75,blink({.69,1.03,3.06}),.44,.96);
 rain(1.07);glow(D(715,114),680,sky,.82*snap);glow(D(378,172),1501,sky,.21*snap);
 faintpetals(32,.9,193);water(205,409,22,465);
}


void bridge(){
 pic=emptyplate.clone();
 water(1236,116,28,100);water(341,493,34,120);water(204,271,26,146);water(1540,124,22,94);
 double nose=871-105*t-13*t*t;
 auto rail=[](double x){return 894-.155*x-.000119*pow(max(0.,x-595),2)-.000379*pow(max(0.,x-1040),2)-.000652*pow(max(0.,x-1210),2);};
 auto engine=take("train",{{325,390},{334,379},{340,359},{353,352},{391,348},{400,341},{422,344},{438,349},{438,373},{391,382},{358,391},{329,393}},1.1);
 auto coach=take("car",{{439,348},{447,342},{495,332},{505,334},{508,357},{441,371}},.9,false);
 double x=nose;
 for(int j=0;j<4;j++){
 double f=1.034-(x-752)*.00042;
 double a=atan((rail(x+10)-rail(x-10))/20)+.2;
 P on(x,rail(x)+1+17*ease((x-920)/350));P c=j?P(948,730):P(766,772);
 glow(on,114*f,night,.73,.14);
 expose(j?coach:engine,c,on,a,f);
 if(j==0){
 P p=on+rot((P(677,739)-c)*f,a);
 glare(p,.82,sun,89*f);
 for(int k=-6;k<=6;k++) ray(p,p+rot(P(-153.+abs(k)*6,32.+k*4.)*f,a),.042,sun,3.8);
 for(int i=0;i<27;i++){
 double g=phase(t*1.53+noise(i));
 P r=on+rot(P(-49+g*153,-75-g*68+7*cos(g*4+.1*i))*f,a);
 glow(r,(13+g*49)*f,milk,.069*sin(g*pi));}
 }
 x+=(j?140:181)*f*cos(a-.2);
 }
 faintpetals(44,.78,141);
 for(int j=0;j<64;j++){
 double q=phase(noise(j+104)+t*(.21+noise(j+19)*.12));P p(727+289*noise(j)+131*q+22*cos(j+5*q),329+349*q);
 brush(p,p+dir(5*t+j)*5,3,lilac,sin(pi*q)*.56);}
 glow({345,56},372,sun,.38+.12*cos(t*1.31));
}
void refusal(){
 pic=emptyplate.clone();
 // Close on her flower. She pulls it in, holds and lifts off.
 P pivot(273,737),hinge(295,604);
 double c=-.02-.127*beat(.87,.28)+.091*beat(1.46,.42)-.068*beat(2.05,.21);
 double q=s(2.08,3.41);
 P shift(-702*q,-364*q);
 P dest=pivot+shift;
 double a=c+.19*beat(.66,.37)-.32*beat(1.43,.39)+.19*beat(1.85,.36)+.48*sin(12*t)*s(2.08,2.46);
 expose(part("fuselage",{{89,386},{123,266},{215,283},{278,414},{283,555},{310,617},{396,776},{304,751},{233,751},{187,740},{226,672},{200,513}}),pivot,dest,c);
 expose(part("flower",{{150,659},{156,607},{191,591},{172,565},{185,533},{236,542},{258,580},{284,642},{248,645},{224,685},{205,656}},true,1.5),{279,641},dest+rot(P(279,641)-pivot,c),c-.35*beat(1.1,.35)+.18*q);
 expose(part("wing",{{279,603},{295,412},{340,238},{374,152},{401,124},{430,144},{431,187},{451,181},{465,218},{460,288},{469,340},{484,387},{479,460},{460,531},{488,570},{490,614},{515,681},{517,752},{562,798},{416,778},{341,720}},true,2.1),hinge,dest+rot(hinge-pivot,c),a);
 sparkle(dest+rot(P(229,492)-pivot,c),6.1,lilac,.88);
 glare({1227,476},.56-.53*s(.31,2.93),sun,105);glow({1304,575},576,night,.59*s(.9,3.03));
 dust(30,105,465,1464,292,lilac,21,45,4);
}
void three(){
 pic=emptyplate.clone();auto& one=take("near",{{161,222},{177,183},{206,152},{233,199},{215,260},{196,284},{173,257}});
 auto& two=take("mid",{{242,251},{251,221},{281,177},{317,223},{318,263},{292,325},{259,304}});
 auto& three=take("far",{{311,204},{312,184},{337,142},{365,178},{377,222},{361,272},{330,253},{319,226}});
 auto tap=[&](const Cel& c,P top,P b,double start,double size){
 double d=max(0.,t-start); double q=.034*sin(2.45*t+size*74)+.152*sin(d*7.1)*exp(-d*.84);
 P center=top+rot(b-top,q);P anchor=top+rot(P(0,54),q);
 brush(top,anchor,1.4,milk,.58);
 expose(c,top,top,q);
 glare(center+P(0,53),.83*beat(start+.18,.28),lilac,118);
 sparkle(center-P(41,18),9,milk,.8*beat(start+.24,.22));
 };
 tap(three,D(333,118),D(343,207),2.49,.95);
 tap(one,D(206,115),D(197,218),.59,1.04);
 tap(two,D(278,156),D(282,254),1.51,1.12);
 expose(take("feel",{{309,229},{356,188},{397,173},{390,169},{345,190},{311,219}},1.6),{},{});
 dust(39,239,251,613,435,sun,6,13);glow(D(611,272),229,sun,.28+.2*cos(3*t));
 sparkle(D(529,243),6,lilac,.6+.32*cos(4.3*t));
}
void passengers(){
 pic=emptyplate.clone();double z=blink({.47,1.78,2.12});
 double a=.75*cos(3*t);
 glass(D(278,228),101,112,.34,z,a,-.9);glass(D(535,302),91,105,-.5,z,a,-.8);
 for(int k=0;k<3;k++){
 double end=.77+k*.665;double q=s(end-1.26,end);
 P p=k==0?D(238,81):(k==1?D(581,151):D(648,200));
 P src=k==0?D(-80,145):(k==1?D(722,-60):D(887,131));
 P x=at(src,p,q)+P(6*sin(6*t+k),-(116+k*17)*sin(pi*q)+7*beat(end,.094));
 fly(x,.54-.034*k,3.66*t+.39*k,k!=0,.18*cos(2*t+k),s(end-.22,end+.21)*.83);
 sparkle(x+P(0,22),11.2,sun,beat(end,.076));
 }
 faintpetals(22,.59,82);
}
void assent(){
 // A bow from the tree and Pip answers with a single blink.
 double z=blink({.82,2.18});glass(D(368,207),23,30,.43,z,-.66,-.7);
 glass(D(440,237),30,32,.39,z,-.99,-.32);
 P peg=D(285,205);double angle=.109*sin(4*t)*s(.12,.42)*s(2.59,1.4);
 expose(take("wing",{{201,265},{225,236},{187,238},{230,215},{212,188},{240,191},{219,163},{221,134},{209,90},{265,132},{289,202},{269,223}},3.1),peg,peg,angle);
 Path r=twice({{300,213},{380,131},{531,100},{622,75},{760,32}});
 trail(r,s(.27,2.8),s(.86,3.11),sun,3.8,.79);
 glow(D(293,209),110,sun,.54*beat(.64,.29));
 faintpetals(29,.83);dust(51,442,189,480,328);
}


void crossingLine(){
 water(1482,307,32,205);water(207,421,36,172);water(1552,407,26,102);water(1134,531,22,108);
 for(double x:{0.,1.}){
 Path p=twice({{326+174*x,310},{394+126*x,243},{468+79*x,187},{580+x*19,112}});
 double step=s(.36,.91);P start=p.front(),end=curve(p,.53*step);
 ray(start,end,.76*s(.2,.52)*(1-s(2.38,3.12)),sun,1.4);
 glare(end,s(.27,.74)*(1-s(2.11,3.39)),sun,48);
 }
 fallout(D(418,216),1.19,sun,78,.98,138);
 glow(D(440,178),377,night,s(1.39,3.61)*.38);
 faintpetals(52,.88,157);
 fly(D(481-s(.64,4.86)*177+21*sin(t*3),151-39*cos(2.2*t)+36*u),.118+.092*u,t*3.46,true,.26*sin(t*3));
}
void proposal(){
 pic=emptyplate.clone();
 P hub(818,296),foot(817,655);
 double a=-2.19+2.4*s(0,3.45)-.26*s(3.07,4.68)+.042*t;
 double mag=.024+.946*s(.16,3.12);P q=at(foot,hub,s(.06,2.45))+P(0,12*cos(t*2.3)+23);
 dust(72,391,97,789,552,lilac,13,54);
 for(int j=0;j<2;j++){
 Path arch;
 for(int i=0;i<=84;i++){double ang=T*i/84;arch.push_back(q+rot(P(361*cos(ang),181*sin(ang))*mag,1.25*sin(.69*t+j*2)));}
 for(int i=1;i<=84;i++)brush(arch[i-1],arch[i],2.84,sun,.75);
 for(int i=0;i<5;i++)sparkle(curve(arch,phase(t*.26+i*.2)),5.8,milk,.92);
 }
 Path tips={{798,18},{1044,112},{1152,307},{1078,526},{816,633},{520,520},{398,276},{526,75}};
 vector<Path> leaves={{{798,12},{746,87},{762,191},{809,228},{852,189},{860,102}},{{1045,111},{923,136},{854,209},{907,264},{985,215}},{{1154,308},{1045,266},{923,270},{931,336},{1003,351}},{{1077,524},{1005,414},{914,356},{869,408},{935,472}},{{817,631},{866,503},{854,408},{758,404},{753,504}},{{520,520},{673,457},{750,395},{682,340},{584,414}},{{398,278},{532,322},{673,337},{724,274},{573,238}},{{523,75},{581,179},{703,243},{751,194},{675,133}}};
 for(int i=0;i<8;i++){
 double f=s(.06+.17*i,1.8+.17*i);double angle=a-.95*(1-f);
 expose(part("l"+to_string(i),leaves[i],true,1.35),hub,q,angle,mag*(.25+.75*f),f);
 sparkle(q+rot(tips[i]-hub,angle)*mag,10,milk,.74*f*beat(2.13+i*.21,.57));
 }
 expose(oval("center",hub,130,109),hub,q,a,mag);
 glare(q,.68+.22*sin(t*4.2),sky,124);
 glare(foot,beat(1.37,.83),sun,217);
 double z=blink({.77,2.65,4.71});
 glass(D(721,325),15,14,-.5,z,-1,-.85);glass(D(694,314),8,14,.72,z,-.73,-1);
}
void eight(){
 P q=D(419,156);
 // Eight successive needles lock to the star. Counter-rotating orbital lights.
 double a=-1.58+1.58*s(.25,4.02)+.037*sin(3*t)*s(4.11,2.32);
 expose(oval("inner",q,189,188,0,4.),q,q,a);
 for(int j=0;j<8;j++){
 double when=.22+j*.474;
 P p=q+dir(T*j/8-pi/2+a)*196;
 glare(p,beat(when,.27),sun,92);sparkle(p,8,sun,s(when,when+.27));
 if(t>when && t<when+.7)ray(q,at(q,p,s(when,when+.56)),.65*beat(when+.37,.28),milk,1.08);
 }
 for(int i=0;i<3;i++){
 Path v;
 for(int j=0;j<=76;j++){double b=T*(j/76.+.24*t+.33*i);v.push_back(q+rot(P(326*cos(b),83*sin(b)),.39*sin(.8*t+i*3)));}
 for(int j=1;j<=76;j++) brush(v[j-1],v[j],1+j*.043,lilac,j*.0069);
 sparkle(v.back(),10,sun,1.23);
 }
 for(double x:{312.,537.}){
 P lock=D(x,395);wheelface(lock,39,(x<400?1:-1)*1.55*s(4.06,6.22));
 glare(lock,beat(5.88,.69),lilac,76);}
 glare(q,.38+.36*sin(t*3.2),lilac,135);dust(106,308,76,1100,659,sun,6,42);
}
void bearing(){
 pic=emptyplate.clone();
 P peg(553,695);
 double a=.391*cos(3.08*t)*exp(-.63*t)-.194*beat(2.98,.64)+.132*beat(4.56,.54)+.047*cos(6.1*t)*exp(-.7*max(0.,t-4.73));
 auto& needle=part("hand",{{89,902},{229,813},{347,744},{463,708},{503,675},{574,624},{688,571},{1074,427},{827,574},{599,702},{496,734},{101,915}},false,1.25);
 expose(needle,peg,peg,a);
 expose(oval("hub",peg,70,58),peg,peg);
 P tip=peg+rot(P(1069,431)-peg,a);glare(tip,.42+.21*cos(4*t),sun,52);
 glare({557,670},.72*beat(4.56,.31),sun,79);
 water(1461,305,59,195);water(1586,403,52,123);
 Path route={{375,367},{530,351},{814,311},{1035,286},{1194,267}};
 trail(route,s(4.71,6.82),s(5.19,7.32),sun,6.2,.92);
 faintpetals(37,.73,96);
}
void delegate(){
 pic=emptyplate.clone();
 P pivot=D(268,119);double v=s(1.31,3.81);P q=pivot+P(-510*v,-213*v);
 double f=s(.59,1.61)-.09*beat(1.86,.18);
 auto& arm=take("fore",{{-30,-65},{62,-38},{150,13},{179,9},{189,27},{237,36},{268,59},{300,78},{297,136},{277,148},{241,170},{184,149},{154,166},{46,128},{-30,104}},1.45,false);
 expose(arm,pivot,q);
 expose(take("claw1",{{263,106},{281,87},{332,74},{357,67},{394,86},{425,132},{422,180},{405,146},{372,121},{340,109},{294,117}},1.45),pivot,q,-f*.359);
 expose(take("claw2",{{268,127},{305,151},{323,155},{340,184},{368,207},{403,216},{376,225},{322,213},{276,182},{266,162}},1.4),pivot,q,f*.241);
 expose(oval("pin",pivot,42,42),pivot,q,-1.74*f);
 double z=blink({.28,1.59,3.08});
 glass(D(584,239),15,31,.62,z,-1,.2-s(1.08,1.48));glass(D(640,263),29,37,.69,z,-.91,.31-s(1.08,1.48));
 glare(D(414,192),.86*beat(1.63,.52),Col(147,77,255),134);
 fallout(D(417,192),1.22,sun,42,.83,195);
 dust(59,293,85,1210,629,sun,-21,15);
}
void timeglass(){
 double q=t*.33;
 wheelface(D(563,178),24,q);wheelface(D(751,217),28,-q);
 for(int i=0;i<146;i++){
 double v=phase(noise(i)+t*1.39);
 P p=D(655.8+(noise(i+168)-.52)*(1.35+9*v*v),156+v*v*84);
 brush(p,p+P(0,2+v*v*6),noise(i)*1.65+.5,sun,.71);
 }
 for(int i=0;i<74;i++){
 double v=phase(noise(i*3)+t*(1.21+noise(i)));
 P p=D(656+(i%2?-1:1)*35*v,241-12*sin(v*pi)+15*v);
 glow(p,1+2*noise(i),sun,.8*sin(pi*v));}
 Path route=twice({{432,207},{387,229},{505,265},{506,289},{410,312},{434,335},{309,375},{234,374},{106,396},{55,416},{199,460}});
 trail(route,s(.11,5.87),s(1.48,6.27),sun,6.5,.76);
 glare(D(239,257),beat(2.81,.42),sun,58);
 dust(42,192,107,1204,695,milk,7,21,3.5);
}
void arcReflection(P ctr,P r,double start,double stop,double k){
 double q=s(start,stop);if(q==0||q==1)return;
 for(int j=-7;j<=7;j++){
 double x=-1+q*2+.015*j;if(abs(x)>1)continue;
 double a=sin(q*pi)*k*(1-abs(j)*.105);
 double m=r.y*sqrt(1-x*x);
 P p=ctr+P(x*r.x,0);
 ray(p+P(m*.32,-m),p+P(-m*.32,m),.08*a,milk,1.47);
 }
 sparkle(ctr+P((q-.5)*r.x*2,r.y*(.5-q)*.62),13,sun,k*.75);
}
void loan(){
 double x=.23+.66*sin(2.1*t);double a=blink({.82,3.95}),b=blink({1.58,4.36});
 glass(D(232,256),23,36,.52,a,.98-x,1-x);glass(D(287,219),11,27,.22,a,.99-x,1-x);
 glass(D(484,173),29,51,-.46,b,-.66,.84-x);glass(D(600,215),46,50,-.61,b,-.93,.84-x);
 Path ring;
 for(int i=0;i<=93;i++)ring.push_back(D(404+116*cos(T*i/93.),296+90*sin(T*i/93.)));
 trail(ring,u*1.26,u*1.26-.25,sun,6,.68);
 arcReflection(D(404,296),D(103,74),.61,4.09,.89);
 fly(D(355+95*s(.34,4.63),271-34*sin(3.14*u)+14*sin(t*4)),.108,3.88*t,false,.22*sin(4*t));
 glare(D(325,291),.47+.25*sin(t*2.44),sun,121);
 dust(38,553,295,556,464,sun,-16,31);
}
void chain(){
 double l=blink({1.02,2.84,5.63,8.02}),r=blink({1.81,4.71,6.33});
 double y=.88*sin(t*1.64);
 glass(D(183,208),37,51,.69,l,.66,y);glass(D(268,173),19,43,.24,l,.86,y);
 glass(D(595,193),19,40,-.32,r,-.76,-y);glass(D(685,222),37,47,-.69,r,-.9,-y);
 Path cable=twice({{268,277},{277,316},{302,376},{351,420},{406,440},{460,430},{495,399},{513,358}});
 for(int i=0;i<4;i++){
 double p=phase(.285*t+.25*i);
 trail(cable,p,p-.14,sun,4.2,.81);}
 arcReflection(D(402,209),D(57,53),.12,2.4,.91);
 arcReflection(D(402,209),D(57,53),5.66,7.65,.88);
 for(int i=0;i<86;i++){double f=phase(noise(i+66)+(.11+.57*noise(i))*t);P p(711+420*noise(i+96),300*f);
 brush(p,p+P(0,9+41*noise(i+72)),1.6,sky,.31*sin(pi*f));}
 meteor({{453,149},{427,179},{385,214},{358,244}},3.48,4.55,1.54,sun);
 glare(D(511,356),beat(4.08,.33),sun,90);glare(D(271,285),beat(7.45,.32),sun,65);
}
void home(){
 double a=blink({.34,2.51}),b=blink({1.25,3.61});
 glass(D(274,219),33,35,-.29,a,.69,.1+.72*sin(2*t));
 glass(D(337,185),17,30,-.54,a,.85,.7);glass(D(516,187),20,34,.46,b,-.78,.21+.78*cos(3*t));glass(D(588,212),31,36,.55,b,-.68,.81);
 arcReflection(D(404,272),D(46,43),.66,2.45,.91);
 fly(D(-60+247*t,268-36*t-35*sin(3*t)),.162,t*3.04,false,.29*cos(3*t));
 faintpetals(95,.96,132);
 glare(D(429,297),beat(1.21,.4),sun,94);
}


void optics(){
 if(shot==28){
 double z=blink({1.24,2.09,4.66});
 glass(D(176,215),36,37,-.41,z,1,.72*cos(t*2));glass(D(241,194),17,31,-.39,z,.88,.6*cos(t*2));
 double a=.51+.22*cos(3.7*t),q=s(.02,.83)-s(1.05,1.99)+s(2.52,3.38)-s(3.55,4.34);
 underlight(D(310,132),D(694,302),q*.79,1.56);
 glare(D(313,136),a,sun,121);
 for(double x:{.83,3.32})fallout(D(692,303),x,sun,47,.81,126);
 arcReflection(D(324,135),D(28,62),2.02,3.36,.95);
 water(907,589,73,161);water(1184,652,15,166);
 dust(60,557,192,846,464,milk,31,18);
 }else{
 P wheel=D(407,250);double a=s(.43,2.03)*1.3-s(2.18,3.11)*.82+s(4.01,5.34)*1.3;
 expose(oval("turn",wheel,33,52,.17),wheel,wheel,a);
 P stop=D(326,393);double k=.39+.31*cos(3*t)+.37*beat(4.91,.86);
 underlight(D(251,233),stop,.65*k,1.06);
 double z=blink({1.23,3.17,5.25,5.7});
 glass(D(539,172),35,39,.24,z,-.82,.67+.22*sin(2.42*t));glass(D(644,208),43,38,-.12,z,-.91,.74);
 for(int j=0;j<3;j++){
 double q=t*.44-.91*j;P p=D(326+102*sin(q*4),259+104*cos(3*q));
 Path r;for(int i=0;i<=46;i++){
 double m=T*i/46.;r.push_back(D(326+104*sin(m+.25*j)*cos(m+j*.53),390-23*cos(m)));}
 trail(r,q,q-.56,j==1?lilac:sun,3.6,.83);}
 fallout(stop,4.45,sun,49,.94,156);arcReflection(D(210,181),D(84,45),.41,2.33,.81);
 dust(51,167,198,519,516,sun,-17,29);
 }}
void experiment(){
 pic=emptyplate.clone();
 auto& hand=take("pick",{{558,189},{518,159},{487,148},{459,185},{469,213},{492,221},{511,201},{548,220}},1.27);
 auto& pins=take("tweeze",{{490,187},{494,206},{520,247},{507,216},{526,247},{506,193}},1.2,false);
 auto& toy=take("toy",{{498,262},{501,252},{506,241},{514,247},{546,245},{549,250},{587,254},{587,273},{522,269},{501,266}},.95,false);
 P pivot=D(551,203),grip=D(520,246);
 double theta=.86*(1-s(.45,2.54))+.035*beat(2.64,.12)+.614*s(3.36,4.86)-.18*s(6.7,8.91);
 double pickup=.86*(1-s(.45,2.54))+.035*beat(2.64,.12);
 P pos=pivot+rot(grip-pivot,pickup)+D(-65*s(3.72,5.59)+81*s(5.97,7.73),2-3*s(3.72,5.59)+4*s(5.97,7.73));
 expose(toy,grip,pos,pickup*.11);glare(pos+D(-14,5),.45+.26*cos(3*t),sun,36);
 expose(pins,pivot,pivot,theta);expose(hand,pivot,pivot,theta);
 expose(take("rim",{{545,185},{574,170},{606,214},{589,241},{560,224}}),{},{});
 double z=blink({1.64,3.58,6.84,8.16,9.93});
 double gaze=-.71+.49*sin(1.54*t)-.46*s(6.81,7.52);
 glass(D(584,188),25,37,-.29,z,gaze,.82);glass(D(682,207),38,35,0,z,gaze,.72);
 trail(twice({{594,277},{473,270},{370,261},{314,233},{253,261},{206,234},{152,267},{99,285}}),s(6.46,9.08),s(7.81,10.26),lilac,5.1,.83);
 glare(D(99,283),.74*beat(9.22,.57),Col(114,86,255),99);
 wheelface(D(410,128),69,.24*t);dust(81,81,162,1209,518,sun,11,21,2.72);
}
void stormlight(){
 bool success=shot==15;
 P far=D(736,121),near=D(183,78);
 if(!success){
 static Mat lamp=board(15);
 expose(take("lit",{{685,92},{732,42},{783,76},{780,150},{726,167},{687,147}},8,true,lamp),{},{},0,1,1-s(3.49,4.02));
 double z=blink({.66,2.07,3.62,4.21});
 glass(D(264,281),8,17,.28,z,.79,-.72);glass(D(300,298),18,19,-.43,z,.63,-.67);
 glare(far,(.67+.16*sin(t*12))*(1-s(3.52,3.99)),sun,231);
 fallout(far,3.63,sun,69,.95,141);
 }else{
 static Mat failed=board(14);
 expose(take("dark",{{684,87},{735,42},{786,79},{779,153},{726,177},{673,149}},11,true,failed),{},{},0,1,1-s(.64,.98));
 double z=blink({.24,2.66});glass(D(326,273),17,21,-.46,z,.83,-.87);
 glare(far,.79*beat(.99,.34)+.21*s(.97,1.28),sun,237);
 }
 glare(near,.32+.13*sin(t*5.43),sun,238);
 double at=success?.42:1.14;
 trail(twice({{185,88},{199,156},{214,288},{214,371},{432,381},{673,326},{736,221},{736,125}}),s(at-.3,at+.9),s(at+.4,at+1.71),sun,4.23,.74);
 rain(.74,-.21);
 for(int j=0;j<148;j++){double q=phase(noise(j+711)+t*2.94); P r(1670*noise(j+45),745+183*noise(j+191));glow(r,2+24*q,sky,(1-q)*.29,.11);}
}
void inspection(){
 pic=emptyplate.clone();
 auto& loco=take("driver",{{414,305},{417,273},{426,257},{426,235},{439,233},{439,256},{459,255},{466,245},{509,248},{515,295},{495,304},{440,309}},1.32,false);
 auto& cars=take("car",{{506,257},{542,255},{569,257},{656,267},{659,293},{518,301}},1.23,false);
 double x=329-414*s(.37,3.53);double a=.94-.00048*x;
 P p(921+x,607-.08*x+.00017*x*x);
 expose(cars,{1023,598},p+P(99,-9)*a,0,a);
 expose(loco,{921,607},p,.00023*x,a);
 glare(p+P(-64,-61)*a,.61+.18*cos(t*3),lilac,49);
 expose(oval("loupe",D(361,296),104,89,-.63),{},{});
 arcReflection(D(361,296),D(43,35),2.77,4.31,.99);
 double z=blink({.54,3.55});glass(D(214,221),44,52,.72,z,.89-s(.7,3.48),.73);glass(D(321,233),31,43,.57,z,.86-s(.73,3.51),.53);
 for(int i=0;i<39;i++){double q=phase(noise(i)+t*.53);P b(811+216*noise(i+145),413*q);brush(b,b+P(0,-32),2,sky,.22*sin(pi*q));}
}
void exchange(){
 pic=emptyplate.clone();P left(652,469),right(1117,491),peg(865,406);
 double a=-.278*(1-s(.62,3.04))+.524*s(3.55,5.4)+.038*sin(3*t);
 double b=-.43*(1-s(1.27,3.49))+.318*s(4.06,5.68)+.033*sin(3.1*t);
 P hand=right+rot(P(925,464)-right,b);P fingers=left+rot(peg-left,a);
 P key=at(fingers,hand+P(0,-48),s(3.11,3.73));
 expose(part("offer",{{633,452},{717,451},{779,414},{819,401},{856,403},{841,434},{797,449},{722,485},{657,491}},true,1.49),left,left,a);
 P r=(hand-key);expose(part("key",{{858,472},{861,409},{826,385},{846,356},{874,350},{907,379},{872,405},{872,444},{884,462}}),peg,key,.15*sin(4.91*t)-.34*s(3.11,3.89));
 expose(part("receive",{{1133,504},{1087,517},{1041,532},{975,506},{940,496},{905,490},{890,461},{921,469},{948,468},{914,442},{951,445},{982,466},{1052,480},{1109,470}},true,1.14),right,right,b);
 glare(key,beat(3.61,.4),sun,68);
 for(auto q:Path{{436,589},{532,637},{599,665}})wheelface(q,q.x<444?45:q.x<574?21:17,.39*sin(t*1.41+q.y)+.61*s(4.24,5.46));
 double m=blink({.86,2.33,5.04,6.81}),j=blink({1.82,3.03,4.76,6.44});
 glass(D(326,176),23,26,-.42,m,.8,.6*cos(t*1.46));glass(D(373,161),9,22,-.24,m,.8,.56*cos(t*1.4));
 glass(D(515,175),10,24,.12,j,-.81,.72*cos(t*1.41));glass(D(558,191),22,26,.21,j,-.76,.76*cos(t*1.41));
 rain(.49,-.187);
}
void tempest(){
 pic=emptyplate.clone();
 // Increasing exposure sizes on the bend. Every car has an axle point on the track.
 Path track={{648,309},{852,325},{1067,374},{1139,450},{1153,536},{1246,651},{1438,751},{1675,875},{2071,1060}};
 double pos=.437+.441*pow(u,1.43);
 auto& loco=part("engine",{{1169,322},{1204,281},{1312,271},{1418,311},{1460,359},{1509,414},{1531,502},{1547,663},{1497,730},{1412,720},{1293,679},{1210,573},{1167,470}},true,2.);
 auto& car=part("coach",{{1047,277},{1149,268},{1200,298},{1194,549},{1138,456},{1095,395},{1061,362}},false,1.08);
 auto& side=part("side",{{826,271},{905,269},{910,328},{826,322}},false,1.02);
 auto& bend=part("back",{{971,270},{1076,270},{1070,377},{972,346}},false,1.26);
 for(int j=18;j>=1;j--){
 double q=pos-.108-(j-1)*.078; if(q<.007)continue;P p=curve(track,q);
 if(q<.225)expose(side,{865,325},p,.027,1.61);
 else if(q<.369)expose(bend,{1029,351},p,.27,1.32+.14*q);
 else expose(car,{1143,461},p,-.41*ease((q-.47)*4),.85+1.74*(q-.36));
 }
 P here=curve(track,pos);
 double scale=.413+1.23*(pos-.29);P pivot(1408,731);
 double a=-.134+.33*ease((.77-pos)/.48);
 expose(loco,pivot,here,a,scale);
 P lamp=here+rot((P(1436,442)-pivot)*scale,a);
 glare(lamp,.86,sun,156*scale);
 for(int j=0;j<27;j++)ray(lamp,lamp+rot(P(204+6*j,12+6.1*j)*scale,a),.048,sun,6.2);
 glow(here+P(0,20),105*scale,sun,.43,2.11);
 expose(take("trunk",{{266,65},{290,132},{228,181},{240,207},{377,206},{383,154},{351,144},{370,65}},6),{},{});
 for(int i=0;i<200;i++){double q=phase(t*1.72+noise(i));P p=here+P(-115-q*(114+187*noise(i+212)),(-55+89*noise(i+78))-286*q+170*q*q)*scale;
 brush(p,p+P(-12,-6),1.2+q*1.7,milk,.52*sin(pi*q));}
 rain(1.01,-.28);faintpetals(43,.71,210);glow(D(750,70),781,sky,.42*(beat(1.49,.18)+beat(5.33,.16)));
}
void signal(){
 double x=1-s(.07,.69);
 P p=D(221,133);glow(p,249,night,.97*x);
 glare(p,.65*s(.17,.78)+.15*cos(4*t),Col(55,55,255),194);
 rain(.88);glow(D(725,181),344,night,.57*s(1.14,2.51));
 for(int i=0;i<42;i++){
 double v=phase(noise(i)+t*1.45);P p=D(189+343*noise(i+92),337+143*v*v);
 brush(p,p+P(0,8*v),1.49,milk,.54*abs(sin(pi*v)));}
}
void aeon(){
 if(shot==18){
 water(513,254,25,151);water(618,288,20,145);
 for(int k=0;k<7;k++){Path v;
 for(int j=0;j<48;j++){double z=j/47.;v.push_back(D(418+(26+3*k)*sin(z*13+1.2*k+2.17*t),339-247*z));}
 double x=phase(t*.66+k*.143);trail(v,x,x-.31,k%2?sun:lilac,3.41,.84);}
 glare(D(419,334),.39+.17*cos(6*t),sun,144);
 glow(D(484,96),396,sky,.62*beat(.63,.16));
 dust(101,439,151,875,579,sun,4,108);
 }else if(shot==19){
 double z=blink({.98,2.69,3.91,4.43});glass(D(337,189),35,23,-.42,z,.85,.71);glass(D(414,178),32,16,-.68,z,.56,.87);
 wheelface(D(247,153),44,1.18*t);
 P end=D(429+26*cos(t*2.4),305+46*sin(2.86*t));P a=D(204,249),b=D(587,255);
 ray(a,end,.91,sky,3.4);for(int k=0;k<4;k++)ray(b,end+P(-5*k,k*3),.65,(sun*(1.-k*.33)+lilac*(.33*k)),1.54);
 glare(end,.63+.17*sin(t*4),milk,69);
 arcReflection(D(170,211),D(45,65),1.7,4.68,.85);
 fallout(D(449,323),3.98,sun,54,.89,208);
 }else{
 wheelface(D(645,180),67,.45*t);
 wheelface(D(432,124),46,-.71*t);
 for(int j=0;j<2;j++){
 P q=j?D(581,231):D(438,235);double k=j?1.89:.26;Col c=j?lilac:sky;
 expose(oval("ring"+to_string(j),q,49,49),q,q,(j?1:-1)*s(k,k+1.37)*T);
 glare(q,beat(k+1.4,.32),c,111);
 Path path;for(int i=0;i<=48;i++)path.push_back(q+dir(T*i/48.+(j?1:-1)*t*2)*63);
 trail(path,.98,.17,c,3.6,.78);}
 dust(71,124,110,1370,668,sun,21,35);}
}


// The fruit and the two receipts arrive from opposite sides.
void purchase(){
 pic=emptyplate.clone();
 P v=D(504,112);P x=D(586-t*83,108+t*2.41);
 expose(take("backtrain",{{498,111},{501,97},{514,90},{516,83},{521,84},{521,88},{563,87},{574,89},{578,90},{679,83},{703,83},{705,104}},4.8,false),v,x);
 glare(x+D(3,-11),.62,sun,31);
 for(int j=0;j<28;j++){double f=phase(j/28.+t*.93);
 glow(x+D(14+f*78,-25-26*f+2*sin(13*f)),11+23*f,night,.14*(1-f));}
 expose(take("arch",{{724,6},{817,4},{836,131},{708,148},{710,66}},8,true,emptyplate),{},{});
 auto& fruit=take("peaches",{{-1,263},{32,273},{86,279},{85,206},{106,202},{112,179},{132,161},{154,154},{177,155},{188,165},{200,138},{216,111},{238,103},{257,103},{282,115},{298,121},{305,110},{309,113},{303,121},{327,127},{343,138},{354,158},{358,167},{374,166},{392,180},{401,198},{393,216},{415,226},{431,234},{422,339},{391,348},{397,352},{397,360},{371,383},{325,403},{271,426},{188,440},{157,435},{82,400},{75,412},{0,409}},1.7,false);
 auto& money=take("coins",{{838,124},{786,149},{749,160},{730,163},{720,182},{699,173},{676,170},{633,172},{589,187},{562,206},{539,218},{543,231},{563,236},{587,229},{599,220},{636,217},{594,245},{569,243},{548,251},{536,263},{510,262},{483,256},{461,260},{454,274},{457,279},{471,285},{459,299},{460,305},{492,324},{497,333},{539,349},{610,351},{664,341},{692,325},{736,270},{751,280},{829,258},{838,258}},1.56,false);
 P a=D(0,329),b=D(836,182);
 double g=s(-.26,1.45)-.38*s(2.71,4.62),h=s(.52,2.16)-.76*s(3.21,4.63);
 P A=a+D(-268*(1-g)-13,51*(1-g)-10*hump(1.34,2.89));
 P B=b+D(267*(1-h)+10,42*(1-h)-8*hump(2.16,3.15));
 double l=.18*(1-g)-.064*hump(1.44,2.68),r=-.22*(1-h)+.09*hump(2.11,3.21);
 expose(fruit,a,A,l);expose(money,b,B,r);
 for(int i=0;i<2;i++)sparkle(B+rot(D(562+i*65,246+i*5)-b,r),13,milk,beat(2.26+i*.33,.24));
 sparkle(A+rot(D(314,280)-a,l),11,sun,beat(1.31,.21));faintpetals(18,.71,54);
}
void cord(P a,P b,int f=3){
 line(pic,a,b,Scalar(30,44,78),f,LINE_AA);line(pic,a+P(-1,0),b+P(-1,0),Scalar(108,172,230),1,LINE_AA);
}
void hoist(){
 pic=emptyplate.clone();
 auto& girder=take("bridge",{{369,191},{374,190},{375,155},{383,149},{413,138},{445,127},{470,122},{501,124},{527,132},{550,145},{570,161},{571,192},{575,196},{575,204},{546,204},{543,202},{543,193},{518,174},{496,166},{474,163},{448,167},{426,179},{402,200},{401,206},{369,205}},1.38,false);
 P q=D(473,165);double k=s(.39,4.26);
 double turn=-.453*k+.046*sin(t*4.5)*(1-k);
 P pos=q+D(19*k-5*sin(t*4.5)*(1-k),69.4*k+1.1*beat(4.22,.18)-9*sin(k*pi));
 auto z=[&](double a,double b){return pos+rot(D(a,b)-q,turn);};
 P hook=D(480+11*k,52+61*k-8*sin(k*pi));
 for(int j=-1;j<=1;j+=2)cord(D(480+j*6,12),hook+P(j*8,0));
 for(P p:{z(375,158),z(429,135),z(475,123),z(518,131),z(567,160)})cord(hook,p);
 expose(oval("hook",D(480,51),18,16),D(480,51),hook,.1*sin(4*t));
 expose(girder,q,pos,turn);cord(z(376,155),D(315,271),5);
 wheelface(D(221,177),68,5.2*k);
 wheelface(D(479,12),22,-7.1*k);
 for(int j=0;j<3;j++){
 P a[]={D(156,245),D(278,258),D(242,331)},b[]={D(200,234),D(301,247),D(263,322)};
 double g=blink({.68+j*.41,3.13-j*.34,4.57+j*.22});
 glass(a[j],24-j*6,22-j*5,0,g,.78,k-.48);glass(b[j],10-j*2,19-j*5,-.53,g,.72,k-.5);}
 fallout(z(391,202),4.17,sun,34,.71,78);fallout(z(562,200),4.17,sun,38,.72,74);
 glare(D(354,155),.26+.1*sin(t*2),sun,194);
 faintpetals(28,.53,73);dust(66,687,641,440,266,milk,71,4,2.83);
}

void smallTrain(double lx,double ly,double size,double a,bool flip=false){
 static Mat src=board(23);
 auto& engine=take("steam",{{620,127},{620,112},{624,110},{637,108},{641,111},{651,109},{652,104},{656,104},{656,109},{663,109},{664,119},{669,128}},1.19,false,src);
 auto& coach=take("coach",{{578,134},{578,118},{618,111},{620,129}},1.14,false,src);
 P pos=D(lx,ly);double sign=flip?-1:1;
 for(int j=1;j<=7;j++)expose(coach,D(619,129),pos+rot(D(-sign*size*(47+41*(j-1)),0),a),a+.144*sign,size,1,flip);
 expose(engine,D(667,128),pos,a+.036*sign,size,1,flip);
 glare(pos+rot(D(-5*size*sign,-13*size),a),.66,sun,52*size);
 for(int i=0;i<32;i++){double f=phase(t*.64+i/32.);
 P r=pos+rot(D(-sign*size*(13+f*104),-size*(23+f*34)),a)+D(0,2*sin(25*f+t*4));
 glow(r,(6+f*22)*size,milk,.16*(1-f));}
}
void rehearsal(){
 pic=emptyplate.clone();
 // The drive rotates at the speed of a hand. Two elbow links join the crank handle.
 double w=6.28*(1.88*s(-.52,4.44)),l=sin(w),c=cos(w);
 P pin=D(354,326),crank=D(326-16*l,326-32*c),grip=crank-D(28,3);
 P shoulder=D(248,264),joint=at(shoulder,grip,.5)+D(-9,8+12*c);
 auto bar=[](P p,P q,int k){
 line(pic,p,q,Scalar(8,22,41),k+5,LINE_AA);line(pic,p,q,Scalar(38,83,149),k,LINE_AA);
 line(pic,p-P(1,2),q-P(1,2),Scalar(110,176,247),k/3,LINE_AA);
 line(pic,p-P(1,4),q-P(1,4),Scalar(191,229,255),2,LINE_AA);};
 bar(pin,crank,13);bar(crank,grip,16);bar(shoulder,joint,19);bar(joint,grip,16);
 expose(oval("hinge",D(159,258),17,17),D(159,258),joint,.73*sin(w),.82);
 expose(take("grip",{{276,294},{284,275},{299,274},{312,283},{308,299},{293,304}}),D(296,289),grip,.3*l);
 expose(take("edge",{{234,252},{258,258},{242,280},{213,290}},1.6,true,emptyplate),{},{});
 double dx=s(-.52,4.44);
 for(int j=0;j<14;j++){
 double b=phase(j/14.+t*.78),tick=pow(b,1.64);
 glow(D(451+172*dx-79*tick,137-34*dx-28*tick),17+22*tick,milk,.22*(1-tick));}
 Path rail=twice({{396,204},{417,186},{451,169},{490,153},{535,140},{587,130},{644,126},{697,126}});
 double d=.38+.60*dx;
 for(int j=13;j>=0;j--){
 double f=d-.108*j;if(f<.01)continue;
 double size=.31+.71*f;
 P r=curve(rail,f),norm=curve(rail,f+.015)-curve(rail,f-.015);
 double a=atan2(norm.y,norm.x);
 if(j==0){
 expose(take("loco",{{620,127},{620,112},{624,110},{637,108},{641,111},{651,109},{652,104},{656,104},{656,109},{663,109},{664,119},{669,128}},1,false),D(667,128),r,a+.036,size);
 glare(r+rot(D(-5*size,-13*size),a),.71,sun,55*size);
 }else expose(take("cart",{{578,134},{578,118},{618,111},{620,129}},1,false),D(619,129),r,a+.126,size*1.086);
 }
 double z=blink({.51,1.92,3.86});
 glass(D(215,230),28,33,-.34,z,.18+.7*dx,-.2-.55*dx);
 glass(D(265,213),17,31,-.4,z,.18+.7*dx,-.2-.55*dx);
 for(auto p:Path{{556,827},{991,881},{1359,792}})glow(p,182,sky,.23+.11*sin(w+p.x),.6);
 dust(61,774,106,608,381,sky,-8,-24);
}
void testToken(){
 pic=emptyplate.clone();
 P a=D(413,236);
 // A short toss. The ticket strikes the stops and drops back into its own tray.
 double h=clip((t-.13)/1.66),y=302-115*(4*h*(1-h)),d=.41+.57*sin(h*pi);
 if(h>=1){double k=t-1.79;y=302-40*abs(sin(4.51*k))*exp(-1.3*k);
 d=.41+.41*sin(k*8)*exp(-1.5*k);}
 P p=D(400+34*h+5*sin(h*pi),y);
 expose(take("ticket",{{357,269},{356,250},{367,230},{391,205},{414,191},{441,185},{454,186},{470,201},{469,219},{453,245},{427,268},{393,284},{370,286}},1.5),a,p,d-.09);
 glare(p+rot(D(-28,42),d-.09),.46+.33*sin(t*5),sky,85);
 glare(D(411,148),.59*beat(.98,.4),sky,107);
 fallout(D(414,165),.93,sky,30,.87,160);
 for(int i=0;i<3;i++){double v=(t-1.79-i*.17)*1.04;
 if(v<0||v>1)continue;
 Path r;for(int j=0;j<=64;j++){double g=j*T/64;r.push_back(D(430+v*177*cos(g),344+v*43*sin(g)));}
 trail(r,1,0,sky,4,.68*(1-v));}
 dust(41,567,204,473,462,sky,4,51);
}
void sealed(){
 Path omega=twice({{319,191},{384,191},{356,157},{346,112},{362,78},{413,52},{471,72},{489,112},{480,153},{452,191},{516,191}});
 double d=s(-.23,3.64);trail(omega,d,d-.36,sun,6,1.06);
 for(int j=0;j<5;j++){
 double a=3.42+j*.64;P b=D(137+141.5*j,289);P c=b+D(0,-39);
 double f=(t-a)*.93;
 Path arc={D(418,197),at(D(418,197),c,.51)+D(0,-26.),c,b};
 trail(arc,f,f-.51,j==4?lilac:sun,4.1,.88);
 double k=s(a+.69,a+1.08);
 glow(b,138,j==4?lilac:sun,.63*k*(.77+.21*cos(t*3+j)));
 sparkle(b-D(5,5),12,milk,beat(a+1.11,.21));
 glow(b+D(0,87),68,sun,.4*k,1.81);}
 dust(103,361,81,1093,413,milk,3,39);faintpetals(22,.5,53);
}
void proposalRoll(){
 // The proposal lights up on paper, while the bolt above stays shut.
 double a=blink({1.21,2.64,5.74,6.12,8.69});
 double y=.56-s(3.51,4.55)*1.27;
 glass(D(180,267),40,43,-.44,a,.64,y);glass(D(247,248),17,36,-.47,a,.67,y);
 Path p=twice({{345,346},{382,301},{415,282},{482,264},{550,276},{594,296},{632,350}});
 trail(p,t*.39,t*.39-.42,sun,4.67,.99);
 Path r=twice({{344,268},{481,262},{589,255},{725,251}});
 trail(r,(t-2.09)*.45,(t-2.09)*.45-.51,sun,5.6,.9);
 double time=s(2.31,6.74);
 if(time>0&&time<1){static Mat orig=board(23);auto& toy=take("plan",{{620,127},{620,112},{624,110},{637,108},{641,111},{651,109},{652,104},{656,104},{656,109},{663,109},{664,119},{669,128}},1.22,false,orig);P v=D(694-303*time,249+17*time);expose(toy,D(667,128),v,-.055,.62,hump(2.31,6.74),true);glare(v-D(0,6),.57*hump(2.31,6.74),sun,39);}
 double v=(t-5.74)*.65;
 trail(twice({{510,259},{618,195},{663,147}}),v,v-.28,lilac,4.21,.93);
 glare(D(656,137),beat(7.18,.36),sun,98);
 for(int j=0;j<2;j++)sparkle(D(632+j*51,114),8,milk,beat(7.63+j*.28,.21));
 dust(77,390,100,972,557,sun,6,34);
}


void twoHands(){
 pic=emptyplate.clone();
 auto& a=take("leftKey",{{-2,223},{20,213},{31,204},{48,163},{69,146},{99,130},{134,131},{158,151},{170,158},{180,181},{226,196},{225,206},{175,192},{157,211},{144,202},{98,226},{86,239},{57,244},{33,250},{-2,267}},1.65,false);
 auto& b=take("rightKey",{{839,205},{826,196},{807,155},{790,132},{753,121},{715,127},{691,151},{674,161},{659,178},{603,196},{606,205},{665,192},{686,210},{709,198},{755,219},{790,231},{811,229},{838,264}},1.55,false);
 for(int j=0;j<2;j++){
 double h=j?1.59:.19;
 double k=s(h,h+1.81),q=1-k,d=(j?1:-1);
 P pin=D(j?603:226,200);
 P motion=pin+D(d*253*q,-48*q+28*sin(q*4));
 double angle=d*(.21*q+.073*hump(h+.45,h+1.78)+.014*sin(5*t)*(1-k));
 P gem=motion+rot(D(j?87:-71,-19),angle);
 double amount=beat(h+1.87,.24)+.34*beat(4.93,.42);
 expose(j?b:a,pin,motion,angle);
 glare(gem,amount,j?lilac:sky,101);
 Path rim;for(int i=0;i<=60;i++)rim.push_back(pin+dir(d*i*T/60.-pi*.5)*207);
 double v=t-h-1.8;trail(rim,v,v-.42,j?lilac:sky,4.12,.76);
 }
 dust(52,166,140,1312,580,milk,11,31);
}
void record(){
 Path inf;for(int j=0;j<=90;j++)inf.push_back(D(416+170*sin(j*T/90),165+49*sin(j*T/45)));
 meteor({{419,351},{414,279},{438,207},{416,165}},-.15,.71,1.43);
 for(int j=0;j<2;j++){
 P p=D(j?516:321,167);
 expose(oval("spiral"+to_string(j),p,84,84,0,9),p,p,(j?1:-1)*t*.56);
 glare(p,.46+.21*sin(3*t+j),j?sun:sky,84);
 }
 double v=(t-.55)*.39;trail(inf,v,v-.45,sun,5,1.21);
 for(int i=0;i<68;i++){double q=v-.37*noise(i+40);if(q>0&&q<1)glow(curve(inf,q)+dir(i*5+t)*noise(i)*22,4*noise(i+1)+.8,milk,.65);}
 stars(160,433,161,819,305);dust(71,491,270,660,465,sun,5,83);
}
void horizon(){
 // The ribbon of light recedes in depth. At dawn, two separate leaves turn together.
 Path rail=twice({{309,383},{307,337},{269,306},{184,282},{164,263},{208,249},{287,237},{396,220},{361,212}});
 static Mat model=board(23);
 auto& engine=take("car",{{620,127},{620,112},{624,110},{637,108},{641,111},{651,109},{652,104},{656,104},{656,109},{663,109},{664,119},{669,128}},1,false,model);
 auto& coach=take("carriage",{{578,134},{578,118},{618,111},{620,129}},1,false,model);
 double head=.185+.798*u;
 for(int j=0;j<10;j++){
 double q=head-.068*j;if(q<0)break;
 P p=curve(rail,q),tng=curve(rail,q+.012)-curve(rail,q-.012);double size=.77-.62*q;
 double ang=min(.42,max(-.66,atan(tng.y/(tng.x+.01))));
 bool left=q<.48||q>.9;
 if(j==0)expose(engine,D(647,128),p,ang,size,1,left);
 else expose(coach,D(599,132),p,ang+.09,size,1,left);
 glare(p+P(0,-22*size),j?.28:.87,sun,62*size);
 }
 expose(take("ledge",{{231,386},{317,382},{330,407},{217,404}},1,false),{},{});
 glow(D(419,119),403,night,.74*(1-s(.31,3.63)),.48);
 for(int j=0;j<11;j++){
 double a=(t*.475+noise(j));double f=phase(a);
 P o=D(265+noise(j+117)*274,117);
 Path eruption={o,o+D(21,-16),o+D(54,-23-39*noise(j+42)),o+D(43,-41),o+D(20,-8)};
 trail(eruption,f,f-.35,sun,2.68,.71*abs(sin(f*pi)));}
 glare(D(420,109),.61*s(.51,3.54),sun,212);
 glare(D(419,337),.4+.22*sin(t*2),sun,56);
 faintpetals(29,.74,57);stars(80,371,5,961,143);
}
void melt(){
 pic=emptyplate.clone();
 auto& drip=part("teardrop",{{822,650},{826,672},{834,693},{831,705},{821,709},{814,705},{814,691},{821,671}},true,1.2);
 P fire(856,538);Col lava(18,99,255);
 for(int i=0;i<10;i++){
 double age=t-i*.49+.21,sz=.51+.67*noise(i+40);
 P c=fire+P(-38*noise(61+i),-14*noise(i+341));
 if(age>-.37&&age<.47){
 double z=clip(age/.47);
 P p=at(c,P(c.x+12,807),z*z)+P(0,16*(1-z));
 expose(drip,{824,700},p,0,sz*ease(1+age/.37));glow(p,59*sz,lava,.61);glow(p,12*sz,sun,.92);
 }
 fallout({c.x+12,800},i*.49+.254,lava,49,.92,197);
 glow({c.x+12,800},157,sun,beat(.29+i*.49,.096),.35);}
 for(int i=0;i<12;i++)fallout(fire,i*.367,lava,45,1.01,451);
 for(int i=0;i<56;i++){
 double q=phase(i/56.+t*.408);
 P p=fire+P(56+122*q+26*sin(12*q-3*t),-370*q);
 glow(p,26+96*q,Col(146,134,208),.046*sin(q*pi),1.4);}
 glare(fire,.39+.13*sin(8*t),lava,177);
 glare(D(378,227),.66+.2*sin(4*t)+.1*sin(12*t),sun,179);
 dust(78,694,264,419,416,sun,94,54);
}
void measure(){
 // Light sweeps over the engraved scale, returns and settles.
 P pivot=D(325,246);
 Path e=twice({{414,480},{462,462},{564,416},{671,382},{779,357}});
 double k=.36+.57*s(.06,2.21)-.44*s(2.28,3.86)+.27*s(3.86,4.46)-.145*s(4.47,5.28)+.025*sin(7*t)*exp(-t*.24);
 P p=curve(e,k);double g=.72+.17*cos(3*t);
 underlight(pivot,p,g,1.26);
 glow(p,79,milk,.5,.26);
 for(int j=0;j<4;j++){double f=phase(t*.79+j*.25);
 glare(at(pivot,p,f),.32*sin(pi*f),sun,14);}
 arcReflection(D(261,187),D(68,89),.06,1.78,.62);
 Path m=twice({{168,209},{181,265},{262,298},{332,261},{349,210}});
 trail(m,(t-3.9)*.45,(t-3.9)*.45-.34,sky,3.68,.69);
 dust(243,733,49,742,376,milk,-85,-39);
 fly(curve(twice({{890,246},{811,220},{717,253},{676,289},{614,331},{502,303},{410,226},{353,247}}),s(3.04,7.91)),.386,2.31*t,true,.22*sin(t*5),.81*s(7.14,7.91));
}


const Cel& sail(){
 static Mat atlas=board(29);
 return part("solar",{{1469,453},{1479,436},{1508,416},{1532,410},{1557,413},{1581,422},{1590,438},{1568,440},{1533,456},{1518,473},{1508,490},{1511,472},{1499,457}},true,1.42,atlas);
}
void sailaway(){
 pic=emptyplate.clone();
 stars(84,452,0,404,292);
 double v=s(.05,4.43);
 Path line=twice({{175,147},{207,78},{303,97},{345,68},{366,84},{457,76},{552,31},{691,1},{740,-68}});
 fly(curve(line,v),.51+.19*sin(v*pi)-.44*pow(v,3),t*2.05+.14*sin(4*t),false,-.26+.22*cos(6*t),1-s(.03,.57));
 for(int i=0;i<24;i++){
 double k=(t+.52+noise(50+i)*2.27)/7.45;
 P p=D(636+85*noise(i)+287*k-55,302-(93+137*noise(i+50))*k+37*sin(k*5+i)*k);
 double scale=(.68+.52*sin(i*67))*k*k*1.55;
 expose(sail(),{1512,478},p,.18*sin(i+t*.86)+.39,scale,s(.01,1.33));
 sparkle(p,4.24*scale,sun,.26+.5*beat(1.52+noise(i)*3,.24));}
 double b=blink({.94,3.58,3.95});
 glass(D(212,229),36,39,-.39,b,.12+.68*v,-.83);glass(D(279,216),16,35,-.37,b,.66,-.76);
 double c=blink({1.28,3.97});
 glass(D(90,326),20,21,-.19,c,.65,-.68);glass(D(128,321),9,21,-.45,c,.78,-.45);
 wheelface(D(106,259),22,t*1.56);wheelface(D(114,236),20,-1.73*t);
 glare(D(644,308),.48+.44*hump(1.36,4.79),sun,246);
 for(int j=0;j<6;j++){double f=t*.49-j*.04-.11;
 Path p=twice({{452,237},{493+j*23.,182},{573+j*43.,76},{563+j*52.,16}});
 trail(p,f,f-.29,milk,4.3,.82);}
}
void corona(){
 pic=emptyplate.clone();stars(267,0,0,W,H,.96);
 P p(833,433);
 // The original solar surface turns independently of the prominences.
 Mat x=emptyplate;auto& disk=take("sun",{{317,220},{325,174},{353,143},{389,122},{423,117},{467,128},{506,162},{522,214},{507,264},{478,293},{441,310},{404,314},{356,295},{324,255}},14,true,x);
 expose(disk,p,p,.118*t);
 for(int j=0;j<38;j++){
 double a=phase(t*.47+noise(31+j));
 P r=dir(T*noise(j)+.042*t);P l=rot(r,pi/2);
 double h=216+64*noise(j+54);
 Path fire={p+r*191,p+r*h+l*12,p+r*h+l*23,p+r*220+l*48,p+r*197+l*60};
 trail(fire,a,a-.45,j%2?milk:sun,3.2,.69*abs(sin(a*pi)));}
 // Five luminous bands, each carrying a stream of the same ginkgo collectors.
 for(int j=0;j<7;j++){
 double f=s(-.34+.34*j,1.89+.36*j);if(f<=0)continue;
 double tilt=(j-3)*.233;
 double R=314+28*j,ry=82+47*j;
 auto where=[&](double a){return p+rot(P(R*cos(a),ry*sin(a)),tilt);};
 P last=where(0);
 for(int i=1;i<=174;i++){
 double z=T*i/174.,v=sin(z);
 P next=where(z);
 if((norm(next-p)>209||v>0)&&z<=T*f)brush(last,next,1.86,sun,.52*(.7+.3*v));
 last=next;}
 for(int i=0;i<40;i++){
 double a=phase(i/40.+t*(.075-.006*j)+.1*j)*T;
 if(a>f*T)continue;
 P v=where(a);if(sin(a)<0&&norm(v-p)<212)continue;
 double size=.14+.052*sin(a)+.02*j;
 double alpha=ease((f*T-a)*9.)+ease((f-.96)*25);
 expose(sail(),{1514,476},v,tilt+.18*cos(a)-.32,size,min(1.,alpha));
 sparkle(v,1.9+2*sin(a)*sin(a),sun,.56+.35*sin(a*4+t*3));}
 }
 for(int j=0;j<2;j++){
 double d=j?1:-1;
 Path loop={{835,450},{850+440*d,186},{844+756*d,23},{834+792*d,143},{841+644*d,278},{838+495*d,404},{835+668*d,572},{833+647*d,693},{843+399*d,784},{831,478}};
 double a=(t-.4)*.25;
 trail(loop,a,a-.31,sun,5.58,1.1);
 }
 for(int j=0;j<4;j++){
 double g=(t+.4-.92*j)/5.6;if(g<0||g>1)continue;
 P v=D(435-495*g*g,472-96*g);
 expose(sail(),{1514,476},v,.32-.21*g,.4+3.46*g*g);
 sparkle(v,12*g,sun,.67);}
 glare(p,.28+.61*s(3.89,5.58),sun,427);
}
void dew(){
 stars(132,885,252,642,480);
 P p=D(612,246);wheelface(p,57,t*.21);
 for(int j=0;j<3;j++){
 double r=80+j*34;
 for(int k=0;k<9;k++){
 double a=k*T/9.+t*(.7+.23*j);
 P v=p+rot(D(cos(a)*r,sin(a)*r*.43),.124*(j-1));
 expose(sail(),{1514,476},v,.29*cos(a),(.125+.04*sin(a))*(1+.24*j),.87);
 sparkle(v,3.18,sun,.85);}}
 double z=blink({.63,1.94,3.86}),m=blink({1.19,3.39,4.55});
 glass(D(175,183),25,28,-.22,z,.76,.47);glass(D(224,171),14,25,-.22,z,.71,.38);
 glass(D(281,190),14,15,0,m,.89,.51);glass(D(315,181),9,14,-.37,m,.84,.53);
 wheelface(D(100,187),15,-t*1.28);glare(p,.21+.18*cos(t*4),sun,129);
 double a=t*.14;trail(twice({{434,258},{444,194},{497,136},{573,103},{656,96},{729,121},{785,197},{778,275},{720,381}}),a+.15,a-.06,milk,4.82,.75);
 arcReflection(D(515,236),D(31,82),1.42,3.59,.51);
}
void nightView(){
 pic=emptyplate.clone();
 stars(280,464,185,726,271);
 for(int j=0;j<82;j++){
 double y=noise(28+j);
 glow({970+461*noise(j),554+235*y},4.4+9*y,milk,.38*pow(.5+.5*cos(3*t+j*4.11),4),.29);}
 meteor({{558,111},{503,145},{422,183}},1.33,2.46,1.23,milk);
 meteor({{438,75},{374,132},{300,176}},1.62,2.97,.64,sky);
 meteor({{613,157},{581,177},{516,212}},2.4,3.41,.58,sun);
 Path trailRoad=twice({{322,309},{267,295},{260,285},{287,277},{365,272}});
 for(int j=0;j<14;j++)sparkle(curve(trailRoad,clip(u-.013*j)),j?1.73:4.7,sun,.82);
 double k=s(-.05,1.78);
 for(int i=0;i<3;i++){
 P land[]={{658,784},{1039,789},{1143,787}};
 double x=s(-.31+i*.31,1.83+i*.39);
 P a=at(P(i?1420+i*51:79,507+137*i),land[i],x)+P(i?-1:1,0)*(58*sin(x*8))+P(0,-124*sin(x*pi)+24*sin(x*4*pi));
 a.x-=(i?-1:1)*58*sin(8.)*x;
 fly(a,.315-.047*x,t*3.11+i*.37,i,.34*sin(x*9)*(1-x),.76*pow(x,8)-.58*hump(3.12+i*.29,3.65+i*.35));
 }
 // The parent settles, opens both wings on the meteor and holds the last silhouette.
 auto& L=take("L",{{424,352},{393,326},{360,309},{336,305},{326,309},{331,323},{345,342},{349,356},{364,366},{386,367},{365,374},{357,389},{363,404},{346,431},{351,434},{368,418},{385,418},{406,404},{424,378}},1.05);
 auto& R=take("R",{{422,353},{454,322},{495,306},{515,305},{520,310},{515,325},{505,352},{485,364},{458,367},{484,378},{489,392},{483,404},{500,432},{496,434},{480,418},{462,419},{440,407},{422,376}},1.05);
 auto& b=take("thorax",{{419,345},{424,342},{429,347},{428,362},{427,392},{423,402},{418,391},{417,360}},1);
 P peg=D(423,364),r=peg+D(0,(1-k)*81-14*sin(k*pi));
 double a=.27*(1-k)*cos(12*t)+.11*hump(1.98,2.69)+.04*hump(3.36,4.46);
 expose(L,peg,r,a);expose(R,peg,r,-a);expose(b,peg,r);
 for(int i:{-1,1}){
 Path antenna={r+D(0,-17),r+D(i*6,-48),r+D(i*(20+3*sin(t*4+i)),-64)};
 P v=antenna[0];for(int j=1;j<=25;j++){P p=curve(antenna,j/25.);cord(v,p,2);v=p;}
 sparkle(v,3.1,sun,.8);}
 faintpetals(18,.61,62);
}
void bookEnd(){
 pic=emptyplate.clone();stars(48,943,0,692,228,.64);
 double a=s(-.43,5.29);
 Path flutter=twice({{313,-34},{396,23},{495,53},{463,117},{386,147},{431,207},{522,235},{499,271}});
 P here=curve(flutter,a)+D(0,-4*beat(5.2,.18));
 glow(here+P(0,23),96,night,s(3.63,5.15)*.72,.37);
 expose(take("lilac",{{473,279},{480,277},{492,262},{508,255},{519,255},{526,264},{519,276},{501,287},{484,285}}),D(499,271),here,(1-a)*3.5+sin(19*a)*.97*(1-a));
 glare(D(725,158),.42+.22*cos(1.83*t),sun,106);
 sparkle(D(787,293),8,milk,beat(2.06,.37));
 sparkle(D(447,239),5.6,sun,beat(4,.59));dust(63,500,140,720,398,milk,-16,31);
}

void coda(){
 // Restrict the cleaned background to the flying and train areas, never the type.
 erase("track",{{442,381},{571,312},{681,300},{829,221},{842,306},{583,424},{451,408}},6);
 erase("dawn",{{263,125},{302,113},{321,140},{314,177},{270,166}},3.2);
 auto& engine=part("gold",{{1169,718},{1178,684},{1195,678},{1197,662},{1216,669},{1255,662},{1271,650},{1318,666},{1312,711},{1308,719},{1196,744},{1177,740}},false,1.39);
 auto& car=part("wagon",{{1303,651},{1389,632},{1408,648},{1407,689},{1318,717},{1314,668}},false,1.2);
 Path path={{1646,533},{1611,589},{1526,629},{1425,669},{1324,704},{1210,734},{1081,755},{940,773},{810,785},{631,791}};
 double q=.233+.713*u;
 for(int i=14;i>=0;i--){
 double f=q-i*.086-(i?.027:0.);if(f<=.019)continue;
 P p=curve(path,f);
 P v=curve(path,f-.01)-curve(path,f+.01);
 double a=atan2(v.y,v.x)+.248,sz=.53+.71*ease((f-.07)/.77);
 if(i)expose(car,{1316,710},p,a,sz,ease((f-.018)*11));
 else{
 expose(engine,{1174,740},p,a,sz);
 P l=p+rot(P(13,-26)*sz,a);
 glare(l,.76,sun,127*sz);
 for(int j=0;j<29;j++){
 double x=phase(j/29.+t*.72);P pt=p+rot(P(31+187*x,-68-81*x+13*sin(9*x+t*2))*sz,a);
 glow(pt,(9+49*x)*sz,milk,.085*(1-x));}}
 }
 expose(take("ledge",{{269,323},{358,326},{411,336},{443,344},{449,383},{420,395},{394,443},{246,447}},3),{},{});
 P c=D(256,313);wheelface(c,26,-t*1.6);
 double z=blink({.96,2.44,3.66,5.89,6.28,8.05});
 glass(D(224,251),20,20,-.14,z,.79-s(2.72,5.08)*.82,.24-.98*s(1.6,3.73));
 glass(D(281,249),17,19,-.07,z,.71-s(2.72,5.08)*.71,.31-1.09*s(1.6,3.73));
 water(1034,475,24,95);water(945,517,31,117);water(1055,578,22,82);
 stars(110,600,241,902,150,.71);
 Path f=twice({{853,224},{743,161},{652,209},{537,272},{437,229},{385,164},{319,168},{306,153},{283,146}});
 double v=s(-.17,5.15);
 fly(curve(f,v),.13+.127*sin(pi*v*.67),t*2.11+.1*sin(t*4.4),true,.24*sin(3*t)*(1-v)-.22*v,.96*s(4.42,5.35)-.54*hump(6.13,6.62));
 sparkle(D(687,44),10.2,milk,beat(5.96,.45));
 faintpetals(13,.49,56);
 double a=s(8.16,9.15);if(a>0)pic.convertTo(pic,-1,1-a);
}

void draw(){switch(shot){case 10: light();break;case 3: offer();break;case 20:market();break;case 9:countLights();break;case 17:fall();break;case 6:bridge();break;case 7:passengers();break;case 4:three();break;case 1:assent();break;case 5:refusal();break;case 2:crossingLine();break;case 11:proposal();break;case 41:eight();break;case 12:bearing();break;case 47:delegate();break;case 39:timeglass();break;case 8:loan();break;case 43:chain();break;case 21:home();break;case 28:case 13:optics();break;case 36:experiment();break;case 14:case 15:stormlight();break;case 40:inspection();break;case 16:exchange();break;case 35:tempest();break;case 34:signal();break;case 18:case 19:case 48:aeon();break;case 37:purchase();break;case 46:hoist();break;case 23:rehearsal();break;case 24:testToken();break;case 25:sealed();break;case 26:proposalRoll();break;case 42:twoHands();break;case 27:record();break;case 45:horizon();break;case 22:melt();break;case 38:measure();break;case 29:sailaway();break;case 30:corona();break;case 31:dew();break;case 32:nightView();break;case 44:bookEnd();break;case 33:coda();break;default:throw runtime_error("unassigned art");}}

struct Shot {int time,id;string title;};
int main(int argc,char** argv){
 cv::setNumThreads(1);init();vector<Shot> cut;
 ifstream inp("../cut.txt");double a;int k;string title;
 while(inp>>a>>k){getline(inp,title);cut.push_back({int(round(a*24)),k,title});}
 if(cut.size()!=49||cut.back().time!=6600) return 2;
 int start=atoi(argv[1]),end=atoi(argv[2]),w=argc>3?atoi(argv[3]):W;
 int proofs=argc>4?atoi(argv[4]):0;
 for(int j=0;j<48;j++){
 auto sc=cut[j];int m=cut[j+1].time-sc.time;
 if(sc.time>=end||sc.time+m<=start)continue;
 shot=sc.id;cache.clear();art=board(shot);string fn=format("empty%d.png",shot);
 if(ifstream(fn).good()){emptyplate=read(fn);if(emptyplate.size()!=art.size()){cerr<<fn<<" frame border "<<emptyplate.size()<<endl;if(abs(emptyplate.cols-W)>3||abs(emptyplate.rows-H)>3)return 3;Mat tmp;copyMakeBorder(emptyplate,tmp,0,max(0,H-emptyplate.rows),0,max(0,W-emptyplate.cols),BORDER_REPLICATE);emptyplate=tmp(frame).clone();}}
 else emptyplate=art;
 cerr<<"Scene "<<shot<<" at "<<sc.time<<" frames "<<m<<endl;
 for(int f=max(sc.time,start);f<min(sc.time+m,end);f++){
  n=f-sc.time;t=n/24.;u=(n+.5)/m;seconds=f/24.;span=m/24.;
  if(proofs&&n%proofs)continue;
  pic=art.clone();draw();
  if(w!=W) resize(pic,pic,{w,int(round(w*.5625))},0,0,INTER_AREA);
  if(proofs){imwrite(format("output/draft/%02d-%03d.jpg",shot,n),pic,{IMWRITE_JPEG_QUALITY,85});continue;}
  if(fwrite(pic.data,1,pic.total()*3,stdout)!=pic.total()*3)return 4;
 }
 }
}
