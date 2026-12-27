
// Isolated TLS fixture. The reader above performs the actual feed and CID checks.
import {mount} from './entrance.mjs'
const PROFILE=await (await fetch('profile.json')).json()
const status=()=>{},t=s=>s
async function post(kind,body){
  const res=await fetch('/operations/'+kind,{...request(AbortSignal.timeout(90000)),
    method:'POST',headers:{'Content-Type':'application/json'},body})
  const reply=JSON.parse(decode(await bounded(res,512)))
  need(H.test(reply.id) && ['Finalized','Unknown'].includes(reply.status))
  // Only reader replay can establish whether this request settled.
}
const {chain,head}=PROFILE.floor
const funding={ttlBlocks:12}
mount(document.querySelector('main'),document.documentElement.lang,{
  mode:'certified-history',wallet:'community-00001-public-h5-v1',readMode:'public-single-test',
  pins:PROFILE.floor,origins:[location.origin],funding
},recover,payment,{chain,head,funding,
    grant:proof=>post('grant',JSON.stringify(proof)),submit:wire=>post('pay',wire)})
