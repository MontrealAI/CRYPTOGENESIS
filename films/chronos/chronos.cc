// A Civilization of Possibility / CHRONOS
// World units are half an output pixel. A pinhole camera projects luminous
// particles, flying leaves and planets on twelve separately authored plates.
#include <bits/stdc++.h>
#include <omp.h>
using namespace std;
using B=unsigned char;
using F=float;
constexpr int W=3840,H=2160,M=152,IW=1672,IH=941;
constexpr F pi=3.14159265f,tau=2*pi;
inline F sq(F u){return u*u;}
inline F sat(F u){return max(0.f,min(1.f,u));}
inline F s(F a,F b,F x){x=sat((x-a)/(b-a));return x*x*(3-2*x);}
inline F mix(F a,F b,F u){return a+u*(b-a);}
inline B luma(F x){return (B)max(0.f,min(255.f,x));}
inline F rnd(unsigned j){j+=0x56f84536;j=(j^(j>>16))*0x7feb352d;j=(j^(j>>15))*0x846ca68b;j^=j>>16;return (j>>8)*(1.f/(1<<24));}
inline F frac(F u){return u-floorf(u);}
struct Col{F r,g,b;Col operator*(F k)const{return{r*k,g*k,b*k};}Col operator+(Col b)const{return{r+b.r,g+b.g,this->b+b.b};}};
const Col amber={255,161,64},honey={255,208,134},milk={255,248,221},violet={163,152,255},purple={215,121,252};
struct Pair{F x,y; Pair operator+(Pair b)const{return{x+b.x,y+b.y};} Pair operator-(Pair b)const{return{x-b.x,y-b.y};}Pair operator*(F b)const{return{x*b,y*b};}};
struct V{F x,y,z; V operator+(V a)const{return{x+a.x,y+a.y,z+a.z};}V operator*(F f)const{return{x*f,y*f,z*f};}V rotY(F u)const{return{x*cosf(u)-z*sinf(u),y,z*cosf(u)+x*sinf(u)};} V rotX(F u)const{return{x,y*cosf(u)+z*sinf(u),z*cosf(u)-y*sinf(u)};}V rotZ(F u)const{return{x*cosf(u)-y*sinf(u),x*sinf(u)+y*cosf(u),z};}Pair project(F f=1400)const{return{960+f*x/z,540+f*y/z};}};
B pix[H][W][3] __attribute__((aligned(64)));
inline void add(int x,int y,Col c,F k=1){auto *p=pix[y][x];p[0]=luma(p[0]+k*c.r);p[1]=luma(p[1]+k*c.g);p[2]=luma(p[2]+k*c.b);}
inline void over(int x,int y,Col c,F k){auto *p=pix[y][x];p[0]=luma(mix(p[0],c.r,k));p[1]=luma(mix(p[1],c.g,k));p[2]=luma(mix(p[2],c.b,k));}
void glow(Pair a,F r,Col c,F k=1,F softness=1,F ratio=1){
 if(k<.003||r<=0)return;F px=a.x*2,py=a.y*2,rx=r*2,ry=rx*ratio;
 int x1=max(0,(int)floorf(px-rx)),x2=min(W-1,(int)ceilf(px+rx)),y1=max(M,(int)floorf(py-ry)),y2=min(H-M-1,(int)ceilf(py+ry)); if(x1>x2||y1>y2)return;
 F ax=1/(rx*rx),ay=1/(ry*ry);
 for(int y=y1;y<=y2;y++){F yc=1-sq(y-py)*ay;
 for(int x=x1;x<=x2;x++){F q=yc-sq(x-px)*ax;if(q>0)add(x,y,c,k*q*q/(1+softness*(1-q)));}}
}
void star(Pair a,F size,F k=1){
 glow(a,154*size,amber,k*.33,14);glow(a,310*size,honey,k*.48,33,.014);glow(a,137*size,honey,k*.45,8,.029);glow(a,48*size,milk,k*.73,13);glow(a,9*size,milk,k*1.7,1);glow(a,2.2*size,honey,k*.7,2,17);
}
void line(Pair a,Pair b,F r,Col c,F k){
 if(k<.003)return;F dx=b.x-a.x,dy=b.y-a.y;
 int steps=min(1400,max(1,(int)(max(abs(dx),abs(dy))/max(.6f,r*.74f))));
 for(int j=0;j<steps;j++)glow({a.x+dx*j/steps,a.y+dy*j/steps},r,c,k,0);
}
void curved(Pair a,Pair b,Pair c,Pair d,F t,F size,F power){
 auto at=[=](F f){F g=1-f;return a*(g*g*g)+b*(3*g*g*f)+c*(3*g*f*f)+d*(f*f*f);};
 if(t<0||t>1.56f)return;
 for(int n=0;n<240;n++){F f=t-.0023*n;if(f<0||f>1)continue;F m=(1-n/240.f)*power;Pair p=at(f);glow(p,size*5,amber,.061*m,1);glow(p,size*1.5,honey,.5*m,0);}
 if(t<=1)star(at(t),.34*size,power);
}
map<string,vector<B>> plates;
B *plate(string name){auto &v=plates[name];if(v.empty()){v.resize(IW*IH*3);ifstream in(name+".rgb",ios::binary);if(!in.read((char*)v.data(),v.size()))throw runtime_error(name);}return v.data();}
struct Cam {
 F z,x,y;B *p;
 Cam(string name,F zoom,F ax,F ay):z(zoom),x(960+1920*zoom*(ax-.5f)),y(540+1080*zoom*(ay-.5f)),p(plate(name)){}
 Pair xy(F u,F v){return {960+(1920*u-x)*z,540+(1080*v-y)*z};}
 void paint(F fade=1,F flash=0,F dim=0) {
  // integer bilinear samples along the optical axis of each plate
  int x0[W],xf[W];for(int i=0;i<W;i++){F u=max(0.f,min(IW-1.001f,((i*.5f-960)/z+x)*(IW/1920.f)));x0[i]=int(u)*3;xf[i]=(u-int(u))*256;}
  #pragma omp parallel for schedule(static) num_threads(3)
  for(int j=M;j<H-M;j++){F v=max(0.f,min(IH-1.001f,((j*.5f-540)/z+y)*(IH/1080.f)));
   const B *up=p+int(v)*IW*3,*lo=up+IW*3;int ff=(v-int(v))*256;
   F shade=(1-.17f*sq((j-1080)/964.f))*(1-dim*s(1240,1950,j))*fade;
   for(int i=0;i<W;i++){int f=xf[i],a=x0[i];F gain=shade*(1-.16f*sq((i-1920)/1920.f));auto d=pix[j][i];
    for(int k=0;k<3;k++){int o=a+k,p1=up[o]*256+(up[o+3]-up[o])*f,p2=lo[o]*256+(lo[o+3]-lo[o])*f;
     d[k]=luma((p1*(256-ff)+p2*ff)*(gain/65536.f)+flash*(k==2?255.f:217.f));}
   }
  }
 }
};
extern "C" {
void* cairo_image_surface_create_for_data(B*,int,int,int,int);void* cairo_create(void*);void cairo_set_source_rgba(void*,double,double,double,double);void cairo_move_to(void*,double,double);void cairo_destroy(void*);void cairo_surface_destroy(void*);void cairo_surface_flush(void*);
void* pango_cairo_create_layout(void*);void pango_layout_set_markup(void*,const char*,int);void pango_cairo_show_layout(void*,void*);void g_object_unref(void*);void pango_layout_get_pixel_size(void*,int*,int*);
}
struct Font{int w,h;vector<B>a;};
map<string,Font> fonts;
Font& shape(string st,int px,int track,int font){
 string face=font==1?"Cormorant Garamond Bold":font==2?"Jost":"Jost Bold";
 string mark="<span font_desc=\""+face+" "+to_string(px)+"px\" letter_spacing=\""+to_string(track*1024)+"\">"+st+"</span>";
 Font &ft=fonts[mark];if(ft.w>0)return ft;
 int w=4800,h=512;vector<B> a(w*h);auto sf=cairo_image_surface_create_for_data(a.data(),2,w,h,w);auto ctx=cairo_create(sf);auto ly=pango_cairo_create_layout(ctx);
 pango_layout_set_markup(ly,mark.c_str(),-1);cairo_set_source_rgba(ctx,1,1,1,1);cairo_move_to(ctx,32,8);pango_cairo_show_layout(ctx,ly);cairo_surface_flush(sf);
 int x0=w,x1=0,y0=h,y1=0;for(int y=0;y<h;y++)for(int x=0;x<w;x++)if(a[y*w+x]){x0=min(x0,x);y0=min(y0,y);x1=max(x1,x);y1=max(y1,y);}
 if(x1>=w-1||x1<x0)throw runtime_error(mark);ft.w=x1-x0+1;ft.h=y1-y0+1;ft.a.resize(ft.w*ft.h);
 for(int y=0;y<ft.h;y++)memcpy(&ft.a[y*ft.w],&a[(y+y0)*w+x0],ft.w);g_object_unref(ly);cairo_destroy(ctx);cairo_surface_destroy(sf);return ft;
}
bool portraitOverlay = false;
void title(string st,F cx,F y,int px,int track,F op,int font=1,Col base=milk,F wipe=-1){
 if(op<=0 || !portraitOverlay)return;
 auto &ft=shape(st,px,track,font);
 int a=int(cx*2)-ft.w/2,b=int(y*2)-ft.h/2; if(a<0||a+ft.w>W||b<M||b+ft.h>=H-M)throw runtime_error(st);
 for(int j=0;j<ft.h;j++){F t=j/(F)ft.h;Col color=base*(1-.09f*t)+honey*(.052f+.026f*cosf(17*t));
  for(int i=0;i<ft.w;i++){
   F v=ft.a[j*ft.w+i]*(op/255);if(v<.001f)continue;
   F q=wipe>0?sat(1-abs(i/(F)ft.w-wipe)*9):0;
   over(a+i,b+j,color+milk*(q*.46),v);
  }
 }
}
void caption(string head,string sub,F v,F x=960,F y=821){
 if(v<.01f)return;
 title(head,x,y-49,62,11,v,2,honey);
 if(!sub.empty())title(sub,x,y+20,113,2,v,1,milk);
}
void sparks(F t,int count,F speed,F wind,F bright=1){
 for(int i=0;i<count;i++){int j=i*9;F z=frac(rnd(j+1)-t*speed*.025f),zz=.29f+z*2.9f;
 F x=(rnd(j+3)-.5f)*1.3f+.027f*sinf(t*.8f+rnd(j)*23)+wind*t;
 F y=frac(rnd(j+2)-t*.049f+.033f*sinf(t+rnd(j+4)*11))-.5f;
 Pair p=V{x,y*.8f,zz}.project(1750);
 F r=(.7f+rnd(j+6)*1.8f)/zz;
 F k=bright*(.2f+.8f*sq(sinf(t*1.4f+rnd(j+7)*18)))*s(0,.1,z)*s(1,.55,z);
 if(zz<.45f){glow(p,r*3.3,honey,.08*k,.2);}
 else{glow(p,r*3.2,amber,k*.13,2);glow(p,r,honey,k*.95f,.3);}
 }}
