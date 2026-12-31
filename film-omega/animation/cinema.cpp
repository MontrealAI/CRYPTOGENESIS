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
 double lift=.56*(1-s(.12,1.7))+.044*sin(t*2.6)-.1*beat(2.7,.51)+.56*s(4.08,6.55);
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
 P foot=floorpoint+P(-15+stride*63+(i==1?30:-30),-26-(q>.5?36*sin(T*(q-.5)):0));
 P p(i==1?1060:908,721);
 P peg=i==1?P(1091,800):P(897,797);
 const Cel& boot=i==1?part("right",{{1038,706},{1070,711},{1090,741},{1145,744},{1157,771},{1115,825},{1061,837},{1035,787}},true,1.5):part("left",{{897,717},{942,725},{927,768},{942,819},{904,825},{870,817},{852,779},{866,746}},true,1.5);
 double rotfoot=atan2(foot.y-h(p).y,foot.x-h(p).x)-atan2(peg.y-p.y,peg.x-p.x);
 expose(boot,peg,foot,rotfoot*.69,1.025);
 };
 step(1);step(0);
 expose(part("round",{{810,578},{822,529},{884,455},{934,425},{901,378},{856,382},{873,341},{919,322},{962,343},{929,370},{947,412},{1045,431},{1102,455},{1114,504},{1187,512},{1212,600},{1191,576},{1197,669},{1144,712},{1073,722},{1009,735},{929,735},{861,692},{825,643}},true,1.6),hip,pos,d);
 double z=blink({.94,2.36,3.61});
 lens(h({960,516}),42,42,d,z,.95-1.35*beat(2.28,.48),.88*beat(2.24,.29)-.35);
 lens(h({1068,482}),24,38,d-.69,z,.68-1.05*beat(2.27,.41),-.12);
 sparkle(h({957,427}),5,sun,.65+.27*sin(5*t));
 faintpetals(42,.8,96);glow({1172,210},182,sun,.32+.09*cos(t*1.36));
}
void draw(){if(shot==10)light();if(shot==3)offer();if(shot==20)market();}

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
 if(ifstream(fn).good()){emptyplate=read(fn);if(emptyplate.size()!=art.size()){cerr<<fn<<" size "<<emptyplate.size()<<endl;return 3;}}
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
