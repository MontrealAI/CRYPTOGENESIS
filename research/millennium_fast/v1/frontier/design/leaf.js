;(()=>{
'use strict';
// One hundred radial tracks. Year y occupies ring y mod 10 in track floor(y/10).
const elem=k=>document.getElementById('ginkgo-'+k),paper=elem('canvas'),scene=paper.getContext('2d'),
 art=document.createElement('canvas'),ink=art.getContext('2d'),picker=elem('path'),dial=elem('year'),
 words={fast:'Fast takeoff|Décollage rapide',monthly:'Monthly size check|Contrôle mensuel de taille',persistent:'Stop at first refusal|Arrêt au premier refus',loss:'Archive lost|Perte des archives',empty:'Zero demand|Demande nulle'};
const PI=Math.PI,{sin,cos,abs,exp,pow,min,max,round,floor}=Math;
let chosen='fast',activeYear=0,ready=false,points=[],activation=0,layer=1,drawn=0,last='';
function pos(u,r){
 const v=u*2-1,d=abs(v),a=v*(1.29+.115*r)+.032*sin(PI*r)-.034;
 const crease=1-.305*exp(-pow(v/.049,2))-.056*exp(-pow((v+.475)/.023,2))-.042*exp(-pow((v-.643)/.026,2));
 const lace=1+.022*cos(20*v+2)+.011*sin(52*v)+.008*cos(105*v)+.004*cos(187*v+.4);
 const span=r*(1+(crease*lace-1)*r*.91);
 const h=span*(1+.038*v+.03*sin(6*v)-.07*d*d*d);
 const x=602+555*h*sin(a)+10*sin(v*7)*r*(1-r)-8*sin(PI*r);
 const y=745-670*h*cos(a)-17*sin(PI*d)*r-67*pow(d,3)*r;
 return [x,y];
}
function begin(c=ink){c.beginPath()}
function stroke(color,w,c=ink){c.lineWidth=w;c.strokeStyle=color;c.stroke()}
function thread(u,start,end,color,w,bend=0){
 begin();for(let j=0;j<=44;j++){const f=j/44,r=start+(end-start)*f;
 const xy=pos(u+bend*f*f,r);if(j)ink.lineTo(...xy);else ink.moveTo(...xy)}
 stroke(color,w);
}
function edge(a,b,r,color,w){
 begin();for(let i=0;i<=840;i++){const xy=pos(a+(b-a)*i/840,r);if(i)ink.lineTo(...xy);else ink.moveTo(...xy)}
 stroke(color,w);
}
function disc(x,y,r,color,c=ink){begin(c);c.arc(x,y,r,0,2*PI);c.fillStyle=color;c.fill()}
function ring(x,y,r,color,w){begin();ink.arc(x,y,r,0,2*PI);stroke(color,w)}
function star(x,y,r,h,color){
 begin();ink.moveTo(x,y-h);ink.quadraticCurveTo(x,y,x+r,y);ink.quadraticCurveTo(x,y,x,y+h);
 ink.quadraticCurveTo(x,y,x-r,y);ink.quadraticCurveTo(x,y,x,y-h);ink.fillStyle=color;ink.fill();
}
function rad(x,y,r,color){const g=ink.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,color);g.addColorStop(1,'rgba(25,10,35,0)');ink.fillStyle=g;ink.fillRect(x-r,y-r,2*r,2*r)}
function outline(){
 begin();ink.moveTo(...pos(0,0));
 for(let j=1;j<=60;j++)ink.lineTo(...pos(0,j/60));
 for(let j=1;j<=900;j++)ink.lineTo(...pos(j/900,1));
 for(let j=60;j>=0;j--)ink.lineTo(...pos(1,j/60));ink.closePath();
}
function dataPos(y,m,offset=0){
 const j=floor(y/10),i=y%10;
 return pos((j+.5)/100,.153+.0815*(i+.033+((m+.5+offset)/12)*.93));
}
function engraved(values){
 const c=ink;let seed=38153471;
 function random(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
 c.setTransform(layer,0,0,layer,0,0);c.clearRect(0,0,1200,1000);c.lineCap='round';
 rad(620,438,575,'#5126566e');rad(587,709,312,'#7d476931');
 // The rings and fluting are ornamental. Only the detached dashes encode data.
 for(const r of [391,431,437])ring(595,493,r,'#e4ba7739',r===431?1.15:.67);
 for(let j=0;j<240;j++){
  const s=j*PI/120,r=437,L=j%30===0?19:j%5===0?10:4;
  begin();c.moveTo(595+cos(s)*r,493+sin(s)*r);c.lineTo(595+cos(s)*(r+L),493+sin(s)*(r+L));stroke('#efd19d54',j%30===0?1.4:.65);
 }
 for(let j=0;j<350;j++){
  const x=55+random()*1090,y=33+random()*897;
  if((x-600)**2+(y-465)**2>258000&&random()<.78)continue;
  disc(x,y,.29+random()*.9,random()<.5?'#feebbf82':'#b998d49a');
 }
 for(const [x,y,s] of [[157,243,7],[1041,262,8],[275,799,8],[896,811,6],[597,129,7]]){
  ring(x,y,s*1.9,'#c398695f',.8);star(x,y,s,2*s,'#efcf90');rad(x,y,s*5,'#dfb15c44');
 }
 const rim=c.createLinearGradient(85,268,1090,519);
 rim.addColorStop(0,'#9b6832');rim.addColorStop(.23,'#e7c383');rim.addColorStop(.38,'#fff4c1');
 rim.addColorStop(.69,'#996343');rim.addColorStop(.94,'#ede2be');rim.addColorStop(1,'#d2944e');
 // Curved petiole, engraved before the blade.
 for(let i=-6;i<=6;i++){
  begin();c.moveTo(601+i*1.8,738);c.bezierCurveTo(625+i*1.8,843,487+i*.6,864,505+i*.55,951);
  stroke(i===-5||i===1?'#ffe3ad':i<0?'#bd8f50':'#73442f',1.6);
 }
 star(505,949,6.5,14,'#d6ad72');disc(506,949,1.8,'#fff8dc');
 outline();const shadow=c.createRadialGradient(640,778,21,620,735,680);
 shadow.addColorStop(0,'#9f714f');shadow.addColorStop(.19,'#4e2d41');shadow.addColorStop(.68,'#231629');shadow.addColorStop(1,'#4c2845');
 c.fillStyle=shadow;c.fill();c.save();c.clip();
 const bright=values.filter(x=>x>0).length;
 if(bright>0)rad(531,352,464,'rgba(221,148,48,'+(.12*bright/12000)+')');
 for(let k=0;k<100;k++){
  const u=(k+.5)/100,Y=k*10,mass=values.slice(k*120,k*120+120).filter(v=>v>0).length/120;
  const glow=.5+.5*cos(k*.97+2.3*sin(k/21))**3;
  const lit=mass>.5;
  // Fine hatching, pale ridges and forked tertiary veins.
  for(let h=-4;h<=4;h++){
   const x=u+h*.00105;
   const shade=lit?'rgba(218,143,51,'+(.15+.13*glow+.085*cos(h*.7))+')':'rgba(148,98,195,'+(.14+.12*glow+.05*cos(h*.7))+')';
   thread(x,random()*.03,1.01,shade,.66+random()*.4);
  }
  thread(u-.0048,0,1.003,lit?'#f1c36a7f':'#bf98d07a',.9);
  thread(u-.0042,0,1.003,'#120d1c88',1.2);
  for(let j=0;j<3;j++){
   const start=.085+j*.25+random()*.10,end=.7+.32*random();
   for(const sign of [-1,1])thread(u,start,end,lit?'#dcaf646b':'#a587cb60',.68,sign*.0047);
  }
  for(let j=0;j<8;j++){
   const r=.19+.78*random(),xy=pos(u+(random()-.5)*.009,r);
   disc(...xy,.26+.59*random(),lit?'#ffeaa1a3':'#c094e29d');
  }
  if(k%10===0)thread(k/100,0,1,rim,1.35);
  for(let i=0;i<10;i++)points[Y+i]=dataPos(Y+i,5.5);
 }
 // A low-frequency glow under each track, then precisely one dash per calendar month.
 for(let k=0;k<100;k++){
  const amount=values.slice(k*120,k*120+120).filter(x=>x>0).length/120;
  const u=(k+.5)/100;
  thread(u,.125,.986,'rgba(255,180,49,'+(.09*amount)+')',6.5);
 }
 for(let y=0;y<1000;y++){
  for(let m=0;m<12;m++){
   const live=values[y*12+m]>0,a=dataPos(y,m,-.325),b=dataPos(y,m,.325);
   const val=(1+sin(y*1.39+m*.13+cos(y*.021)*2))/2;
   begin();c.moveTo(...a);c.lineTo(...b);
   stroke(live?(val>.7?'#fff5bd':val>.34?'#ffcf68':'#e6a94f'):(val>.55?'#bca3e8':'#9475b4'),1.01+(y%10)*.135);
  }
 }
 c.restore();
 for(const side of [0,1])thread(side,0,1,rim,2);
 edge(0,1,1,rim,2.2);edge(0,1,.991,'#e6c58d8e',.84);
 for(let i=0;i<=100;i++){
  const xy=pos(i/100,1);
  if(i%10===0){disc(...xy,3.4,'#74432e');disc(...xy,2.4,'#ffe1a0')}
  else disc(...xy,.85,'#efcb93');
 }
 rad(601,731,105,'#ffca6a68');star(602,740,9,18,'#ffe1a8');
}
function draw(){
 if(!ready)return;
 const x=points[activeYear][0],y=points[activeYear][1];
 scene.setTransform(1,0,0,1,0,0);
 scene.clearRect(0,0,paper.width,paper.height);scene.drawImage(art,0,0);
 scene.setTransform(layer,0,0,layer,0,0);
 begin(scene);scene.arc(x,y,30,0,2*PI);stroke('#291b30',5,scene);stroke('#fff2c9',2.75,scene);
}
function year(n){
 if(!ready)return;
 activeYear=max(0,min(999,n));dial.value=activeYear+2027;
 const m=dataset[chosen].onchain.slice(activeYear*12,activeYear*12+12);
 const yearNum=String(activeYear+2027),count=m.filter(v=>v>0).length,total=m.reduce((s,x)=>s+x,0);
 elem('date').textContent=yearNum;
 elem('ticks').replaceChildren(...m.map(v=>{const dot=document.createElement('i');if(v>0)dot.className='ginkgo-lit';return dot}));
 const note=tr('Months with settlement|Mois avec règlement')+'  '+count+'/12   ·   '+fmt(total)+(total===1?tr(' settlement| règlement'):tr(' settlements| règlements'));
 elem('detail').textContent=note;
 dial.setAttribute('aria-valuetext',yearNum+' · '+note);
 draw();
}
function render(){
 if(!ready)return;
 const width=paper.clientWidth;if(!width)return;
 const size=max(1200,min(2400,round(width*min(3,window.devicePixelRatio||1)*1.65)));
 if(last===chosen&&drawn===size)return;
 drawn=size;last=chosen;layer=size/1200;
 paper.width=art.width=size;paper.height=art.height=round(size*5/6);
 engraved(dataset[chosen].onchain);draw();
}
function set(){
 const count=dataset[chosen].onchain.filter(x=>x>0).length;
 elem('total').textContent=fmt(count);
 elem('denominator').textContent='/ '+fmt(12000);
 elem('result').textContent=tr('months with on-chain settlement|mois avec règlement sur chaîne');
 paper.setAttribute('aria-label',tr('Ginkgo leaf|Feuille de ginkgo')+' · '+tr(words[chosen])+' · '+fmt(count)+' / '+fmt(12000)+' '+elem('result').textContent);
 render();year(activeYear);
}
function language(){
 const t=(k,s)=>elem(k).textContent=tr(s);
 elem('title').innerHTML=tr('A thousand years <em>in one leaf.</em>|Mille ans <em>dans une feuille.</em>');
 t('reading','Follow the veins from left to right. Each spans a decade, from stem to rim. Twelve marks make one modeled year.|Suivez les nervures de gauche à droite. Chacune couvre une décennie, de la tige au bord. Douze traits forment une année simulée.');
 t('label','Scenario|Scénario');t('gold','At least one settlement|Au moins un règlement');t('cool','No settlement|Aucun règlement');
 t('hint','Touch a vein or move the slider to read one year.|Touchez une nervure ou déplacez le curseur pour lire une année.');
 dial.setAttribute('aria-label',tr('Year in this leaf|Année sur la feuille'));
 picker.replaceChildren(...Object.entries(words).map(([k,v])=>new Option(tr(v),k,false,k===chosen)));
 if(ready)set();
}
function selectPoint(e){
 if(!ready)return;
 const rect=paper.getBoundingClientRect(),x=(e.clientX-rect.left)*1200/rect.width,y=(e.clientY-rect.top)*1000/rect.height;
 let idx=-1,best=55*55;
 for(let i=0;i<1000;i++){
  const a=points[i],d=(a[0]-x)**2+(a[1]-y)**2;
  if(d<best){best=d;idx=i}
 }
 if(idx>=0&&idx!==activeYear)year(idx);
}
function load(){
 if(typeof dataset==='undefined'||!dataset){requestAnimationFrame(load);return}
 ready=true;picker.disabled=dial.disabled=false;set();
}
picker.disabled=dial.disabled=true;
picker.onchange=()=>{chosen=picker.value;set()};
dial.oninput=()=>year(+dial.value-2027);
paper.addEventListener('pointerdown',selectPoint);
paper.addEventListener('pointermove',e=>{if(e.buttons===1)selectPoint(e)});
new MutationObserver(language).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
new ResizeObserver(()=>{cancelAnimationFrame(activation);activation=requestAnimationFrame(render)}).observe(paper);
language();load();
})();
