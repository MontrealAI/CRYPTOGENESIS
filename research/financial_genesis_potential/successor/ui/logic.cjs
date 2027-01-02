const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
const html=fs.readFileSync(__dirname+'/Successor-Observatory-EN-FR.html','utf8');
const code=html.split('<script>')[1].split('</script>')[0];
let handlers={},el={},page={documentElement:{},addEventListener:(name,f)=>handlers[name]=f,querySelector:k=>el[k]??={}};
let ctx=vm.createContext({document:page,location:{hash:''}});vm.runInContext(code,ctx);
let n=0;
function click(target){handlers.click({target});}
function check(re){const s=el['#out'].innerHTML;assert.doesNotMatch(s,/NaN|undefined|Infinity/);if(re)assert.match(s,re);n++}
function set(k,v){handlers.input({target:{dataset:{key:k},value:v}})}
function tab(i){click({dataset:{tab:i}})}
for(let j=0;j<2;j++){
 tab(0);set('proof',1);set('menu',1);set('cost',250);check(/num">4</);check(/num">20</);
 for(let a=0;a<3;a++)for(let b=0;b<3;b++)for(let c=0;c<=320;c++){set('menu',a);set('proof',b);set('cost',c);check(a===2||b!==1?/num">0</:null)}
 tab(1);set('common',0);set('prob',7.3);check(/num">N \+ A</);set('prob',7.31);check(/num">N \+ Ω</);set('common',100);check(/num">N \+ A</);
 tab(2);for(let i=0;i<=25;i++){set('height',i);check(new RegExp('H'+i+' ·'))}check(/010005999/);
 tab(3);for(let h=1;h<=8;h++)for(let p=0;p<=12;p++){set('H',h);set('P',p);check()}
 tab(4);for(let i=0;i<12;i++){set('scenario',i);check()}
 tab(5);set('saving',30);check(/num">570</);set('saving',90);check(/num">1 \/ 9</);click({id:'lang',dataset:{}})
}
console.log(n,'state checks, both languages, simulated DOM. No browser layout assertion.');
