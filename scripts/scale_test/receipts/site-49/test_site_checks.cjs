// In-memory adversarial test data. No signatures, services, host measurements or credit.
const p=require('./plan.json')
const {replay}=require('./site_checks.cjs')
const id=n=>n.toString(16).padStart(64,'0')
const fixture=p.retained[0]
const a={network:'TEST',scope:'2x49',incremental_spend_cents:0,noncompeting:true,
  exclusive_test_only:true,build:p.build,run_sha256:id(1),admission_sha256:id(2),
  witness_sha256:id(3),route_sha256:id(4),survivor_sha256:id(5),
  failed_provider_sha256:id(6),outside_clock_sha256:id(7),witness_domains:[id(8),id(9)],
  offsite_copy_confirmed:true,clock_outside_failed_site:true,remote_from_receiver:true,
  survivor_outside_failed_site:true,retained_through_replay:true,window_start_ms:1000,window_end_ms:500000}
a.hosts=[10,30].map((n,slot)=>({slot,site:id(n),admin:id(n+1),operator:id(n+2),
  reservation:id(n+3),custody:id(n+4),journals:id(n+5),storage:id(n+6),measurement_sha256:id(n+7),
  operator_acceptance_sha256:id(n+8),from_ms:900,through_ms:500000,accepted:true,
  exclusive_signer:true,exclusive_journal:true,available_millicores:7300,support_millicores:1000,
  available_pss_kib:5194304,support_pss_kib:1000000,available_bytes:p.planning_floor_bytes+1000000000,
  store_and_support_bytes:1000000000}))
a.links=p.retained.map(({pin},i)=>({from_slot:i,to_slot:1-i,verified_bytes:pin.archive_bytes,
  archive_sha256:pin.archive_sha256,reservations:[a.hosts[i].reservation,a.hosts[1-i].reservation],
  physical_path_verified:true,rtt_us:[1,2,3],transfer_us:800000,source_read_us:600000,sample_sha256:id(50+i)}))
function timer(live) {
  const start=live?200000:2000, n=live?70:60
  const checkpoint=live?{chain_id:'synthetic-A',tip:'test-tip',height:415,state_root:'test-root'}:fixture.checkpoint
  const phases_ns=Object.fromEntries(p.phases.map(k=>[k,1000000000]))
  phases_ns.proof_verification=22000000000
  const archive_bytes=live?123456:fixture.pin.archive_bytes
  return {trial:live?'site-loss':'route-preflight',admission_sha256:a.admission_sha256,
    run_sha256:a.run_sha256,route_sha256:a.route_sha256,survivor_sha256:a.survivor_sha256,
    failed_provider_sha256:a.failed_provider_sha256,outside_clock_sha256:a.outside_clock_sha256,
    attempt_sha256:id(n),archive_sha256:live?id(n+1):fixture.pin.archive_sha256,
    receipt_sha256:id(n+2),observation_sha256:id(n+3),fresh_caches:true,prepositioned_bytes:0,
    durable_storage:true,provider_unavailable:true,native_signer:false,full_proofs_verified:true,
    received_bytes:archive_bytes,archive_bytes,phases_ns,elapsed_ns:30000000000,
    confirmed_ns:'20000000000000000',finished_ns:'20000030000000000',start_ms:start,finish_ms:start+30000,
    expected:checkpoint,restored:checkpoint}
}
const t=timer(true)
const v={recovery:t,workers_started_ms:33000,duty_start_ms:35000,duty_end_ms:190000,armed_ms:199000,
  clock_uncertainty_ms:2,site_unavailable:true,affected_online:0,new_certificates:0,keys_moved:false,
  journals_moved:false,original_provider_unavailable:true,last_before:t.expected,first_readback:t.expected,
  first_after_parent:t.expected.tip,healthy_height:416,healthy_chain:'synthetic-B',healthy_certified:true,
  healthy_submission_ms:201000,healthy_finality_ms:203000,site_restored_ms:240000,
  proof_available_ms:241000,first_claim_ms:242000,closed_ms:250000,pending_during:4,pending_after:0,
  settled:2,refunded:2,duplicate_refusals:8,supply_before:2000,supply_after:2000,terminal_escrow:0,
  terminal_transit:0,distinct_performers:98,pools:[0,1].map(slot=>({slot,scheduled:49,live:49,performers:49,
  duties:1578,included:47,terminal_height:420,provider_recovery_ns:29500000000,
  chain_id:slot?'synthetic-B':'synthetic-A'})),site_observation_sha256:id(80),independent_replay_sha256:id(81),
  signed_disposition_sha256:id(82),capture_sha256:id(83),healthy_certificate_sha256:id(84),
  resumption_certificate_sha256:id(85),witness_sha256:a.witness_sha256,witness_domains:2,
  ml_dsa_65:true,slh_dsa_sha2_128f:true,signer_free_replay:true}
