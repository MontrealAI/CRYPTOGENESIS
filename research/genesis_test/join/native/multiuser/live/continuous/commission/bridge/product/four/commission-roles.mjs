// Private staging only. No entry point, automatic start, key generation or default route.
import { openStore, replica } from './replica.mjs'
import { openC1Receiver } from './receiver.mjs'
import { openC1Dialer } from './dialer.mjs'
import { requireSourceAddress } from './source-tcp.mjs'
import { routes as reviewedPaths } from './client-policy.mjs'
import { isRouteAvailability, openRouteAvailability } from './route-availability.mjs'

function requireAllowed (ok) { if (!ok) throw Error('C1 host approval required') }
function permissions (authorized,signal,end) {
  const now = Date.now()
  requireAllowed(typeof authorized==='function' && signal instanceof AbortSignal &&
    Number.isSafeInteger(end) && end>now && end-now<=600000)
  const live=()=>{
    try { return !signal.aborted && Date.now()<end && authorized()===true }
    catch { return false }
  }
  requireAllowed(live())
  return live
}

// Keep calls separate by role and host; caller supplies a durable host-side meter.
export async function prepareC1Role ({role,dir,plan,identity,authorized,signal,charge}) {
  requireAllowed(['source','mirror','borrower'].includes(role) &&
    typeof dir==='string' && dir.length>0 && plan?.profile==='private-overlay' && /^[a-f0-9]{64}$/.test(plan.digest) &&
    typeof charge==='function')
  const valid=permissions(authorized,signal,plan.end)
  const control=AbortSignal.any([signal,AbortSignal.timeout(Math.max(1,plan.end-Date.now()))])
  const live=()=>!stopped&&!control.aborted&&valid()
  const source= requireSourceAddress({profile:plan.profile,source:plan.sourceAddress,approvedSource:plan.bind})
  const store=await openStore(dir)
  let outbound,inbound,discovery,announcer,stopped,pulling=false,serving=false
  const reader=replica(store,live,charge,plan.root)
  function stop () {
    stopped ??= Promise.resolve().then(async()=>{
      clearInterval(announcer)
      const actions=await Promise.allSettled([
        Promise.resolve().then(()=>discovery?.close()),Promise.resolve().then(()=>outbound?.stop()),
        Promise.resolve().then(()=>inbound?.stop()),Promise.resolve().then(()=>store.stop())
      ])
      const failed=actions.filter(a=>a.status==='rejected').map(a=>a.reason)
      if(failed.length)throw new AggregateError(failed,'C1 role shutdown unconfirmed')
    })
    return stopped
  }
  async function withdraw () {
    try {await stop()} catch {process.exitCode=1}
  }
  control.addEventListener('abort',()=>{void withdraw()},{once:true})
  if (!live()) {await stop();throw Error('C1 host approval ended')}
  // No options fall back to a public service, unpinned host, new identity or raw proof input.
  return {
    ready:()=>!stopped&&reader.ready(),
    stop,
    async restore (load) {
      requireAllowed(!stopped&&live()&&role==='source'&&typeof load==='function')
      await reader.recover(load)
    },
    async pull (peerPlan,chargeAttempt,availability) {
      requireAllowed(!stopped&&live()&&role!=='source'&&!pulling&&peerPlan?.end===plan.end&&
        isRouteAvailability(availability,plan.digest)&&peerPlan.sourceAddress===source)
      const learned=availability.read(peerPlan.target.id)
      const selectedRoute=reviewedPaths(peerPlan).find(r=>r.via&&r.address===learned)
      requireAllowed(selectedRoute && availability.read(peerPlan.target.id)===learned)
      pulling=true
      outbound=await openC1Dialer({plan:peerPlan,identity,approvedSource:source,authorized:live,chargeAttempt,signal:control})
      try {
        const selected=await outbound.connect({forceRelay:selectedRoute.via})
        const target=peerPlan.target.id
        requireAllowed(!stopped&&live()&&selected.connection.remotePeer.toString()===target)
        await reader.sync({node:{getConnections:()=>[selected.connection]},candidates:()=>[target]})
        requireAllowed(!stopped&&live()&&reader.ready())
        return {path:selected.path,relay:selected.relay}
      } finally {
        await outbound?.stop()
        pulling=false
      }
    },
    async serve (receiverPlan,pinned) {
      requireAllowed(!stopped&&live()&&role!=='borrower'&&!serving&&reader.ready()&&
        receiverPlan?.profile==='private-overlay'&&receiverPlan?.end===plan.end&&receiverPlan?.sourceAddress===source)
      serving=true
      let receiver
      try {
        inbound=await openC1Receiver({plan:receiverPlan,privateKey:identity,approvedSource:source,authorized:live,signal:control,
          discoveryDigest:plan.digest,attach:(node,admitted,readers)=>{
            receiver=node
            return reader.attach(node,readers,admitted)
          }})
        requireAllowed(live())
        discovery=openRouteAvailability({node:receiver,digest:plan.digest,pinned,
          authorized:live,signal:control,end:plan.end})
        let busy=false
        const announce=async()=>{
          if(busy||!live())return
          busy=true
          try {for(const address of inbound.routes)await discovery.witnessLocalReservation(address)}
          finally {busy=false}
        }
        await announce()
        announcer=setInterval(()=>{void announce().catch(withdraw)},3000)
        return {peerId:inbound.peerId,routes:inbound.routes}
      } catch(e) {await stop();throw e}
    }
  }
}
