const fs=require('fs'),vm=require('vm'),nodes={};
class E{
 constructor(id){this.id=id;this.clientWidth=280;this.clientHeight=235;this.value='';this.textContent=''}
 setAttribute(k,v){this[k]=v}
 replaceChildren(){}
 querySelectorAll(){return []}
 addEventListener(){}
 click(){return this.onclick?.()}
 append(){}
 insertAdjacentHTML(){}
 reportValidity(){return true}
}
const get=k=>nodes[k]??(nodes[k]=new E(k));
const c={requestAnimationFrame:f=>f(),window:{addEventListener:()=>{}},Intl,location:{pathname:'/',hash:''},document:{documentElement:{lang:'en'},createElement:get,createTextNode:()=>{},getElementById:get}};
let s=fs.readFileSync(process.argv[2],'utf8').split('<script>')[1].split('</script>')[0];
vm.runInNewContext(s,c);
console.log(nodes.date.textContent,nodes.value.textContent);
get('lang').onclick();get('next').onclick();console.log(nodes.date.textContent);
for(const k of Object.keys(require('../long').cases)){
 get('scenario').value=k;get('scenario').onchange();for(let j of [0,6,36,40,479,480,481,1199]){get('time').oninput({target:{value:j}});if(/undefined|NaN/.test(get('cause').textContent+get('chart').innerHTML))throw Error(k)}
}
console.log('Reader bindings + 232 UI states PASS');
(async()=>{
 get('scenario').value='fast';get('scenario').onchange();
 get('policy').value='overlap';get('horizon').value='1200';await get('revise').click();
 if(!get('differences').innerHTML.includes('2029-10'))throw Error('dates');
 get('policy').value='measured';get('horizon').value='12000';await get('revise').click();
 if(+get('time').max!==11999)throw Error(get('running').textContent);
 get('time').oninput({target:{value:11999}});if(!get('date').textContent.includes('3026'))throw Error('date');
 console.log('First millennium view',get('date').textContent,get('value').textContent);
 get('horizon').value=1200;await get('revise').click();
 console.log('Shared century view',get('date').textContent,get('value').textContent);
 if(+get('time').max!==1199)throw Error('closing');
})().catch(e=>{console.error(e);process.exitCode=1});