void space(F t,F fly,F power){
 #pragma omp parallel for schedule(static) num_threads(3)
 for(int j=M;j<H-M;j++)for(int i=0;i<W;i++){
  F px=(i-1920)/1920.f,py=(j-1080)/1080.f;
  F q=max(0.f,1-sq(px)-sq(py)),gas=sq(q)*(1+.24f*px);
  auto o=pix[j][i];o[0]=3+power*(6*q+15*gas);o[1]=2+power*(4*q+5*gas);o[2]=9+power*(14*q+19*gas);
 }
 for(int j=0;j<6300;j++){
  F z=frac(rnd(j*4)-fly),x=rnd(j*4+1)-.5f,y=rnd(j*4+2)-.5f;F a=t*.031;
  Pair p=V{x,y,z+.06f}.rotZ(a).project(1780);
  F v=sq(rnd(j*4+3));F l=power*(.2f+.5f*sq(sinf(t*.48f+j)))*v*s(1,.65,z);
  glow(p,.65+1.14f*v,honey*(.25f+v*.55f)+violet*.5f,l);
  if(v>.956)glow(p,6,honey,l*.15,7);
 }
}
void genesis(F t,bool closing=false){
 F u=closing?s(0,1.95,t):s(.1f,3.15,t),p=closing?1-u:u;
 space(t,t*.017f,closing?.8f:s(.25,2.4,t));
 Pair origin={960,540};
 F rad=closing?345*p+73:12+86*u;
 glow(origin,700,amber,.46*u,26);glow(origin,490,purple,.24*u,3);
 for(int j=0;j<25400;j++){
  F h=rnd(j*7+1),v=rnd(j*7+3),w=rnd(j*7+2),ff=rnd(j*7+4);
  F z=h*2-1,m=sqrtf(1-z*z);
  F a=v*tau+t*(.38f+.32f*w)+(1-u)*h*2;
  V r={m*cosf(a),z,m*sinf(a)};
  F size=rad*(1+.14f*sq(w));
  if(j%3){size*=.65f+1.5f*ff; r={cosf(a),.015f*(w-.5f),sinf(a)};r=r.rotX(.15f+(j%7)*.27f-.31f*t).rotZ(1.9f*h*(1-u)+.47f*t+(j%5)*.45f);}
  V x=r*size+V{0,0,1130}; Pair pt=x.project(1130);
  F power=.17f+.67f*w;
  glow(pt,.68f+ff, h<.82?honey:violet,power*(closing?1:s(.74,2.1,t))*.88f);
 }
 F b=closing?s(.35,1.92,t):s(.1,1.48,t);
 star(origin,.26f+2.7f*b,b*1.25f);glow(origin,rad*1.8f,milk,.92f*b,1);
 if(!closing)title("A  V I S I O N   O F   T H E   F U T U R E",960,838,53,4,s(.65,1.6,t)*s(3.61,3.01,t),2,honey);
}
void planet(Pair p,F rad,B *image,F spin,F hue,F k){
 // Phong rim and occlusion, with a moving cloud field
 F ax=p.x*2,ay=p.y*2,R=rad*2;
 if(ax<-R||ay<-R||ax>W+R||ay>H+R)return;
 int x0=max(0,(int)(ax-R)),x1=min(W-1,(int)(ax+R)),y0=max(M,(int)(ay-R)),y1=min(H-M-1,(int)(ay+R));
 if(rad>6)glow(p,rad*1.51f,violet,.13f*k,0);
 for(int j=y0;j<=y1;j++){F y=(j-ay)/R;
 for(int i=x0;i<=x1;i++){F x=(i-ax)/R,h=1-y*y-x*x;if(h<0)continue;
  F z=sqrtf(h),tx=x*cosf(spin)+z*sinf(spin);
  int u=357+195*tx,v=577+y*144;const B *px=image+3*(u+v*IW);
  F key=sat(.3f*z-.86f*y-.55f*x),limb=sq(1-z),power=.26f+.97f*key;
  Col c=Col{px[0]*(.7f+hue*.43f),float(px[1]),px[2]*(1.27f-.4f*hue)}*power+amber*(limb*key*1.45f)+violet*(.29f*limb);
  over(i,j,c,k);
 }}
 if(rad>7){glow(p+Pair{-.47f,-.86f}*rad,rad*.44f,honey,k*.75f,7);}
}
void futures(F t,bool join){
 F u=join?1-s(0,2.0,t):s(0,2.3,t);
 space(t,join?-t*.095f:t*.13f,.91);
 F sc=.1f+u*1.8f;
 B *im=plate("worlds");
 for(int j=999;j>=0;j--){
  F r=.044f+.97f*rnd(j*4+2);
  F a=j*2.399963f+.45f*t+r*3.5f;
  F h=1.08f+4.5f*j/1000.f;
  V v=V{r*cosf(a)*h,r*sinf(a)*h*(.59f+.12f*cosf(t)),0}*sc+V{0,0,h+1.1f-1.405f*u+.05f*cosf(t+j)};
  Pair p=v.project();F R=1+(.22f+u*.78f)*34.f/v.z;
  planet(p,R,im,t*.18f+j*.6f,rnd(j+8),.88);
  if(join)line(p,p+((p-Pair{960,540})*(.036f+.17f*(1-u))),1.2f,honey,.66f);
 }
 if(join)for(int i=0;i<7600;i++){
  F a=t*.41f+tau*rnd(i*4);F r=frac(rnd(i*4+1)-t*.66f);Pair p=Pair{960,540}+Pair{cosf(a+r),.65f*sinf(a+r)}*(r*r*1600);
  glow(p,.7+1.27f*rnd(i*4+2),i%3?honey:violet,.69);
 }
 star({960,540},.86f+3*(1-u),.8);glow({960,540},730,amber,.36,8);
}
void storm(F t){
 F f=.32f*expf(-sq((t-.66f)/.12f))+.17f*expf(-sq((t-.89f)/.075f))+.2f*expf(-sq((t-2.1f)/.28f));
 Cam c("storm",1.035f+.055f*t,.485f+.021f*t,.48f);c.paint(.8f,f);
 for(int j=0;j<2180;j++){
  F k=rnd(j*7+1),a=k*k*1.37f+.48f;F y=frac(rnd(j*7)+a*t*1.22f),x=frac(rnd(j*7+2)-.133f*a*t+.03f*sin(t*1.85f));
  Pair p={x*2080-80,y*1150-60};line(p,p+Pair{4,-24}*a,.41f+.44f*k,milk,.088f*a+.061f*f);
 }
 if(f>.06){Pair p=c.xy(.71,.20);for(int j=0;j<53;j++){Pair q=p+Pair{rnd(j*2+1)*18-10,rnd(j*2)*8};line(p,q,.9f,milk,2.9*f);glow(p,12,violet,.4*f);p=q;}}
}
void fire(Pair source,F t,int n,int offset,F amt){
 star(source,amt*(1.5f+.38f*cosf(49*t)+.26f*sinf(12*t)),1.2f);
 for(int j=0;j<n;j++){
  int i=(j+offset)*7;F a=rnd(i)*tau,life=.29f+.72f*rnd(i+1),u=frac(t/life+rnd(i+2)),k=amt*.52f*(.35f+1.3f*rnd(i+4)),v=u*life;
  V vec={cosf(a)*650,-490*sinf(a),355*(rnd(i+3)-.45f)};
  auto pos=[=](F time){return source+Pair{vec.x*time,vec.y*time+770*time*time}*(k*1000/(1000+vec.z*time));};
  F pwr=(1-u);auto p=pos(v);glow(p,6*amt,amber,pwr*.28f);
  line(p,pos(v+.027f),1.85f*amt,Col{255,220-136*u,150-130*u},pwr*1.66f);
 }
}
// Each particle is a rotating, cambered fan leaf viewed in perspective.
void leaves(F t,int n,int seed,bool sails=false){
 for(int i=0;i<n;i++){int j=seed+i*13;
  F z=3900-3380.f*i/n,x=(frac(rnd(j+1)+t*.062f)-.5f)*2,y=(frac(rnd(j+2)+t*.092f)-.5f);
  V center={x*z,y*z,z};
  if(sails){
   F u=t*.3f+tau*rnd(j+2),r=1100+rnd(j)*450;
   center=V{cosf(u)*r,0,sinf(u)*r}.rotX(.23f).rotZ(-.34f)+V{369,16,1830};
   if(center.z>1825)continue;
  }
  F a=t*(.61f+rnd(j+3))+j,b=t*(1.05f+rnd(j+6))+j*2.3f;
  F R=sails?12+rnd(j)*26:3+rnd(j)*10;
  Pair p=center.project();if(p.x< -60||p.x>1980||p.y< -60||p.y>1140)continue;
  F spec=sq(sq(sq(cosf(a))));
  auto point=[&](F h,F f){F rad=R*(1-.17f*expf(-sq(h*6))+.04f*cosf(h*31));V v=V{sinf(h)*rad*f,-cosf(h)*rad*f,.26f*h*h*rad*f};return (center+v.rotY(a).rotX(b).rotZ(a*.8f)).project();};
  int st=max(5,(int)(R*2*1400/center.z));
  for(int j1=-st;j1<=st;j1++){F h=j1*1.15f/st;Col col=sails?Col{234,140,46}:Col{234,131,191};
    Pair q=point(h,1);line(p,q,.9f,col,.142f+.136f*spec+.075f*cosf(h*33));
    glow(q,1.2f,honey,.28f);
  }
  if(spec>.48f)star(p,(sails?.16f:.063f)*1400/center.z,spec*.72f);
 }
}
void birds(F t,int n,F cx,F cy){
 for(int j=0;j<n;j++){F sc=.73f+rnd(j)*1.52f,phase=j*2.4f+t*(4.8f+rnd(j)*3.2f);
  Pair p={cx+rnd(j*3+2)*379+t*107*sc,cy+.14f*j*j+34*cosf(j+1.16f*t)-t*14};
  for(int a:{-1,1}){Pair last=p;for(int l=1;l<13;l++){F x=l/12.f;Pair q=p+Pair{x*a*6.f*sc,(sinf(phase-.68f*x)*x*4.8f-sinf(x*pi)*1.63f)*sc};line(last,q,(1.8f-.98f*x)*sc,milk,.42f);last=q;}}
 }}
