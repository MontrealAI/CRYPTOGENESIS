"""Versioned capability register. Refuse silent expansion of the native vocabulary."""
from pathlib import Path
import json
from cryptogenesis import ledger
from sovereign_compute import native as n, economic_delegation as mandates
from qualification.unified_rules import STANDARD_LIVE_KINDS

P='Parity on cited history only'
U='Native support, browser path incomplete'
B='Blocked by runtime or genesis'
X='Excluded from this TEST'
registry={}
def add(kind,names,state,entry,web,authority,test):
    for name in names.split():
        key=(kind,name)
        if key in registry or not all([state,entry,web,authority,test]):
            raise ValueError(key)
        registry[key]=(state,entry,web,authority,test)
def tx(names,state,web,authority,test,entry='Ledger._apply'):
    add('ledger',names,state,entry,web,authority,test)
def compute(names,state,web,authority,test,entry='native.apply'):
    add('compute',names,state,entry,web,authority,test)
def service(names,state,entry,web,authority,test):
    add('service',names,state,entry,web,authority,test)

gov='3 of 4 governors + new key possession'
tx('transfer',P,'Reader.send / phone.js','holder','h3,5,15,18 · exact destination, amount, fee, nonce, settlement')
tx('sponsor_account',P,'grant + permit_guest','sponsor + new holder','h2,4 · unique 100 TEST grants despite intervening payment')
tx('register',B,'none','sponsor required','refuse unsponsored registration under native_fees')
tx('sponsor_accounts',B,'none','sponsor + all new holders','requires governed account reservation, reject excess')
tx('rotate',U,'none','holder + proposed keys','advance policy version and refuse old signatures','Ledger._replace_account_policy')
tx('recover',U,'none','recovery policy + proposed keys','recover once and clear consumed recovery policy','Ledger._replace_account_policy')
tx('set_recovery clear_recovery',U,'none','holder, new keys for setup','require both families then revoke recovery and reject use')
tx('replace_validator',P,'Council.motion + Seat.prove',gov,'h9,14 · new seat replays and signs, prior roster cannot authorize alone')
tx('rotate_validator rotate_governor replace_governor',U,'none',gov,'check threshold, occupancy, possession and retired key refusal')
tx('advance_profile',P,'Council.stage','3 governors + designated stage proof','h6,10 · order, exact parent, invalid proof and replay','profile_progression.activate')
tx('admit_capability',P,'StagedCouncil.grow (registry variant)','3 governors + domain reviewer','h18 on registry variant only · exact predecessor and certified storage growth','evolution_registry.activate')
tx('retire_family',B,'none','governors','refuse reducing the two required families to one')
tx('add_validator retire_validator reconfigure_validators',B,'none','governors + roster conditions','fixed cardinality, require enrolled expansion or committee')
tx('admit_reserve',X,'none','research reserve policy','reject on standard live TEST')
tx('set_validator_payee',B,'none','governors','validator economics absent, reject payee changes')
tx('domain_reserve domain_claim domain_cancel domain_settle domain_refund',B,'none','federation counterparties','require enrolled federation and remote evidence')
tx('founder_decision attest_monetary_time reward_contribution budget_disbursement treasury_disbursement',X,'none','financial or institutional authorities','no Financial Genesis powers or real asset routes')
tx('commission_instrument cancel_instrument grow_commission_pages commission_contribution fund_contributions refund_sponsored_work',B,'none','institution or pool policy','require institution or contribution pool configured at genesis')
tx('compute',P,'Party.operation + preview','participant + admitted profile','h7–17 · signed fee and execution match native on covered actions')
for action,actor,rule in [
 ('job_commission','sponsor','h7 lock 40 for distinct principals'),
 ('job_submit','worker','h8 bind evidence to specification'),
 ('job_review','reviewer','h11 approve exact evidence'),
 ('job_accept','sponsor','h12 accept matching verdict'),
 ('job_settle','worker or sponsor','h13 single net worker credit and fresh duplicate refusal')]:
    compute(action,P,'Party.operation + preview',actor,rule,'native_jobs.apply')
