'use strict';
// Fixed, auditable intervention points. Never interpolate outside data into code.
const fs=require('node:fs'),p=require('node:path'),crypto=require('node:crypto');
const sha=x=>crypto.createHash('sha256').update(x).digest('hex');
const pins={
 'century/model.js':'5c003f7e2f26db3e3471a65185f8b613a7632c5e8b525a12dbfa4017c704e64e',
 'century/games/policy.js':'4b41004bd658719178c08d7ffe7adf5deb2d67f55bc7364bf65b848e97a48713',
 'horizon.js':'2ac8bf2dd31fe7d0bc2a0a50a1aca0495a3b9594f4528da421845f6e4fb18c55'
};
const edits={
 'century/model.js':[
  ['const verified=P.safe','const verified=z.frame(q)&&P.safe'],
  ['function run(input={})','function run(input={},at)'],
  ['for(let t=0;t<1200;t++){','for(let t=0;t<1200;t++){\n  const z=at(t);'],
  ['const opportunity=floor(demandCurve','const originalOpportunity=floor(demandCurve'],
  ['const rival=max(32000','const opportunity=z.opportunity(originalOpportunity);\n  const rival=max(32000'],
  ['const cost=max(12000,54000-floor(39000*(intelligence-1)/(intelligence+4)));','const cost=z.cost(max(12000,54000-floor(39000*(intelligence-1)/(intelligence+4))));'],
  ['const budget=min(buyers,opportunity*75000);','const budget=min(buyers,z.demand(opportunity*75000));'],
  ['floor(opportunity*w/100*trust/10000):0','min(floor(opportunity*w/100),z.demand(floor(opportunity*w/100*trust/10000))):0'],
  ['plant:plants*10,compute:floor(compute*intelligence/2)','plant:z.plant(plants*10),compute:z.compute(compute*intelligence)'],
  ['floor(energy*c.power/100),materials','z.energy(floor(energy*c.power/100)),materials'],
  ['ceil(target/10)-plants','z.plantsNeeded(target)-plants'],
  ['ceil(target*2/intelligence)-compute','z.computeNeeded(target,intelligence)-compute'],
  ['target-energy-pipeline[2]','z.energyNeeded(target)-energy-pipeline[2]'],
  ['(cost-max(12000,54000-floor(39000*intelligence/(intelligence+5))))','(cost-z.cost(max(12000,54000-floor(39000*intelligence/(intelligence+5)))))']
 ],
 'horizon.js':[
  ['const verified=P.safe','const verified=z.frame(q)&&P.safe'],
  ['observe=null,procure=null){','observe=null,procure=null,at){'],
  ['for(let t=1200;t<12000;t++){','for(let t=1200;t<12000;t++){\n  const z=at(t);'],
  ['const opportunity=max(0,floor(r.opportunity*','const opportunity=z.opportunity(max(0,floor(at.unscaledOpportunity*'],
  ['*technologyScale/10000));','*technologyScale/10000)));'],
  ['const cost=ceil((effort+600)*scarcity/100)+delayCharge;','const cost=z.cost(ceil((effort+600)*scarcity/100)+delayCharge);'],
  ['const budget=min(buyers,buyerForecast,opportunity*75000);','const budget=min(buyers,z.demand(buyerForecast),opportunity*75000);'],
  ['floor(opportunity*weight/100*trust/10000):0','min(floor(opportunity*weight/100),z.demand(floor(opportunity*weight/100*trust/10000))):0'],
  ['plantCap=plants*10;','plantCap=z.plant(plants*10);'],
  ['const kWhEach=ceil(100000/(100+qualified*2));','const kWhEach=z.energyNeeded(ceil(100000/(100+qualified*2)));'],
  ['compute:floor(compute*intelligence/2)','compute:z.compute(compute*intelligence)',2],
  ['ceil(target/10)','z.plantsNeeded(target)',2],
  ['ceil(2*target/intelligence)','z.computeNeeded(target,intelligence)'],
  ['60*attempts*floor(effort*7/(learning+7))','60*attempts*z.cost(floor(effort*7/(learning+7)))']
 ]
};
function root(dir=process.env.V1||p.join(__dirname,'frozen')){
 const folder=fs.existsSync(p.join(dir,'research/horizon.js'))?p.join(dir,'research'):dir;
 for(const [name,pin] of Object.entries(pins)){
  const f=p.join(folder,name);
  if(sha(fs.readFileSync(f))!==pin)throw Error('unrecognized source '+name);
 }
 return p.resolve(folder);
}
function source(folder,name){
 let text=fs.readFileSync(p.join(folder,name),'utf8');
 for(const [a,b,n=1] of edits[name]||[]){
  if(text.split(a).length!==n+1)throw Error('hook mismatch '+a);
  text=text.replaceAll(a,b);
 }
 return text;
}
function bridge(folder,write=false){
 const adapted={};
 for(const name of Object.keys(pins)){
  const expected=source(folder,name),file=p.join(__dirname,'adapted',name);
  if(write){fs.mkdirSync(p.dirname(file),{recursive:true});fs.writeFileSync(file,expected)}
  if(fs.readFileSync(file,'utf8')!==expected)throw Error('adapter does not match hook list '+name);
  adapted[name]=sha(expected);
 }
 return adapted;
}
if(require.main===module)console.log(bridge(root(),process.argv.includes('--write')));
module.exports={root,bridge,sha,pins};