void emblem(F time,F alpha){
 for(int j=0;j<5200;j++){
  F a=tau*j/5200+tanhf(.42f*time)*2.05f, r=1+.015f*(2*rnd(j+13)-1);
  Pair q={960+164*r*cosf(a),289+61*r*sinf(a*2)};
  F v=.35f+.65f*sq(sq(cosf(a-time*1.1f)));
  glow(q,.87f+1.13f*rnd(j+19),honey,alpha*v*.62f);
  if(j%9==0)glow(q,19,amber,.044f*alpha*v,5);
 }
 F a=time*1.1f;star({960+164*cosf(a),289+61*sinf(a*2)},.59f,alpha*.8f);
}
void titles(F t){
 space(t,t*.009f,1);sparks(t,610,.77f,.008f,.61f);
 F a=s(0,1,t);emblem(t,a);
 glow({960,555},930,amber,.125f,4,.39f);glow({960,568},720,violet,.113f,3,.037f);
 title("SOVEREIGN Ω",960,495,248,21,a,1,Col{255,219,153},(t-1)*.44);
 title("v8.8.8",960,614,66,15,s(.23,1.3,t),2,honey);
 title("A CIVILIZATION OF POSSIBILITY",960,720,64,14,s(.54,1.7,t),2,milk);
 title("One Genesis. Infinite Evolution.",960,859,99,1,s(1.4,2.3,t),1,honey);
}
void frame(F index){
 F t=index/24.f;F fade=1, flash=0;
 if(t<3.75f){
   genesis(t);
   flash=.41f*s(3.4,3.76,t);
   fade=s(0,.63f,t);
 }else if(t<8.25f){
   F u=(t-3.75f)/4.5f;
   Cam c("cub",1.012f+.205f*u,.496f-.042f*u,.491f-.019f*u);
   c.paint();sparks(t-3.75f,450,.92f,-.024f,.75f);
   Pair p=c.xy(.258,.594);F b=.64f+.2f*sinf(5*t);
   star(p,.81f+b*.37f,b);glow(p,170,honey,b*.45,3);
   for(int j=0;j<300;j++){F a=t*.93f+j*2.4f,x=(26+18*rnd(j)),y=sinf(a)*x;
    auto o=V{cosf(a)*x,0,y}.rotX(.17f+j%2*.43f).rotZ(-.32f);
    glow(p+Pair{o.x,o.y},1.78f,honey,.74);}
   for(auto eye:{c.xy(.511,.395),c.xy(.717,.329)})glow(eye,6+b*5,honey,b*.84f);
   flash=.35f*s(.14,0,u)+.46f*s(.91,1,u);
 }else if(t<10.75f){
   futures(t-8.25f,false);flash=.26f*s(8.67,8.22,t);
 }else if(t<15){
   F u=(t-10.75f)/4.25f;
   Cam c("worlds",1.004f+.144f*u,.50f,.491f-.043f*u);c.paint(1,0,.86);
   star(c.xy(.517,.208),2.86,.65f+.26f*cosf(t*3));
   sparks(t-10.75,1104,1.7f,.018f,.77f);
   for(int j=0;j<46;j++){F f=frac(t*.44f+j*.217f);Pair a=c.xy(.518,.207);
   Pair p=a+Pair{(rnd(j*4)-.5f)*2700,86+rnd(j*4+1)*600}*(f*f);
   glow(p,1+f*3,honey,.61f);}
   caption("CHRONOS  ∞","A Thousand Possible Futures",s(0,.18,u)*s(1,.85,u),960,854);
   fade=1-.62f*s(.86f,1,u);
 }else if(t<18.25f){
   storm(t-15);fade=1-.94f*s(17.6,18.25,t);
 }else if(t<22.58f){
   F u=(t-18.25f)/4.33f;
   Cam c("orchard",1.182f-.167f*u,.56f-.056f*u,.476f+.008f*u);c.paint(1,0,.47);
   star(c.xy(.626,.24),2.1f,1.21f-.56f*u);
   for(int j=0;j<470;j++){
    F y=rnd(j*3+2);Pair p=c.xy(.635f+(rnd(j*3+1)-.5f)*(.08f+.135f*y),.628f+.193f*y);
    glow(p,2+7*y,milk,.62f*sq(sinf(t*4.8f+j)),2,.26);}
   birds(t-18.25,12,-110,340);sparks(t,390,1.4f,-.001,.74);
   title("Ω ALPHA",351,858,72,14,s(.0,.22,u)*s(1,.84,u),2,honey);
   fade=s(18.2,18.81,t);
 }else if(t<27.17f){
   F u=(t-22.58f)/4.59f;
   Cam c("lab",1.269f-.217f*u,.56f-.052f*u,.519f-.047f*u);c.paint(1,0,.91f);
   Pair o=c.xy(.715,.695);
   for(int j=0;j<77;j++){F f=j/76.f;Pair a=c.xy(.358+.473f*f,.65-.42f*sinf(f*1.9f)+.12f*sq(f));
    F g=frac(u*2.2f-f*.3f);Pair p=o+(a-o)*g;
    glow(p,3,honey,s(0,.32,g)*s(1,.64,g)*.39f);
   }
   F scan=frac(u*1.34f);Pair hot=c.xy(.391f+.387f*scan,.586f-.22f*scan);
   star(hot,.62f+1.24f*sinf(scan*pi),.82f*s(0,.11,scan)*s(1,.76,scan));
   sparks(t-22.58f,310,.56f,.029,.54);
   caption("FRONTIER Ω ALPHA","Mine the Frontier.",s(.02,.21,u)*s(.96,.8,u),960,851);
 }else if(t<30.5f){
   F u=(t-27.17f)/3.33f;
   Cam c("night",1.014f+u*.21f,.498f+u*.047f,.49f+.025f*u);
   c.paint(.65f+.35f*u);
   for(int i=0;i<360;i++){
    F x=rnd(i*2),y=.54f+.381f*rnd(i*2+1);if(abs(x-.52)<.081f)continue;
    F a=s(0,.181f,u-.77f*(1-y+x*.45f));glow(c.xy(x,y),.82f+rnd(i+12)*4,honey,.89f*a,3);
   }
   for(int j=0;j<4;j++)curved(c.xy(.831,.33),c.xy(.66,.69),c.xy(.38,.529),c.xy(.372,.71),u*2.6f-j*.32f,1.72f,.82f);
   for(int j=0;j<4;j++)curved(c.xy(.372,.71),c.xy(.373,.784),c.xy(.281,.789),c.xy(-.05,1.1),u*2.6f-j*.32f-1,1.76f,.78f);
   star(c.xy(.81,.33),1.65f,.72f);
 }else if(t<36){
   F u=(t-30.5f)/5.5f;
   Cam c("factory",1.15f-.135f*u,.465f+.037f*u,.421f+.073f*u);
   c.paint(1,0,.85);
   fire(c.xy(.49f,.348f),t,248,24,.84f);fire(c.xy(.622f,.643f),t,114,901,.46f);
   caption("AUTOGENESIS Ω","Capture the Exponential.",s(.07,.22,u)*s(.98,.84,u),960,850);
   fade=1-s(.923,1,u)*.78f;
 }else if(t<38.125f){
   futures(t-36,true);flash=.48f*s(37.83,38.125,t);
 }else if(t<42.875f){
   F u=(t-38.125f)/4.75f;
   Cam c("archive",1.022f+.232f*u,.5f,.503f);c.paint(1,0,.91f);
   for(int j=0;j<3;j++)curved(c.xy(.12,.165),c.xy(.273,.378),c.xy(.468,.164),c.xy(.77,.329),u*1.56f-.159f*j,1.4f,.77f);
   sparks(t-38,380,.53f,.015f,.6f);F b=(1+sinf(5*t))*.5f;
   Pair o=c.xy(.501,.51);star(o,1.13f,.6f+.2f*b);glow(o,86,honey,.2*b,1);
   F op=s(.02,.17,u)*s(.988,.815,u);title("CRYPTOGENESIS Ω",960,745,57,12,op,2,honey);title("Beyond Quantum Resistance.",960,813,93,2,op);title("Toward Superintelligent Cryptographic Resilience.",960,876,84,1,s(.15,.31,u)*op);
   flash=.48f*s(.114,0,u);
 }else if(t<46.21f){
   F u=(t-42.875f)/3.335f;
   Cam c("family",1.118f-.11f*u,.494f,.5f-.031f*u);
   c.paint();leaves(t-42.875f,110,17);star(c.xy(.828f,.311f),1.92f,.71f+.18f*u);
   birds(t-42.875,9,884,269);
 }else if(t<48.71f){
   F u=(t-46.21f)/2.5f;
   Cam c("city",1.021f+.226f*u,.505f+.066f*u,.492f-.043f*u);c.paint(1,0,.67f);
   leaves(t-41,91,821);star(c.xy(.715f,.261f),1.97f,.89f);
   birds(t-46.21,16,412,298);
   for(int j=0;j<4;j++)curved(c.xy(.496,.91),c.xy(.257,.724),c.xy(.21,.73),c.xy(.35,.656),u*2.13f-j*.195f,1.4f,.8f);
   title("CIVILIZATION TRANSCENDENCE Ω",960,861,66,11,s(0,.22,u)*s(.998,.818,u),2,milk);flash=.41f*s(.884,1,u);
 }else if(t<52.333f){
   F u=(t-48.71f)/3.624f;
   Cam c("sun",1.221f-.21f*u,.425f+.08f*u,.478f+.031f*u);
   c.paint(1,0,.69f);
   star(c.xy(.724,.399),3.15f,.85f+.15f*cosf(t*3));
   leaves(t-48.71f,57,1241,true);sparks(t-48.71f,580,1.36f,.043f,.82f);
   for(int j=0;j<3;j++)curved({-70,794.f+34*j},{710,689},{1420,432},{2100,-40},u*1.9f-j*.171f,1.4f,.62f);
   title("Compound the Future.",960,870,125,2,s(.033,.22,u)*s(.98,.84,u));flash=.37f*s(.11,0,u);
 }else if(t<54.8f){
   F u=(t-52.333f)/2.467f;
   Cam c("eye",1.08f+.51f*u,.486f-.01f*u,.456f-.026f*u);
   c.paint();Pair p=c.xy(.46,.397);star(p,1.35f,.51f+.34f*u);
   for(int j=0;j<3800;j++){
    F r=rnd(j*3)*138*c.z,a=(r*.048f+t*1.24f+(j%2)*pi+.42f*rnd(j*3+1));
    F x=cosf(a)*r,y=sinf(a)*r*.28f;
    glow(p+Pair{x*.93f+y*.37f,y*.93f-x*.37f},1.09f+rnd(j+300),j%3?honey:violet,.5f*(1-r/(144*c.z)));}
   fade=1-s(.79,1,u);
 }else {
   titles(t-54.8f);fade=s(54.8,55.35,t)*s(61.9,60.5,t);
 }
 if(fade<.9999f||flash>.001f){
  #pragma omp parallel for schedule(static) num_threads(3)
  for(int y=M;y<H-M;y++){auto *d=pix[y][0];for(int i=0;i<3*W;i++)d[i]=luma(d[i]*fade+flash*244);}
}
}

