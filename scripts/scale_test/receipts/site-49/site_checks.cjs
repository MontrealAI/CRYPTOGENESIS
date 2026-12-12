'use strict'
// Public arithmetic and consistency checks only. A matching report cannot
// authenticate physical custody, verify PQ signatures or grant live credit.
function check(ok, reason) { if (!ok) throw new Error(reason) }
function integer(v, min=0) {
  check(Number.isSafeInteger(v) && v >= min, 'invalid integer')
  return v
}
function digest(v) {
  check(typeof v === 'string' && /^[0-9a-f]{64}$/.test(v) && v !== '0'.repeat(64), 'missing receipt')
  return v
}
function distinct(values) {
  check(new Set(values.map(digest)).size === values.length, 'overlapping identities or receipts')
}
function sameCheckpoint(a, b, height) {
  check(a.height === height && b.height === height &&
        ['chain_id','tip','state_root'].every(k => typeof a[k] === 'string' && a[k] && a[k] === b[k]),
        'wrong certified checkpoint')
}
function admission(p, a) {
  check(a.network === 'TEST' && a.incremental_spend_cents === 0 && a.noncompeting === true &&
        a.exclusive_test_only === true && a.scope === '2x49' && a.hosts.length === 2, 'authority or cost')
  const [x,y] = a.hosts
  check(x.slot === 0 && y.slot === 1, 'wrong slots')
  for (const k of ['source','tree','wheel_sha256','provider_sha256','reader_sha256'])
    check(a.build[k] === p.build[k], 'build drift')
  for (const k of ['run_sha256','admission_sha256','witness_sha256','route_sha256',
                    'survivor_sha256','outside_clock_sha256','failed_provider_sha256']) digest(a[k])
  distinct([a.failed_provider_sha256, a.survivor_sha256])
  distinct([x.site,y.site])
  for (const u of [x.admin,x.operator])
    for (const v of [y.admin,y.operator]) distinct([u,v,a.witness_sha256])
  distinct([x.reservation,y.reservation,x.custody,y.custody,x.journals,y.journals,
            x.storage,y.storage,a.witness_domains[0],a.witness_domains[1]])
  check(a.witness_domains.length === 2 && a.offsite_copy_confirmed === true &&
        a.clock_outside_failed_site === true && a.remote_from_receiver === true &&
        a.survivor_outside_failed_site === true && a.retained_through_replay === true,
        'unavailable control, backup or witness')
  integer(a.window_start_ms,1)
  check(integer(a.window_end_ms,1)>a.window_start_ms, 'empty window')
  for (const h of a.hosts) {
    check(integer(h.from_ms,1)<=a.window_start_ms && integer(h.through_ms,1)>=a.window_end_ms &&
          h.accepted === true && h.exclusive_signer === true && h.exclusive_journal === true,
          'reservation or custody')
    check(integer(h.available_millicores)>=6300+integer(h.support_millicores,1) &&
          integer(h.available_pss_kib)>=4194304+integer(h.support_pss_kib,1) &&
          integer(h.available_bytes)>=p.planning_floor_bytes+integer(h.store_and_support_bytes,1),
          'insufficient headroom')
    digest(h.measurement_sha256)
    digest(h.operator_acceptance_sha256)
  }
  check(a.links.length===2, 'both directions required')
  distinct(a.links.map(l=>l.sample_sha256))
  return a.links.map((l,i)=>{
    const fixture=p.retained[i].pin
    check(l.from_slot===i && l.to_slot===1-i && l.verified_bytes===fixture.archive_bytes &&
          l.archive_sha256===fixture.archive_sha256 && l.reservations[0]===a.hosts[i].reservation &&
          l.reservations[1]===a.hosts[1-i].reservation && l.physical_path_verified===true &&
          l.rtt_us.length>0, 'wrong measured route')
    const rtt=l.rtt_us.map(v=>integer(v,1)).sort((u,v)=>u-v)
    return {slot:i,verified_payload_bps:Math.floor(l.verified_bytes*8000000/integer(l.transfer_us,1)),
            source_read_Bps:Math.floor(l.verified_bytes*1000000/integer(l.source_read_us,1)),
            p95_rtt_us:rtt[Math.ceil(.95*rtt.length)-1]}
  })
}
function clock(p,a,b,kind) {
  check(b.trial===kind && b.admission_sha256===a.admission_sha256 && b.run_sha256===a.run_sha256 &&
        b.survivor_sha256===a.survivor_sha256 && b.failed_provider_sha256===a.failed_provider_sha256 &&
        b.route_sha256===a.route_sha256 && b.outside_clock_sha256===a.outside_clock_sha256,
        'unbound route, provider or attempt')
  digest(b.attempt_sha256)
  digest(b.archive_sha256)
  digest(b.receipt_sha256)
  digest(b.observation_sha256)
  check(b.fresh_caches === true && b.prepositioned_bytes===0 && b.durable_storage===true &&
        b.provider_unavailable===true && b.native_signer===false && b.full_proofs_verified===true &&
        b.received_bytes===integer(b.archive_bytes,1), 'warm, partial or unverifiable recovery')
  const ns=b.phases_ns
  check(Object.keys(ns).length===p.phases.length, 'unknown timing stages')
  const total=p.phases.reduce((n,k)=>n+BigInt(integer(ns[k],1)),0n)
  check(total===BigInt(integer(b.elapsed_ns,1)) && total<=BigInt(p.deadline_ns), 'elapsed or deadline')
  for (const k of ['confirmed_ns','finished_ns'])
    check(typeof b[k]==='string' && /^[1-9][0-9]{0,19}$/.test(b[k]),'raw monotonic clock required')
  check(BigInt(b.finished_ns)-BigInt(b.confirmed_ns)===total, 'missing dispatch or receipt time')
  check(integer(b.start_ms,1)>=a.window_start_ms && integer(b.finish_ms,1)<a.window_end_ms &&
        Math.abs((b.finish_ms-b.start_ms)*1e6-b.elapsed_ns)<=1e6,'unreserved time or clock drift')
  const live=kind==='site-loss'
  sameCheckpoint(b.expected,b.restored,live?415:420)
  if (!live) {
    const fixture=p.retained[0]
    sameCheckpoint(b.expected,fixture.checkpoint,420)
    check(b.archive_sha256===fixture.pin.archive_sha256 && b.archive_bytes===fixture.pin.archive_bytes,
          'preflight needs the retained fixture')
  }
  return b.elapsed_ns
}
function replay(p,d) {
  const a=d.admission
  const links=admission(p,a)
  const preflight_ns=clock(p,a,d.preflight,'route-preflight')
  check(d.preflight.finish_ms<=integer(d.approved_ms,1) && d.approved_ms<a.window_end_ms,
        'preflight approval outside the observed window')
  if (!d.live) return {preflight_ns,links,live_credit:0,stage_pass:false}
  const v=d.live, t=v.recovery
  const recovery_ns=clock(p,a,t,'site-loss')
  distinct([d.preflight.attempt_sha256,t.attempt_sha256])
  distinct([d.preflight.archive_sha256,t.archive_sha256])
  distinct([d.preflight.receipt_sha256,t.receipt_sha256])
  const m=integer(v.clock_uncertainty_ms)*2
  check(d.preflight.finish_ms<=integer(d.approved_ms,1) && d.approved_ms+m<v.workers_started_ms &&
        integer(v.workers_started_ms,1)<integer(v.duty_start_ms,1) &&
        v.duty_start_ms<integer(v.duty_end_ms,1) && v.duty_end_ms+m<integer(v.armed_ms,1) &&
        v.armed_ms+m<t.start_ms,'preflight or arm out of order')
  check(v.site_unavailable===true && v.affected_online===0 && v.new_certificates===0 &&
        v.keys_moved===false && v.journals_moved===false && v.original_provider_unavailable===true,
        'provider failure alone cannot establish site loss')
  sameCheckpoint(t.restored,v.last_before,415)
  sameCheckpoint(t.restored,v.first_readback,415)
  check(v.first_after_parent===t.restored.tip && v.healthy_height===416 &&
        typeof v.healthy_chain==="string" && v.healthy_chain && v.healthy_chain!==t.restored.chain_id && v.healthy_chain===v.pools[1].chain_id &&
        v.pools[0].chain_id===t.restored.chain_id && v.healthy_certified===true &&
        integer(v.healthy_submission_ms,1)>t.start_ms+m &&
        v.healthy_submission_ms<=integer(v.healthy_finality_ms,1) &&
        v.healthy_finality_ms+m<integer(v.site_restored_ms,1) && t.finish_ms+m<v.site_restored_ms &&
        v.site_restored_ms+m<=integer(v.proof_available_ms,1) &&
        v.proof_available_ms+m<=integer(v.first_claim_ms,1) &&
        v.first_claim_ms<=integer(v.closed_ms,1) && v.closed_ms<a.window_end_ms,
        'no proven healthy work during site loss or premature remote decision')
  check(v.pending_during===4 && v.pending_after===0 && v.settled===2 && v.refunded===2 &&
        v.duplicate_refusals===8 && v.supply_before===2000 && v.supply_after===2000 &&
        v.terminal_escrow===0 && v.terminal_transit===0, 'obligation or supply mismatch')
  check(v.pools.length===2 && v.distinct_performers===98 &&
        v.pools.every((r,i)=>r.slot===i && r.scheduled===49 && r.live===49 && r.performers===49 &&
          r.duties===1578 && integer(r.included,1)<=49 && r.terminal_height===420 &&
          integer(r.provider_recovery_ns,1)<=p.deadline_ns), 'duty, terminal or original recovery gate')
  distinct([v.site_observation_sha256,v.independent_replay_sha256,v.signed_disposition_sha256,
            v.capture_sha256,v.healthy_certificate_sha256,v.resumption_certificate_sha256])
  check(v.witness_sha256===a.witness_sha256 && v.witness_domains===2 &&
        v.ml_dsa_65===true && v.slh_dsa_sha2_128f===true && v.signer_free_replay===true,
        'independent dual-family replay required')
  return {preflight_ns,recovery_ns,site_outage_ms:v.site_restored_ms-t.start_ms,links,
          arithmetic_consistent:true,stage_pass:false,live_credit:0}
}
module.exports={admission,clock,replay}
