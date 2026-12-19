// Redacted startup diagnostics. Never place cause text, plans, addresses or IDs in a log.
const phases = new Set(['plan','identity','source-address','window-open','role-prepare',
  'listener-start','seed-authentication','discovery-ready','role-operation','withdrawal'])
class Failure extends Error {
  constructor(phase,reason,{cleanupFailed=false,cause=null}={}){
    super('Four-NODE TEST stage failed',{cause})
    this.what=phase; this.reason=reason; this.cleanupFailed=cleanupFailed
  }
}
function classify(e) {
  const codes=new Map([['EADDRNOTAVAIL','address-not-assigned'],['EADDRINUSE','address-in-use'],
    ['ECONNREFUSED','connection-refused'],['ENETUNREACH','network-unreachable'],
    ['EHOSTUNREACH','network-unreachable'],['ETIMEDOUT','timeout'],['ABORT_ERR','withdrawn'],
    ['ERR_SYSTEM_ERROR','host-resource-unavailable']])
  for(let n=0;n<4&&e;n++,e=e.cause){
    if(codes.has(e.code))return codes.get(e.code)
    if(e.name==='TimeoutError')return 'timeout'
    if(e.name==='AbortError')return 'withdrawn'
  }
  return 'refused-or-unconfirmed'
}
export function mark(phase,e){
  if(e instanceof Failure)return e
  return new Failure(phases.has(phase)?phase:'role-operation',classify(e),{cause:e})
}
export async function step(phase,fn) {
  try { return await fn() }
  catch(e){throw mark(phase,e)}
}
export function preserve(primary,cleanup) {
  if(!cleanup)return primary
  if(!primary)return new Failure('withdrawal','cleanup-failed',{cleanupFailed:true,cause:cleanup})
  const first=mark('role-operation',primary)
  return new Failure(first.what,first.reason,{cleanupFailed:true,cause:primary})
}
export function publicFailure(e){
  const f=mark('plan',e)
  return {event:'hold',phase:f.what,reason:f.reason,withdrawalUnconfirmed:f.cleanupFailed}
}