// The portrait edit samples the same shots on a second timeline. Keep the
// little leaf, the witnesses to the city and the cub inside the narrow frame.
struct Take {F in,src0,src1,x0,x1;};
const Take shots[]={
 {0,.43,3.47,960,960}, {1.79,3.84,8.04,1100,1020},
 {4.78,8.26,10.72,960,960}, {6.18,10.78,14.82,958,960},
 {8.26,15,18.15,1223,1330}, {10.54,18.39,22.53,1410,1501},
 {13.90,22.65,26.99,1088,1261}, {16.79,27.18,30.46,731,874},
 {17.98,30.53,35.84,989,950}, {19.57,38.31,42.79,960,961},
 {20.97,42.90,46.18,580,592}, {22.94,46.21,48.65,1345,1419},
 {23.96,48.78,52.28,1570,1490}, {26.55,52.34,54.74,913,886},
 {28.58,54.81,60.56,960,960}, {34,0,0,0,0}
};
void mobile(int f,bool preview=false){
 F t=f/24.f;
 int n=0;
 while(shots[n+1].in<=t)n++;
 auto a=shots[n];F u=(t-a.in)/(shots[n+1].in-a.in);
 F x=mix(a.x0,a.x1,.4f*u+.6f*s(0,1,u));
 int left=roundf(2*x)-522;
 if(left<0||left+1044>3840)throw logic_error("crop");
 portraitOverlay=false;
 frame(mix(a.src0,a.src1,u)*24);
 portraitOverlay=true;
 auto heading=[&](string copy,F y,int px,int tracking,F op,int font=1,Col c=milk){
  if(shape(copy,px,tracking,font).w>958)throw logic_error("text too wide: "+copy);
  title(copy,x,y,px,tracking,op,font,c);
 };
 F vis=s(0,.16f,u)*s(1,.86f,u);
 if(n==0)heading("A VISION OF THE FUTURE",812,39,5,vis,2,honey);
 if(n==3)heading("CHRONOS  ∞",799,83,8,vis,1,milk);
 if(n==6){heading("FRONTIER Ω ALPHA",757,48,6,vis,2,honey);heading("Mine the Frontier.",822,90,0,vis);}
 if(n==14){
  F k=s(0,.18,u);
  heading("SOVEREIGN Ω",488,125,3,k,1,honey);
  heading("v8.8.8",570,51,9,k,2,honey);
  heading("A CIVILIZATION",680,48,7,k,2);
  heading("OF POSSIBILITY",725,48,7,k,2);
  heading("One Genesis.",822,66,1,s(.22,.36,u));
  heading("Infinite Evolution.",863,66,1,s(.38,.51,u));
 }
 F end=s(33.87f,32.87f,t);
 if(end<1)for(int y=M;y<H-M;y++)for(int j=left;j<left+1044;j++)for(auto &v:pix[y][j])v*=end;
 if(preview)printf("P6\n1044 1856\n255\n");
 for(int j=M;j<H-M;j++)if(fwrite(&pix[j][left][0],1,1044*3,stdout)!=1044*3)exit(3);
}
int main(int argc,char**argv){
 if(argc==2){int f=stoi(argv[1]);if(f<0||f>=816)return 2;mobile(f,true);return 0;}
 for(int t=0;t<816;t++){mobile(t);if(t%120==0)cerr<<"frame "<<t<<" of 816"<<endl;}
}
