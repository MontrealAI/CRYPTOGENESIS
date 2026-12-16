// This record is a public trust anchor, independent of a mutable relay hint.
const STANDING='ff44b144ffc08830ee2af9045e92a482ffb8dbf8b5d3d9425a4166228bb4cf05'
const PILOT='db4fcb53fe36cd79221b5faa89d4abd5dda6c04b12fdc6c054a887a37aed67ae'
const PILOT_ROOT='bafkreih5ieqj4itwawt4nda7zbc3ztegyjvfgxbtc66txqbe3vx74pwm2m'
const hashID=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x)
const rawID=x=>typeof x==='string'&&/^bafkrei[a-z2-7]{52}$/.test(x)
function health(f,now,deadline=Number.MAX_SAFE_INTEGER){
 if(!f||!Number.isSafeInteger(f.beat)||Math.abs(now-f.beat)>45000)return 'stale'
 if(f.closed!==false||!Number.isSafeInteger(f.until)||now>=Math.min(f.until,deadline))return 'closed'
 if(!Number.isInteger(f.online)||f.online<3||f.online>4)return 'quorum'
 if(!Array.isArray(f.entries)||!f.entries.length||f.entries.length>=40)return 'full'
 return 'ready'
}
function route(fragment){
 if(!fragment)return {room:STANDING}
 const [kind,room,root,tx,...extra]=fragment.slice(1).split('/')
 if(hashID(room)&&!extra.length){
  if(kind==='receipt'&&rawID(root)&&hashID(tx))return {room,root,tx}
  if(kind==='room'&&root===undefined)return {room}
 }
 throw Error('Unknown link')
}
function manifestOf(raw){
 const m=JSON.parse(raw),n=m.seals?.length
 if(!rawID(m.profile)||m.schema!=='join-native-history-1'||!(n>0&&n<=40)||
    ![m.seals,m.checkpoints,m.receipts].every(a=>Array.isArray(a)&&a.length===n&&a.every(rawID)))
  throw Error('Invalid manifest')
 return m
}
function references(m){return [m.profile,...m.seals,...m.checkpoints,...m.receipts]}
function prefixAt(m,h){
 return {schema:m.schema,profile:m.profile,seals:m.seals.slice(0,h),
  receipts:m.receipts.slice(0,h),checkpoints:m.checkpoints.slice(0,h)}
}
function matchFeed(f,events,roots,chain){
 if(f.entries.length!==roots.length)throw Error('Wrong feed length')
 const ids=Array.from(roots,()=>[])
 for(const e of events)ids[e.height-1].push(e.txid)
 f.entries.forEach((row,i)=>{
  if(row.height!==i+1||row.chain!==chain||row.cid!==roots[i]||
     JSON.stringify(row.ids)!==JSON.stringify(ids[i]))throw Error('Unverified feed')
 })
}
function enforcePrefix(roots,prior){
 if(prior!==null&&(!Number.isInteger(prior.height)||prior.height<1||!rawID(prior.cid)||
    roots[prior.height-1]!==prior.cid))throw Error('Standing history regressed')
}
if(typeof module!=='undefined')module.exports={enforcePrefix,STANDING,PILOT,PILOT_ROOT,health,route,manifestOf,matchFeed}