compute('job_milestones',U,'preview only','sponsor','lock bundle once and enforce dependencies','native_jobs.commission_bundle')
compute('job_dispute',U,'preview only','worker or sponsor, arbiter reviews','one challenge, require fresh arbiter verdict','native_jobs.apply')
compute('job_cancel job_refund',U,'preview only','worker or eligible sponsor','test open cancellation, expiry, prerequisite and duplicate refund','native_jobs.apply')
compute('grant revoke',U,'preview only','grant owner','pin code, budget, nonce and expiry then reject revoked agent','native._grant')
compute('deploy invoke',B,'contract + preview','deployer or caller','h16–17 integer subset only, match arbitrary valid and invalid modules','native._run')
compute('upgrade',B,'contract + preview','contract owner','migration preview 42, require certified migration and rollback on failure','native._run')
compute('agent_invoke',B,'preview only','authorized agent','enforce dependencies, budget, owner version and revocation on actual contracts','native._run')
compute('omega_quote_licence omega_buy_licence omega_cancel_quote omega_invalidate_qualification',B,'preview only','owner, buyer or authorized invalidator','qualify sealed template and atomic sale, invalidation and stale quotes','omega_commerce.apply')
compute('omega_fund_usage omega_meter_operate',B,'preview only','sponsor and authorized user','enforce windows, unit limits and escrow against actual usage','omega_meter.apply')
compute('capital_reinvest',B,'preview only','proceeds owner','require capital enrollment and exact purchase','omega_capital.apply')
compute('economic_grant economic_act economic_revoke',B,'none','mandate parties','require enrolled economic delegation','economic_delegation.apply')
compute('job_retire',B,'none','eligible retiring party','archive profile omitted, reject retirement','ordinary_job_archive.retire')
compute('wide_economy',B,'none','registered roles','require wide economy configuration','wide_economy.apply')
compute('runtime_call',B,'none','caller + admitted interpreter','requires governed Wasm memory successor and registered guest','portable_runtime.evaluate')
compute('evm_call evm_create evm_wasm_atomic',B,'none','enrolled caller','Prague execution, storage, time and gas parity absent')
service('wallet',P,'wallet.new_keys + Reader','Create / Restore','local holder','h5 encrypted restore, original address and 70 TEST in fresh Chromium context')
service('device-recovery',U,'wallet.sign_message','phone.js','holder','same address and certified state on Mac, Ubuntu and physical iPhone')
service('batch',U,'Ledger.validate_native_batch','none','distinct signers','4 Compute actions, byte and total fuel limits, reject mixed actors and overflow')
service('fee-sponsorship',B,'Ledger._fee_sponsor','none','holder + fee payer','no co-sponsorship profile, refuse unconfigured sponsor')
service('account-state',U,'native_accounts.validate_edge','none','registry storage reviewer and governors','test capacity, root and index before and after migration')
service('batch-transfer',B,'Ledger.native_batch_limit','none','distinct payment holders','one transfer per block in this fixture')
service('domain-read',U,'native_sdk.inspect_application','none','reader','read exact record against certified root')
service('contract-query',B,'native.query','none','reader','compare read-only results, gas and prohibited effects')
service('record-proof',U,'native_sdk.record_proof + verify_record_proof','none','pinned state root','verify member proof, refuse different root')
service('contract-storage',U,'state_pages.index','replay','profile rules','verify all page limits, snapshots and reserved bytes')
service('rounds',P,'LiveNode + verify_certified','Seat.bind/start/step/finish','3 of 4 dual-family seats','audit all certificates and reject deficient proof')
service('checkpoint',P,'history.authenticate','replay','2 of 3 dual-family witnesses','verify historical issuance and reject rollback')
service('receipts',P,'submission.browser_settlement','check_receipt','independent bootstrap + certified history','cold.py · h5 and h18, verify all raw blocks without keys')
service('stale-signer',U,'StandardNativeStore','journal + Web Locks','exclusive operator','stop all processes, fence old seat across devices, resume sole signer or halt')
service('routing',U,'verify_certified','Peers + subscribe','untrusted transport','direct.py · direct bootstrap then HTTP fallback, remote route still required')
service('service',U,'history.authenticate','chain.json + session.json','named operators','prove renewal, sustained quota, quorum, independent copies and takeover')
service('consensus-upgrade storage-upgrade',U,'evolution_transitions.validate_admission','none','governors and component reviewer','enroll and execute approved transition, reject stale client')
service('verification-upgrade',U,'evolution_registry.requirements','none','governors, reviewer and relying client','check predecessor and local verifier enrollment')
service('memory-upgrade guest-interpreter',B,'wasm_memory.validate_descriptor','none','governors + Wasm reviewer','fixed memory and guest interpreter semantics absent')
service('committee-change fee-policy governance-implementation peer-wire finality-construction',B,'evolution_registry.configure','none','designated authorities','missing additional genesis slots, reject unenrolled transitions')
service('financial-genesis production-signing',X,'financial_gate','none','outside TEST','no financial credentials or release workflow')

def catalogue():
    actions=(n.VM_ACTIONS|n.native_jobs.ACTIONS|n.omega_commerce.ACTIONS|n.omega_meter.ACTIONS|
             n.evm.ACTIONS|mandates.ACTIONS|{'grant','revoke',n.native_jobs.BUNDLE_ACTION,n.wide_economy.ACTION,
             n.ordinary_job_archive.ACTION,n.portable_runtime.ACTION,n.omega_capital.ACTION})
    for kind,names in [('ledger',ledger._KINDS),('compute',actions)]:
        found={k for group,k in registry if group==kind}
        if found!=names:
            raise ValueError((kind,found^names))
    if not STANDARD_LIVE_KINDS<=ledger._KINDS:
        raise ValueError('live vocabulary changed')
    evidence=json.loads((Path(__file__).parent/'evidence/comparison.json').read_bytes())
    registry_run=json.loads((Path(__file__).parent/'evidence/registry/comparison.json').read_bytes())
    lines=['# Browser TEST capability register','','Generated by spec.py against v3.3.3. Each parity statement covers the named cases in the 18-block team run or the explicitly marked 19-block registry run only. The register checks dispatch coverage. It cannot confer parity from a fixture or a listed entry point. No public admission.','',
        '| Kind | Capability | Status | Native | Browser | Authority | Acceptance check |',
        '|---|---|---|---|---|---|---|']
    for (kind,name),row in registry.items():
        if row[0]==P and kind!='service' and name!='compute' and name not in (registry_run if name=='admit_capability' else evidence)['steps']:
            raise ValueError('missing history '+name)
        lines.append('| '+' | '.join([kind,name,*row])+' |')
    print(len(ledger._KINDS),'ledger kinds,',len(actions),'Compute actions,',len(registry),'total rows')
    return '\n'.join(lines)+'\n'
if __name__=='__main__':
    import sys
    content=catalogue()
    path=Path(__file__).with_name('CAPABILITIES.md')
    if '--write' in sys.argv:
        path.write_text(content)
    elif path.read_text()!=content:
        raise ValueError('stale capability register')
