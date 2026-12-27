// Synthetic DOM and request scheduler. Run against the two patched TEST assets.
// Exercises the actual script, not browser rendering or a real network.
import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
import path from 'node:path';

const dir = process.argv[2];
const html = fs.readFileSync(path.join(dir,'index.html'),'utf8');
const source = fs.readFileSync(path.join(dir,'wallet.js'),'utf8');
class Element {
  constructor(id) {
    this.id = id;
    this.classList = {toggle(){}};
    this.listeners = {};
    this.children = [];
    this.dataset = {};
    this.value = '';
    this.hidden = true;
    this.disabled = false;
  }
  get options(){return this.children}
  addEventListener(name, fn){ this.listeners[name] = fn; }
  setAttribute(){}
  replaceChildren(...args){this.children = args}
  append(...args){this.children.push(...args)}
  add(item){this.children.push(item)}
  click(){return this.listeners.click()}
}
const tick = () => new Promise(resolve=>setImmediate(resolve));
for(const lang of ['en-CA','fr-CA']){
  const nodes = new Map([...html.matchAll(/ id="([^"]+)"/g)].map(([,id])=>[id,new Element(id)]));
  const texts = [...html.matchAll(/data-t="([^"]+)"[^>]*>([^<]*)</g)].map(([,t,textContent])=>({dataset:{t},textContent}));
  const get = id => {assert(nodes.has(id),id);return nodes.get(id)};
  const a = 'a'.repeat(64), b = 'b'.repeat(64), chain = 'network-one';
  const overview = {
    network:{configured:true,scope:"research"}, chain_id:chain, gateway:true, verified:true,
    vaults:[], accounts:[], pending:[a,b], outbox_review:{incomplete:false,interrupted:[b]}
  };
  let holds=[], removed = 0;
  const env = {
    localStorage:{getItem(){},setItem(){}},navigator:{language:lang},
    sessionStorage:{getItem:()=> 'disposable'}, location:{hash:'#overview'},
    document:{querySelectorAll:s=>s==='[data-t]'?texts:[],getElementById:get,
      documentElement:{}, createElement:n=>new Element(n)},
    Option:Element, window:{setInterval(){},addEventListener(){},confirm(){return true}},
    async fetch(url, opts){
      const fields=JSON.parse(opts.body);
      if(url==='/api/overview')return {ok:true,json:async()=>structuredClone(overview)};
      if(url==='/api/verify'){
        assert.equal(fields.chain_id,chain);
        return new Promise(resolve=>holds.push((known)=>resolve({ok:true,json:async()=>({
          removable:known,certificate:known?{...fields,state:'verified',height:6,block_id:'certified-block'}:null})})));
      }
      if(url==='/api/forget'){
        assert.deepEqual(fields,{id:a,chain_id:chain});
        removed++;
        overview.pending = [b];
        return {ok:true,json:async()=>({id:a})};
      }
      throw Error('unexpected call '+url);
    }
  };
  const context=vm.createContext(env);
  vm.runInContext(source,context);
  await tick();
  const row = i=>get('outbox-list').children[i].children.at(-1).children[0];
  assert.equal(row(0).textContent, lang.startsWith('fr')?'Vérifier':'Verify');
  // A stale certificate returns after selecting a different ID.
  const old = row(0).click(); await tick();
  const second = row(1).click(); await tick();
  holds.shift()(true);await old;await tick();
  assert(get('forget-verified').hidden);assert(get('verify-result').hidden);
  holds.shift()(false);await second;
  assert(get('forget-verified').hidden);assert(!get('verify-result').hidden);
  assert(!get('verify-result').textContent.includes('certified-block'));
  // The user edits the ID while checking it.
  const edit=row(0).click(); await tick();
  get('transaction-id').value=b;get('transaction-id').listeners.input();
  holds.shift()(true);await edit;
  assert(get('forget-verified').hidden);assert(get('verify-result').hidden);
  const fresh=row(0).click();await tick();holds.shift()(true);await fresh;
  assert(!get('forget-verified').hidden);
  assert(get('verify-result').textContent.includes('certified-block'));
  await get('forget-verified').click();
  assert.equal(removed,1);assert.equal(get('outbox-list').children.length,1);
  assert(get('forget-verified').hidden);
  console.log("PASS",lang,"stale async receipt ignored on ID switch and edit, verified removal bound to chain");
}