const packet={admission:a,preflight:timer(false),approved_ms:32100,live:v}
const result=replay(p,packet)
if (!result.arithmetic_consistent || result.stage_pass || result.live_credit ||
    result.site_outage_ms!==40000 || result.recovery_ns!==30000000000) throw Error('boundary')
const pre=replay(p,{admission:a,preflight:packet.preflight,approved_ms:32100})
if (pre.stage_pass || pre.live_credit || pre.recovery_ns) throw Error('preflight promoted')
let rejections=0
function reject(change) {
  const d=JSON.parse(JSON.stringify(packet))
  change(d)
  try {replay(p,d)} catch (e) {
    if (e instanceof TypeError) throw e
    rejections++
    return
  }
  throw Error('unexpected acceptance of '+change)
}
for (const [path,value] of [
  ['admission.incremental_spend_cents',1],['admission.hosts.0.through_ms',499999],
  ['admission.hosts.1.admin',a.hosts[0].admin],['admission.hosts.0.exclusive_journal',false],
  ['admission.hosts.0.available_bytes',p.planning_floor_bytes],['admission.witness_sha256',a.hosts[1].operator],
  ['admission.build.source','unapproved'],['admission.clock_outside_failed_site',false],
  ['admission.survivor_outside_failed_site',false],['admission.remote_from_receiver',false],
  ['admission.links.1.source_read_us',0],['admission.links.0.rtt_us',[]],['admission.links.1.verified_bytes',2],
  ['approved_ms',33000],['preflight.restored.state_root','wrong'],['preflight.archive_sha256',id(91)],
  ['live.armed_ms',200000],['live.site_unavailable',false],['live.affected_online',1],['live.keys_moved',true],
  ['live.journals_moved',true],['live.new_certificates',1],['live.recovery.prepositioned_bytes',1],
  ['live.recovery.fresh_caches',false],['live.recovery.trial','route-preflight'],
  ['live.recovery.survivor_sha256',a.failed_provider_sha256],['live.recovery.phases_ns.transfer',0],
  ['live.recovery.durable_storage',false],['live.recovery.confirmed_ns','20000000000000001'],
  ['live.recovery.restored.tip','fork'],['live.first_after_parent','fork'],['live.healthy_finality_ms',239999],
  ['live.first_claim_ms',239000],['live.pending_during',3],['live.settled',3],['live.refunded',1],
  ['live.supply_after',1999],['live.pools.1.performers',48],['live.pools.0.provider_recovery_ns',30000000001],
  ['live.slh_dsa_sha2_128f',false],['live.ml_dsa_65',false],['live.signer_free_replay',false]
]) reject(d=>{const keys=path.split('.'), last=keys.pop(); keys.reduce((z,k)=>z[k],d)[last]=value})
for (const get of [d=>d.preflight,d=>d.live.recovery]) reject(d=>{
  const b=get(d)
  b.elapsed_ns++
  b.phases_ns.dispatch++
  b.finished_ns=String(BigInt(b.finished_ns)+1n)
})
console.log(JSON.stringify({synthetic_only:true,valid_controls:2,rejected:rejections,live_credit:0}))
