
// Local compatibility harness. Only the ephemeral browser test provides these capabilities.
import {mount} from './entrance.mjs'
const PROFILE=await (await fetch('profile.json')).json()
const status=()=>{},t=s=>s
async function recover(origin){
  need(origin===location.origin)
  const {profile,seals,receipts,checkpoints}=await (await fetch('history.json')).json()
  const file=new Blob([JSON.stringify({schema,id:'0'.repeat(64),payload:{profile,seals,receipts,checkpoints}})])
  const h=await readFile(file)
  await lock(()=>localStorage.setItem(key(),saveFloor(h.chunks,h.chunks.at(-1).link)))
  return {...h,origin}
}
const {chain,head}=PROFILE.floor
const funding={ttlBlocks:12}
mount(document.querySelector('main'),document.documentElement.lang,{
  mode:'certified-history',wallet:'community-00001-public-h5-v1',readMode:'public-single-test',
  pins:PROFILE.floor,origins:[location.origin],funding
},recover,payment,{chain,head,funding,
    grant:proof=>window.dispatchFixture('grant',proof),submit:wire=>window.dispatchFixture('pay',wire)})
