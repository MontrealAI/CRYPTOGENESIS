import assert from 'node:assert/strict'
import { assess } from './survival.mjs'

// Synthetic layout. These are labels, never assignments or a consensus change.
const host=(id,seats=[],fullMirror=false)=>({host:id,operator:id,power:id,network:id,seats,fullMirror})
const three=['seat-a','seat-b','seat-c']
const four=[...three,'seat-d']
const plan={profile:'linked1',hosts:[host('B',three),host('C',[],true),host('D',[],true)],
  votingSets:[three],paths:{entry:[['C'],['D']],discovery:[['C'],['D']],
    direct:[['C'],['D']],relay:[['C','D'],['D','C'],['B','D'],['B','C']],admission:[['B']]}}
const report=assess(plan)
assert.equal(report.modelCovered,false)
assert.equal(report.minimumCopies,1)
assert.equal(report.trials.find(t=>t.domain==='host' && t.value==='B').quorum,false)
const split=structuredClone(plan)
split.hosts=[...three.map(s=>host(s,[s])),host('C',[],true),host('D',[],true)]
split.paths.relay=[['seat-a','C'],['seat-b','D']]
split.paths.admission=[['seat-a'],['seat-b']]
assert.equal(assess(split).trials.filter(t=>t.domain==='host' && !t.quorum).length,3)
const spare=structuredClone(split)
spare.hosts.push(host('seat-d',['seat-d']))
spare.votingSets=four.map(v=>four.filter(s=>s!==v))
assert.throws(()=>assess(spare))
spare.profile='scenario'
assert.equal(assess(spare).modelCovered,true)
assert.equal(assess(spare).fieldVerified,false)
const shared=structuredClone(spare)
shared.hosts[3].power=shared.hosts[4].power
assert.equal(assess(shared).minimumCopies,0)
const single=structuredClone(spare)
single.paths.admission=[['seat-a']]
assert.equal(assess(single).modelCovered,false)
const duplicate=structuredClone(split)
duplicate.hosts.push(host('E',['seat-a']))
assert.throws(()=>assess(duplicate))
assert.throws(()=>assess({...split,paths:{...split.paths,direct:[['missing']]}}))
assert.throws(()=>assess({...split,paths:{...split.paths,relay:[[]]}}))
console.log('Topology controls passed. Synthetic only. No field observations.')
