// Offline distribution tests. Ephemeral keys, no private material persisted, no chain or server.
import assert from 'node:assert/strict'
import { createHash, generateKeyPairSync, sign } from 'node:crypto'
import { mkdtempSync, readFileSync, rmSync, writeFileSync, symlinkSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { binding, inspect, participant, signature, statement, readback } from './verify.mjs'

const [base, pages, app, station, beacon, archive, fronts, web]=process.argv.slice(2)
const file=name=>fileURLToPath(new URL(name,import.meta.url))
const sha=b=>createHash('sha256').update(b).digest('hex')
const json=x=>Buffer.from(JSON.stringify(x))
const pair=x=>[json(x),sha(json(x))]
const {pins}=JSON.parse(readFileSync(join(station,'h13.json')))
const issue=()=>generateKeyPairSync('ed25519')
const raw=k=>k.publicKey.export({format:'jwk'}).x
const browser={schema:'join-trust-1',minimum:1,key:Buffer.from(raw(issue()),'base64url').toString('base64'),
  bootstrap:['https://a.invalid','https://b.invalid'],session:{pins,purpose:'continuous-test',
    launch:'pq-only-valueless-v1',rounds:'standard-dual-pq-rounds-v2',
    source:'e555d866a85fbebf918fcf0761ec62bbf0dba388',providers:['https://test.invalid'],
    relays:['https://test.invalid'],direct:false,ice:[]}}
const peer={schema:'node-native-trust-1',minimum:1,first:pins.cid,chain:pins.chain,
  key:raw(issue()),bootstrap:browser.bootstrap,allowed:['10.0.0.1']}
const temp=mkdtempSync(join(tmpdir(),'distribution-'))
let refusals=0
function refuse(check) { assert.throws(check); refusals++ }
try {
  const config=[pins,browser,peer].flatMap((x,i)=>{
    const path=join(temp,String(i)); writeFileSync(path,json(x)); return [path,sha(json(x))]
  })
  const run=(...args)=>spawnSync(process.execPath,[file('verify.mjs'),...args],{encoding:'utf8'})
  const signing=issue(), key=raw(signing)
  const records=[]
  for (const [id,manifest,zip,list,root] of [
    ['pages1',join(base,'candidate.json'),pages,join(base,'evidence/client.json'),app],
    ['beacon1',beacon,archive,fronts,web]
  ]) {
    const bytes=inspect(id,manifest,zip)
    assert.deepEqual(bytes,readFileSync(file(id+'.json')))
    const count=participant(id,list,root)
    const sig=sign(null,bytes,signing.privateKey)
    signature(id,sig,key)
    refuse(()=>signature(id,sig,raw(issue())))
    refuse(()=>signature(id,sig.subarray(1),key))
    refuse(()=>signature(id==='pages1'?'beacon1':'pages1',sig,key))
    refuse(()=>inspect(id,manifest,id==='pages1'?archive:pages))
    refuse(()=>participant(id,list,id==='pages1'?web:app))
    const path=join(temp,'temporary.sig')
    writeFileSync(path,sig,{mode:0o600})
    const args=[id,manifest,zip,path,key]
    const site=run('site',...args,list,root,...config.slice(0,id==='pages1'?4:6))
    assert.equal(site.status,0,site.stderr)
    assert.deepEqual(JSON.parse(site.stdout),{source:JSON.parse(statement(id)).source,
      public_writes:false,status:'HOLD',assets:count,policy_match:true,distribution_signature:true})
    const release=run('release',...args)
    assert.equal(release.status,0)
    assert.equal(JSON.parse(release.stdout).public_writes,false)
    rmSync(path)
    assert.equal(run('release',...args).status,1)
    refusals++
    const trust=sha(json(browser))
    const url='https://test.invalid/?net='+trust
    const serve=(address,opts)=>{
      const u=new URL(address)
      assert.equal(u.origin,'https://test.invalid')
      assert.equal(opts.method,'GET')
      assert.equal(opts.redirect,'error')
      assert.equal(opts.credentials,'omit')
      if(u.pathname==='/trust.json')return new Response(json(browser))
      return new Response(readFileSync(join(root,u.pathname==='/'?'index.html':u.pathname.slice(1))))
    }
    const sample=await readback(id,list,url,trust,serve)
    assert.equal(sample.responses,count+6)
    for(const bad of [url+'#extra',url.replace('https:','http:'),url.replace(trust,'0'.repeat(64))]){
      await assert.rejects(readback(id,list,bad,trust,serve))
      refusals++
    }
    for (const where of ['/trust.json','/?en&','/wallet.html?fr&','/phone.js']) {
      await assert.rejects(readback(id,list,url,trust,(address,options)=>
        address.includes(where)?new Response('changed'):serve(address,options)))
      refusals++
    }
    records.push({id,assets:count,intercepted:sample,statement_sha256:sha(bytes)})
  }
  const swap=join(temp,'changed')
  writeFileSync(swap,Buffer.from('x'))
  refuse(()=>inspect('pages1',join(base,'candidate.json'),swap))
  refuse(()=>inspect('beacon1',swap,archive))
  refuse(()=>participant('beacon1',fronts,temp))
  const link=join(temp,'link')
  symlinkSync(pages,link)
  refuse(()=>inspect('pages1',join(base,'candidate.json'),link))
  binding(pair(pins),pair(browser),pair(peer))
  for(const k of Object.keys(pins)) {
    const other={...browser,session:{...browser.session,pins:{...pins,[k]:null}}}
    refuse(()=>binding(pair(pins),pair(other),pair(peer)))
  }
  for(const delta of [{first:'other'},{chain:'other'},{minimum:0},{bootstrap:['https://a.invalid']}])
    refuse(()=>binding(pair(pins),pair(browser),pair({...peer,...delta})))
  refuse(()=>binding(pair(pins),[json(browser),'0'.repeat(64)],pair(peer)))
  refuse(()=>binding(pair(pins),pair(browser),[json(peer),'0'.repeat(64)]))
  refuse(()=>binding(pair(pins),pair({...browser,session:{...browser.session,purpose:'other'}})))
  console.log(JSON.stringify({scope:'Offline TEST distribution checks only',runtime:process.version,
    records,refusals,signatures:'ephemeral test keys only',authorized_signature:false,
    operator_acceptance:false,installed:false,public_writes:false},null,2))
} finally { rmSync(temp,{recursive:true,force:true}) }
