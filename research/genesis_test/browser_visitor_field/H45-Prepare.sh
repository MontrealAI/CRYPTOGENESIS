#!/bin/bash
# Community TEST 00001. Offline preparation only, with no vault lookup or unlock.
set -euo pipefail
export PATH=/usr/bin:/bin
unset TAR_OPTIONS PYTHONPATH PYTHONHOME LD_LIBRARY_PATH LD_PRELOAD
umask 077
ulimit -c 0
[[ $(uname -sm) == "Linux x86_64" && $EUID != 0 ]]
cd -- "$(dirname -- "$0")"
src=$PWD
[[ -f Community-00001-Continuity.tar && -f H4-Owner-Proof.zip ]] || {
  echo "Keep the existing Community-00001-Continuity.tar and H4-Owner-Proof.zip beside this script."
  exit 1
}
D=$(mktemp -d "$HOME/.community-h45.XXXXXXXX")
cd "$D"
mkdir kit source source/owner service
cp -- "$src/Community-00001-Continuity.tar" kit.tar
cp -- "$src/H4-Owner-Proof.zip" H4-Owner-Proof.zip
echo '0e4bba5d7b7de83ea63f510c385b4410a08b398c80abeb190db18aa58df669c4  kit.tar' | sha256sum --quiet -c -
echo 'db44b05db2df7235024bf9441205a0c665ad12c1faf183d1e6a24090a9bfafe8  H4-Owner-Proof.zip' | sha256sum --quiet -c -
tar xf kit.tar -C kit --no-same-owner ./community-00001-TEST.tar ./research/genesis_test/browser_visitor_field ./research/genesis_test/browser_visitor_service
tar xf kit/community-00001-TEST.tar --no-same-owner sovereign-validator-TEST.tar.gz adapters/trial_grants.py
echo 'a46cd79931027cbcff6e66806cf6071e1d745dd64dcdc06fb74480bd5df6ec33  sovereign-validator-TEST.tar.gz' | sha256sum --quiet -c -
tar xzf sovereign-validator-TEST.tar.gz --no-same-owner
F=kit/research/genesis_test/browser_visitor_field
for name in guarded_h2_round h3_payment_readback owner_h4_witness owner_local_h4 payment_provider_gate payment_provider_stdio payment_seat_mount payment_h4_report_barrier owner/owner_session; do
  cp "$F/$name.py" "source/$name.py"
done
cp kit/research/genesis_test/browser_visitor_service/operator_{grant_courier,sponsor_handoff,vault_binding}.py service/
cat > source/fresh_h45_owner.py <<'END_H45_SOURCE'
"""Private owner-side protocol. No network, unlock, shell, or key export.

Only call from measured local custody after validating the independently
pinned run decision, four readbacks, provider controls and owner channel.
Use the existing vault-bound journal and two enrolled witness callbacks.
"""
from copy import deepcopy
from hashlib import sha256
from cryptogenesis import history
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from fresh_h45_receipts import check_floor, check_intent, registration, settlement, scope, need
from fresh_h45_provider import inspect, digest, pin
from h3_payment_readback import verified_h3_renewal


class Owner:
    def __init__(self, funded, plan, decision, approved_pin, ttl, backend, clock, confirm, claim):
        self.plan = deepcopy(plan)
        self.floor = check_floor(funded)
        self.bank = scope(funded,ttl)
        self.profile = funded["profile"]
        self.policy = self.profile["policy"]
        self.funded, self.ttl = funded, ttl
        self.clock, self.confirm, self.claim = clock, confirm, claim
        self.backend = backend
        self.stop = plan["stop"]["at"]
        self.run = plan["run"]
        self.authority = approved_pin
        expected = dict(schema="community-00001-private-fresh-h45/1",run=self.run,
                        plan=inspect(self.plan)["plan_sha"],retained=digest(funded["retained"]),
                        reports=decision["reports"],channel=self.plan["owner_channel"])
        need(pin(expected["reports"]) and canonical(decision)==canonical(expected)
             and digest(expected)==approved_pin and digest(self.bank)==plan["sponsor_scope"])
        self.reports = expected["reports"]
        self.phase = "renew"
        self.window()

    def window(self):
        now = int(self.clock())
        need(self.plan["approved_from"] <= now < self.stop < now+self.policy["maximum_age_seconds"])
        need(self.confirm(self.authority,self.reports,self.run,self.stop) is True)
        need(int(self.clock()) < self.stop)

    def begin(self, phase, ref):
        self.window()
        need(self.phase == phase and pin(ref))
        self.phase = "hold"
        need(self.claim(self.run,phase,ref) is True)
        self.window()

    def renew(self, sign_fragments):
        self.begin("renew",digest(self.funded["retained"]))
        now = int(self.clock())
        need(now > self.funded["anchor"]["issued_at"])
        cp = history.assemble(sign_fragments(self.floor,now))
        self.anchor,_ = verified_h3_renewal(self.floor,self.funded["retained"],cp,
            tip_pin=self.floor.tip,retained_pin=digest(self.funded["retained"]),
            witness_policy=self.policy,witness_pin=self.profile["pin"],backend=self.backend,
            now=int(self.clock()),stop=self.stop)
        self.window()
        self.phase = "sponsor"
        return cp

    def sponsor(self, request, independently_seen_id, journal_once):
        request = deepcopy(request)
        self.begin("sponsor",independently_seen_id)
        self.grant_id = independently_seen_id
        self.account = check_intent(self.funded,request,self.grant_id,self.ttl)
        self.window()
        # Trusted local courier holds a journaled envelope, never submits here.
        signed = deepcopy(journal_once(self.bank.copy(),request))
        need(set(signed)=={"body","proof","signatures","approvals"} and signed["approvals"]=={}
             and canonical(signed["body"])==canonical(request["body"])
             and canonical(signed["proof"])==canonical(request["proof"]))
        from cryptogenesis.certified_time import preview_at_head
        preview_at_head(self.floor,[signed])
        self.sponsor_id = transaction_id(signed)
        self.window()
        self.phase = "registration"
        return signed

    def witness(self, height, seal, independently_seen_id, sign_fragments):
        need(type(height) is int and height in (4,5))
        phase = "registration" if height==4 else "payment"
        self.begin(phase,independently_seen_id)
        seal = deepcopy(seal)
        if height==4:
            need(self.sponsor_id==independently_seen_id)
            head, account = registration(self.funded,seal,self.sponsor_id,self.grant_id,self.ttl)
            need(account==self.account)
            self.four = seal
        else:
            head = settlement(self.funded,self.four,self.sponsor_id,self.grant_id,
                              self.ttl,seal,independently_seen_id)
        self.window()
        now = int(self.clock())
        fragments = sign_fragments(head,now)
        cp = history.assemble(fragments)
        anchor,keys = history.authenticate(self.policy,self.profile["pin"],cp,
            at_unix=int(self.clock()),minimum_height=height,previous=self.anchor,backend=self.backend)
        need(len(fragments)==len(cp["approvals"])==2 and anchor["height"]==height
             and anchor["state_root"]==head.state_commitment() and anchor["block_id"]==head.tip
             and anchor["issued_at"]==now and cp["statement"]["valid_until"]>self.stop)
        history._observes_history(keys,anchor)(head,seal["native_block"])
        self.window()
        self.anchor = anchor
        self.phase = "payment" if height==4 else "done"
        return dict(schema="community-00001-next-checkpoint/1",txid=independently_seen_id,
                    seal_digest=sha256(canonical(seal,max_bytes=head.round_envelope_budget)).hexdigest(),
                    checkpoint=cp,witness_fragments=fragments)
END_H45_SOURCE
cat > source/fresh_h45_journal.py <<'END_H45_SOURCE'
"""Bridge Owner.sponsor to the measured Ubuntu sponsor journal.

No vault, network, keystore or unlock interface. Use a clean isolated native
process and the existing enrolled sponsor binding inside local custody only.
"""
from pathlib import Path
import sys

from cryptogenesis import wallet
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from owner.owner_session import deps, DEPS
from owner_local_h4 import read, decode, private
from fresh_h45_receipts import need, digest
from fresh_h45_owner import Owner


def measured(directory):
    root=private(directory)
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    need({f.name for f in root.iterdir()}==set(DEPS))
    names={Path(file).stem for file in DEPS}
    need(not names.intersection(sys.modules))
    bindings=deps(root)
    for name in names:
        module=sys.modules[name]
        need(Path(module.__file__).resolve(strict=True)==root/(name+".py"))
    return bindings


def held_journal(owner, directory, bindings, signer):
    """Use a persistent owner directory. Never recycle or clear a prior claim."""
    need(isinstance(owner,Owner))
    root=private(directory)
    _,package,hold,handoff=bindings
    from operator_grant_courier import make_request
    run=owner.run
    owner.window()
    def exact_scope():
        owner.window()
        need(owner.run==run and owner.phase=="hold"
             and digest(owner.bank)==owner.plan["sponsor_scope"])
        return owner.floor
    def sign(message):
        exact_scope()
        return signer(message)
    def once(bank,request):
        need(canonical(bank)==canonical(owner.bank) and digest(request)==owner.grant_id)
        exact_scope()
        stage=root/run
        stage.mkdir(mode=0o700)
        wallet.sync_directory(root)
        session=handoff(root/"sponsor-journal",scope=bank,
            expected_scope_sha256=owner.plan["sponsor_scope"],verified_view=exact_scope,
            tip_at=lambda height:exact_scope().tip if height==3 else None,
            enqueue_once=hold,verify_receipt=lambda _:None,sign_sponsor=sign)
        data=make_request(bank,request["body"],request["proof"])
        incoming=stage/"request.json"
        outgoing=stage/"held.json"
        wallet.write_json(incoming,data,max_bytes=262144)
        result=package(session,incoming,data["request_id"],outgoing)
        exact_scope()
        response=decode(read(outgoing,262144),262144)
        need(response["request_id"]==data["request_id"]
             and result["id"]==response["txid"]==transaction_id(response["envelope"]))
        return response["envelope"]
    return once
END_H45_SOURCE
cat > source/fresh_h45_claims.py <<'END_H45_SOURCE'
"""Use a single persistent owner-only directory per control location.
Loss of this directory requires journal and validator reconciliation first.
Do not allocate a new directory for a second run on the same floor.
"""
import os
import stat
from pathlib import Path
from cryptogenesis.codec import canonical
from fresh_h45_provider import H3, digest, pin
from fresh_h45_receipts import need

ALLOWED = {"controller":{"run","sponsor","admit-4","admit-5"},
           "owner":{"renew","sponsor","registration","payment"}}


def journal(directory, role, run, decision):
    path = Path(directory)
    need(role in ALLOWED and pin(run) and pin(decision) and path.is_absolute()
         and path.resolve(strict=True)==path)
    original = path.stat()
    need(stat.S_ISDIR(original.st_mode) and stat.S_IMODE(original.st_mode)==0o700
         and original.st_uid==os.geteuid())

    def claim(actual_run, phase, reference):
        need(actual_run==run and phase in ALLOWED[role] and pin(reference))
        # Sponsor and admissions are unique even across rotated run identifiers.
        key = run if phase in ("run","renew") else digest({"floor":H3,"nonce":1})
        name = f"fresh-{role}-{phase}-{key}.claim"
        data = canonical(dict(role=role,phase=phase,run=run,decision=decision,
                              floor=H3,reference=reference))+b"\n"
        d = os.open(path,os.O_DIRECTORY|os.O_NOFOLLOW|os.O_RDONLY|os.O_CLOEXEC)
        try:
            st = os.fstat(d)
            need(os.path.samestat(original,st) and st.st_uid==os.geteuid()
                 and stat.S_IMODE(st.st_mode)==0o700)
            fd = os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,
                         0o600,dir_fd=d)
            with os.fdopen(fd,"wb") as f:
                need(f.write(data)==len(data))
                f.flush()
                os.fsync(f.fileno())
            os.fsync(d)
            return True
        finally:
            os.close(d)
    return claim
END_H45_SOURCE
cat > source/fresh_h45_binding.py <<'END_H45_SOURCE'
"""Bind independently observed H3 diagnostics to the subsequent H4/H5 run."""
from copy import deepcopy
from fresh_h45_provider import H3, SEATS, inspect, pin
from fresh_h45_receipts import need, check_floor, scope as sponsor
from payment_provider_stdio import digest, checked_scope
from payment_h4_report_barrier import bind_reports


def read_floor(plan, funded, ttl, preflight, preflight_pin, reports, expected, now):
    """Preflight is separately authorized before the seat observations exist."""
    plan_id=inspect(plan)["plan_sha"]
    head=check_floor(funded)
    need(sponsor(funded,ttl)["first_nonce"]==1
         and digest(sponsor(funded,ttl))==plan["sponsor_scope"])
    need(plan["approved_from"]<=now<plan["stop"]["at"] and pin(preflight_pin))
    scope=checked_scope(preflight,preflight_pin)
    devices={n:plan["seats"][n]["volume"] for n in SEATS}
    need(scope["run"]==plan["run"] and scope["stop"]==plan["stop"]["at"]
         and scope["h3_tip"]==H3 and scope["devices"]==devices)
    retained=digest(funded["retained"])
    state=head.state_commitment()
    for n in SEATS:
        row=expected[n]
        need(row["chain"]==head.chain_id and row["state"]==state and row["stored_floor"]==retained
             and row["binding"]==plan["seats"][n]["binding"]
             and row["approval_sha256"]==plan["seats"][n]["approval"])
    verified,_=bind_reports(scope,preflight_pin,reports,expected,now=now)
    # Commit to the four observed rows, not to a hash containing its own future decision.
    rows=deepcopy(verified["seats"])
    intent=dict(schema="community-00001-private-fresh-h45/1",run=scope["run"],
                plan=plan_id,retained=retained,reports=digest(rows),channel=plan["owner_channel"])
    return intent,rows


def bind_active(plan, intent, approved_pin, rows, now):
    """Consumes an independently authenticated pin. Does not create approval."""
    need(pin(approved_pin) and digest(intent)==approved_pin and intent["plan"]==inspect(plan)["plan_sha"])
    need(set(intent)=={"schema","run","plan","retained","reports","channel"}
         and intent["schema"]=="community-00001-private-fresh-h45/1"
         and intent["channel"]==plan["owner_channel"] and intent["run"]==plan["run"]
         and set(rows)==set(SEATS) and digest(rows)==intent["reports"]
         and type(now) is int and plan["approved_from"]<=now<plan["stop"]["at"])
    scope=dict(run=plan["run"],stop=plan["stop"]["at"],decision=approved_pin,
               h3_tip=H3,devices={s:plan["seats"][s]["volume"] for s in SEATS})
    sp=digest(scope)
    checked_scope(scope,sp)
    for n in SEATS:
        row=rows[n]["report"]
        need(rows[n]["device"]==scope["devices"][n] and row["seat"]==n and row["tip"]==H3
             and row["stored_floor"]==intent["retained"] and row["pending"]==[]
             and row["active_round"] is False and row["mount_read_only"] is True)
    return scope, dict(scope=sp,run=scope["run"],reports=digest(dict(scope=sp,seats=rows)))


def phase_packet(scope,seat,height,record):
    need(seat in SEATS and type(height) is int and height in (4,5))
    need(set(record)==({"parent","txid","grant_id"} if height==4 else {"parent","txid"}))
    need(pin(record["txid"]) and ((height==4 and pin(record["grant_id"]) and record["parent"]==H3)
         or (height==5 and isinstance(record["parent"],str) and record["parent"]!=H3)))
    return dict(scope=digest(scope),run=scope["run"],seat=seat,height=height,record=deepcopy(record))


def consume_phase(scope,seat,height,packet):
    need(packet==phase_packet(scope,seat,height,packet["record"]))
    return deepcopy(packet["record"])
END_H45_SOURCE
cat > source/fresh_h45_receipts.py <<'END_H45_SOURCE'
"""Private H3 -> H4 registration -> H5 payment. No signer or submission.

Use certified_funded_floor as input. Caller authenticates current witnesses,
live state, custody, exact approval and independent physical Safari IDs.
The older payment-only H4 authorization is deliberately incompatible.
"""
from hashlib import sha256
from cryptogenesis import ledger
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from qualification.unified_network import verify_certified
from payment_provider_gate import H3


def need(ok):
    if not ok:
        raise ValueError("fresh wallet scope or native evidence differs")


def digest(value):
    return sha256(canonical(value)).hexdigest()


def check_floor(funded):
    head = funded["head"]
    accounts = head.state["accounts"]
    old = funded["grant_account"]
    need(head.height == 3 and head.tip == H3 and head.chain_id == funded["profile"]["chain"])
    need(head.genesis["native_asset"] == {"symbol":"TEST","decimals":0}
         and head.genesis["native_fees"] == {"collector":"fees","transfer":9,"registration":14})
    need(old.startswith("wallet-") and accounts[old]["balance"] == 100
         and accounts[old]["nonce"] == 0 and accounts["sponsor"]["nonce"] == 1
         and accounts["sponsor"]["balance"] == 9685
         and sum(a["balance"] for a in accounts.values()) == 10000)
    return head


def scope(funded, ttl):
    head = check_floor(funded)
    need(type(ttl) is int and ttl > 0)
    return dict(chain=head.chain_id, floor_height=3, floor_tip=H3, sponsor="sponsor",
                sponsor_policy_sha256=digest(head.state["accounts"]["sponsor"]["policy"]),
                first_nonce=1, amount=100, registration_fee=14, grants=1, ttl_blocks=ttl)


def check_intent(funded, request, owner_grant_id, ttl):
    head = check_floor(funded)
    need(set(request) == {"body","proof"} and digest(request) == owner_grant_id)
    body = request["body"]
    payload = body["payload"]
    account, policy = payload["account"], payload["policy"]
    state = head.state
    need(account == "wallet-" + digest(policy)[:40] and account not in state["accounts"])
    need(policy["threshold"] == 2 and policy["version"] == 1
         and set(policy["keys"]) == {"ml-dsa-65","slh-dsa-sha2-128f"})
    need(type(ttl) is int and ttl > 0)
    expected = head.transaction("sponsor_account","sponsor",
        dict(account=account, policy=policy, amount=100),valid_for=ttl)
    need(canonical(expected) == canonical(body) and expected["nonce"] == 1)
    head._payment(state,"sponsor_account","sponsor",payload)
    head._authorize(policy,request["proof"],ledger.proof_message(expected),
                    state["retired_families"],all_keys=True)
    return account


def single(seal, independently_pinned_id):
    block = seal["native_block"]
    txs = block["body"]["transactions"]
    need(len(txs) == 1 and len(block["certificate"]) == 3
         and transaction_id(txs[0]) == independently_pinned_id)
    return txs[0]


def check_accounts(parent, child, changes, new=None):
    before, after = parent.state["accounts"], child.state["accounts"]
    need(child.height == parent.height + 1 and child.chain_id == parent.chain_id)
    need(set(after) == set(before) | ({new} if new else set()))
    for name, previous in before.items():
        amount, nonce = changes.get(name,(0,0))
        expected = dict(previous, balance=previous["balance"]+amount,
                        nonce=previous["nonce"]+nonce)
        need(after[name] == expected)
    need(sum(a["balance"] for a in after.values()) == 10000)


def registration(funded, seal4, sponsor_txid, owner_grant_id, ttl):
    parent = check_floor(funded)
    tx = single(seal4,sponsor_txid)
    new = check_intent(funded,dict(body=tx["body"],proof=tx["proof"]),owner_grant_id,ttl)
    child = verify_certified(parent,seal4)
    check_accounts(parent,child,{"sponsor":(-114,1),"fees":(14,0)},new)
    row = child.state["accounts"][new]
    need(row["balance"] == 100 and row["nonce"] == 0
         and row["policy"] == tx["body"]["payload"]["policy"])
    return child, new


def settlement(funded, seal4, sponsor_txid, owner_grant_id, ttl, seal5, safari_payment_id):
    parent, new = registration(funded,seal4,sponsor_txid,owner_grant_id,ttl)
    tx = single(seal5,safari_payment_id)
    expected = parent.transaction("transfer",new,dict(to="alice",amount=7),valid_for=100)
    need(canonical(tx["body"]) == canonical(expected) and expected["nonce"] == 0)
    child = verify_certified(parent,seal5)
    check_accounts(parent,child,{new:(-16,1),"alice":(7,0),"fees":(9,0)})
    return child
END_H45_SOURCE
cat > source/fresh_h45_provider.py <<'END_H45_SOURCE'
"""Fresh H4/H5 provider/window check, no provider mutation API or simulated authority.

The existing Mac Studio provider adapter must independently authenticate the
reported controls and compare them with actual AWS readback, not populate this
schema from the plan. This module prepares/checks evidence only.
"""
from hashlib import sha256
from cryptogenesis.codec import canonical, loads
from guarded_h2_round import RUNTIME, SEATS, ensure
from payment_provider_stdio import pin

STAGES=("stopped","validators-only","gateway-ready","closed")
GENESIS="91a46050af0da613c3f6f7e885c7f58dcec8f7ee0c9f3992f70704af4b724a70"
H3="0acc258fcc7daeba04d5abf8123a2985b11ce5d96953ca921133e31ec63da4985deb10f07072e9a3581e7ce24eef2871:35fb72f310860d449c954e5bf7e354dacd5ef105a59579ecc0e09c31aa313f963fd4487f5c34ce3282bfe28cab21a2fe"
ACTION={"test_only":True,"fresh_payments":1,"recipient":"alice","amount":7,"fee":9,
        "new_grant":True,"grant_count":1,"grant_nonce":1,"grant_amount":100,
        "grant_fee":14,"grant_height":4,"payment_height":5,"original_wallet_excluded":True,"new_genesis":False,"public_opening":False,
        "additional_instances":False,"incremental_cad_cents":0}


def digest(doc):return sha256(canonical(doc)).hexdigest()


def inspect(plan):
    ensure(set(plan)=={"schema","run","runtime","genesis","floor","bundle","bootstrap","gateway_build",
          "owner_source","seats","gateway","stop","cleanup","baseline","approved_from","expires","action","sponsor_scope","owner_channel","phone_route"}
           and plan["schema"]=="community-00001-private-fresh-h45-provider-plan/1"
           and plan["runtime"]==RUNTIME and plan["genesis"]==GENESIS and plan["floor"]==H3
           and canonical(plan["action"])==canonical(ACTION)
           and all(pin(plan[k]) for k in ("run","bundle","bootstrap","gateway_build","owner_source","baseline","sponsor_scope","owner_channel","phone_route"))
           and type(plan["approved_from"]) is type(plan["expires"]) is int
           and 0<plan["approved_from"]<plan["expires"],"invalid exact private H4/H5 plan")
    ensure(set(plan["seats"])==set(SEATS),"require four original validators")
    for row in plan["seats"].values():
        ensure(set(row)=={"host","volume","fingerprint","binding","approval"}
               and all(pin(v) for v in row.values()),"unbound original validator")
    for k in ("host","volume","fingerprint","binding","approval"):
        ensure(len({row[k] for row in plan["seats"].values()})==4,"shared original validator binding")
    gateway=plan["gateway"]
    ensure(set(gateway)=={"host","fingerprint"} and all(pin(v) for v in gateway.values()),"unbound gateway")
    hosts={row["host"] for row in plan["seats"].values()}|{gateway["host"]}
    ensure(len(hosts)==5,"gateway is not separate")
    stop,cleanup=plan["stop"],plan["cleanup"]
    ensure(set(stop)=={"control","targets","at"} and set(cleanup)=={"control","at"}
           and pin(stop["control"]) and pin(cleanup["control"])
           and stop["control"]!=cleanup["control"] and set(stop["targets"])==hosts
           and len(stop["targets"])==5
           and type(stop["at"]) is type(cleanup["at"]) is int
           and plan["approved_from"]<stop["at"]<=cleanup["at"]<=plan["expires"],
           "independent STOP and removal are not bound to the original five and the approved window")
    return {"plan_sha":digest(plan),"stage":"inactive","can_activate":False}


def verify(plan, observation, challenge, phase, earliest, now):
    """Validate an already authenticated provider observation; never manufacture it."""
    base=inspect(plan)
    ensure(phase in STAGES and type(earliest) is type(now) is int and pin(challenge)
           and set(observation)=={"challenge","plan_sha","observed_at","hosts","stop","cleanup","baseline",
                                 "temporary_rules","budget_cad_cents","free_plan","phase","gateway_private"}
           and observation["challenge"]==challenge and observation["plan_sha"]==base["plan_sha"]
           and observation["phase"]==phase and type(observation["observed_at"]) is int
           and earliest<=observation["observed_at"]<=now
           and observation["baseline"]==plan["baseline"] and observation["free_plan"] is True
           and type(observation["budget_cad_cents"]) is int and observation["budget_cad_cents"]==0,
           "unverified, stale or out-of-scope provider result")
    expected={}
    for row in plan["seats"].values():
        expected[row["host"]]=dict(volume=row["volume"],fingerprint=row["fingerprint"],
          status="stopped" if phase in ("stopped","closed") else "running")
    gateway=plan["gateway"]
    expected[gateway["host"]]=dict(volume=None,fingerprint=gateway["fingerprint"],
                                  status="running" if phase=="gateway-ready" else "stopped")
    ensure(observation["hosts"]==expected,"original host/volume/provider status differs")
    armed=phase!="closed"
    ensure(observation["stop"]==dict(plan["stop"],armed=armed)
           and observation["cleanup"]==dict(plan["cleanup"],armed=armed)
           and observation["temporary_rules"] is (phase=="gateway-ready")
           and observation["gateway_private"] is (phase=="gateway-ready"),
           "independent cutoff, access cleanup or gateway privacy was not verified")
    if armed:
        ensure(plan["approved_from"]<=now<plan["stop"]["at"],"approved private run is not current")
    else:
        ensure(earliest>=plan["approved_from"],"closure evidence predates run")
    return loads(canonical(observation))
END_H45_SOURCE
cat > source/prepare_fresh_h45_deps.py <<'END_H45_SOURCE'
"""Offline source packaging only. Never opens custody, proof or wallet files.

Use a local checkout of CRYPTOGENESIS 60e3660116816a9395c1cc841ce34198d94f8792
and the authenticated validator TEST distribution's adapters/trial_grants.py.
The output must be a new directory inside a private operator location.
"""
from hashlib import sha256
import os
from pathlib import Path
from owner.owner_session import DEPS


def prepare(service,trial,out):
    files={}
    for name,pin in DEPS.items():
        source=trial if name=="trial_grants.py" else service/name
        if source.is_symlink() or not source.is_file() or source.stat().st_size>131072:
            raise ValueError("unexpected sponsor source")
        raw=source.read_bytes()
        if sha256(raw).hexdigest()!=pin:
            raise ValueError("sponsor source mismatch: "+name)
        files[name]=raw
    if out.parent.resolve(strict=True)!=out.parent or out.parent.stat().st_uid!=os.geteuid() or out.parent.stat().st_mode&0o077:
        raise ValueError("private output parent required")
    out.mkdir(mode=0o700)
    for name,raw in files.items():
        with (out/name).open("xb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
    return len(files)


if __name__=="__main__":
    import sys
    print("Verified source files",prepare(*map(Path,sys.argv[1:])))
END_H45_SOURCE
cat > service/adapter.py <<'END_H45_SOURCE'
"""Disposable TEST adapter; no listeners, keys, or live configuration.

The supplied view must be independently verified and authoritative for the pinned
TEST chain. The submit callback is not an authority for finality. Receipt reads
must be verified locally, not taken from the gateway's status response.
"""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import re
import sqlite3

from cryptogenesis import ledger, submission
from cryptogenesis.codec import canonical, loads
from cryptogenesis.certified_time import preview_at_head
from trial_grants import FAMILIES, checked_message


class Journal:
    def __init__(self, path, chain_id, verified_view, native_submit, verify_receipt):
        self.path = Path(path)
        self.chain_id = chain_id
        self.view = verified_view
        self.submit = native_submit
        self.verify_receipt = verify_receipt
        with closing(self._connect()) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS journal (
                chain TEXT NOT NULL, slot TEXT NOT NULL, intent BLOB NOT NULL,
                txid TEXT NOT NULL, signed BLOB NOT NULL,
                PRIMARY KEY(chain,slot), UNIQUE(chain,txid))""")
            db.execute("""CREATE TABLE IF NOT EXISTS grant_nonce (
                chain TEXT NOT NULL, sponsor TEXT NOT NULL, nonce INTEGER NOT NULL,
                txid TEXT NOT NULL, PRIMARY KEY(chain,sponsor,nonce))""")

    def _connect(self):
        db = sqlite3.connect(self.path, isolation_level=None)
        db.execute("PRAGMA synchronous=FULL")
        return db

    def _stage_once(self, slot, intent, build, *, grant_body=None):
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                row = db.execute("SELECT intent,txid FROM journal WHERE chain=? AND slot=?",
                                 (self.chain_id, slot)).fetchone()
                if row:
                    if row[0] != intent:
                        raise ValueError("different intent already reserved")
                    db.execute("COMMIT")
                    return row[1]
                if grant_body is not None:
                    sponsor, nonce = grant_body["actor"], grant_body["nonce"]
                    if db.execute("SELECT 1 FROM grant_nonce WHERE chain=? AND sponsor=? AND nonce=?",
                                  (self.chain_id, sponsor, nonce)).fetchone():
                        raise ValueError("sponsor nonce already reserved; reconcile first")
                item = build()
                wire = canonical(item)
                txid = submission.transaction_id(item)
                db.execute("INSERT INTO journal VALUES(?,?,?,?,?)",
                           (self.chain_id, slot, intent, txid, wire))
                if grant_body is not None:
                    db.execute("INSERT INTO grant_nonce VALUES(?,?,?,?)",
                               (self.chain_id, sponsor, nonce, txid))
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        # Commit before side effects; never resend automatically. A crash before
        # dispatch leaves an Unknown to be resolved by exact ID/certified history.
        self.submit(wire)
        return txid

    def _test_view(self):
        chain = self.view()
        if (chain.chain_id != self.chain_id or
            chain.genesis.get("native_asset") != {"symbol": "TEST", "decimals": 0}):
            raise ValueError("unexpected chain or asset")
        return chain

    def grant(self, roster, body, proof, sign_sponsor):
        account = body["payload"]["account"]
        if (body["actor"] != "sponsor" or body["kind"] != "sponsor_account" or
            not re.fullmatch(r"wallet-[a-z0-9]{1,48}", account)):
            raise ValueError("invalid private grant")
        slot = "grant:" + account
        intent = canonical({"roster": list(map(list, roster)), "body": body, "proof": proof})

        def build():
            message = checked_message(self._test_view(), self.chain_id, roster, body, proof)
            return ledger.envelope(body, sign_sponsor(message), proof=proof)

        return self._stage_once(slot, intent, build, grant_body=body)

    def grant_fresh(self, body, proof, sign_sponsor, *, sponsor, amount, max_grants,
                    ttl_blocks):
        """Disposable policy, no roster; custody and route exposure are external."""
        account, policy = body["payload"]["account"], body["payload"]["policy"]
        if (type(amount) is not int or amount <= 0 or type(max_grants) is not int
            or max_grants <= 0 or type(ttl_blocks) is not int or ttl_blocks < 1
            or type(body["valid_until"]) is not int
            or type(body["nonce"]) is not int or not 0 <= body["nonce"] < max_grants
            or body["kind"] != "sponsor_account" or body["actor"] != sponsor
            or set(policy) != {"keys", "threshold", "version"} or policy["threshold"] != 2
            or policy["version"] != 1 or set(policy["keys"]) != FAMILIES
            or len(set(policy["keys"].values())) != 2
            or account != "wallet-" + sha256(canonical(policy)).hexdigest()[:40]):
            raise ValueError("invalid fresh TEST grant")
        intent = canonical({"body":body, "proof":proof, "sponsor":sponsor, "amount":amount,
                            "max_grants":max_grants, "ttl_blocks":ttl_blocks})
        def build():
            chain = self._test_view()
            state = chain.state
            bank = state["accounts"].get(sponsor)
            fee = chain.genesis.get("native_fees", {}).get("registration")
            remaining = body["valid_until"]-chain.height
            if (bank is None or account in state["accounts"] or not 0 < remaining <= ttl_blocks
                or type(fee) is not int or bank["balance"] < amount + fee
                or bank["nonce"] != body["nonce"]):
                raise ValueError("fresh TEST sponsor capacity unavailable")
            expected = chain.transaction("sponsor_account", sponsor,
                {"account":account, "policy":policy, "amount":amount}, valid_for=remaining)
            if canonical(expected) != canonical(body):
                raise ValueError("fresh grant differs from native intent")
            chain._payment(state, expected["kind"], sponsor, expected["payload"])
            chain._authorize(policy, proof, ledger.proof_message(expected),
                             state["retired_families"], all_keys=True)
            return ledger.envelope(expected, sign_sponsor(ledger.tx_message(expected)), proof=proof)
        return self._stage_once("grant:"+account, intent, build, grant_body=body)

    def payment(self, wire):
        self._test_view()
        item = loads(wire)
        if canonical(item) != wire or item["body"]["kind"] != "transfer":
            raise ValueError("expected canonical native transfer")
        body = item["body"]
        def build():
            # Verify the signed native transfer before a durable nonce reservation.
            preview_at_head(self._test_view(), [item])
            return item
        return self._stage_once("pay:" + body["actor"] + ":" + str(body["nonce"]), wire, build)

    def reconcile(self, txid):
        if not re.fullmatch(r"[0-9a-f]{64}", txid):
            raise ValueError("invalid transaction identifier")
        with closing(self._connect()) as db:
            known = db.execute("SELECT 1 FROM journal WHERE chain=? AND txid=?",
                               (self.chain_id, txid)).fetchone()
        if not known:
            return {"id": txid, "status": "Unknown"}
        try:
            self._test_view()
            receipt = self.verify_receipt(txid)
        except (OSError, ValueError, LookupError):
            receipt = None
        if not isinstance(receipt, dict) or receipt.get("id") != txid:
            return {"id": txid, "status": "Unknown"}
        return {"id": txid, "status": "Finalized", "receipt": receipt}

END_H45_SOURCE
cat > SOURCE.sha256 <<'END_HASHES'
f42b0c75ada63520d1dceb081572bee06e983c37632fd568c26b3932412057e3  source/guarded_h2_round.py
627cf4714fbfd4a148f471c7d21c4403b49532529c5442cb28d4da1fd1be8949  source/h3_payment_readback.py
5b1d23540dd044b5dc38106de0dfbc48cd3ad24e266ddba93cf458b9b76b0d66  source/owner_h4_witness.py
94d23a0ad19dc8ce181a0d306243ed5635432ff791e3a069f626bc5963f7c104  source/owner_local_h4.py
e713f146f51ca29af90817c9574403aeffddf447ac67792827cb11d17ccaf2c1  source/payment_provider_gate.py
36075e30ced40142baed2dbd05bf6e9836601320de221cadecb389eeff49f8c2  source/payment_provider_stdio.py
19d0f6ca85b1ef64b4a61bc7ac0725e4556d0d91c37b0775348450acb1f69ff3  source/payment_seat_mount.py
6b876ca0de83fa5a401a8feb5f3287a6c58395cb2e96e878e2d6e0377949106e  source/payment_h4_report_barrier.py
0bb97f207f2f9ad0ce6cdbeeecc744fbc52d3b3e9f8d17d3fc381e99d183e9ab  source/owner/owner_session.py
816ccd02a849eca995d11d96cdb57dbb3ec2f023445454d6b12ed1d1dbe221f7  source/fresh_h45_owner.py
bf1ec3f1a83ec7f0f91e6ab528c4baabdbafdb465b8dc1c477ef834bfe919fa7  source/fresh_h45_journal.py
5be7414b0107edcb05a5e01121ded07c2a5585823e1e17b899c5e95e623eb5a0  source/fresh_h45_claims.py
9c277af309188427dfb095d23d2f5a90110ea283fb9179a2caa480a0f00bc3aa  source/fresh_h45_binding.py
6c6408b97e9cdae6a46f2f4b08d1efa694c4cb51aff9b91f99b1f813e3b11030  source/fresh_h45_receipts.py
676adabd37d49419f4a0829028d3f3619b514d1585eca8543a845cc2dfa90b0e  source/fresh_h45_provider.py
e1918e73d9e4d57415d23851268d9b9321e2901e2a4d6dda3227ce4acfa2ff48  source/prepare_fresh_h45_deps.py
4036b56c839a7b803411e5ca89c44b3bcfd0470d66423b42b1fdf8d3b96db0db  service/adapter.py
END_HASHES
sha256sum --quiet -c SOURCE.sha256
S="$D/SOVEREIGN-Validator-TEST"
env -i PATH=/usr/bin:/bin HOME="$D" LD_LIBRARY_PATH="$S/candidate/lib" CRYPTOGENESIS_BUNDLED_LIBCRYPTO="$S/candidate/lib/libcrypto.so.3" CRYPTOGENESIS_LIBSODIUM="$S/candidate/lib/libsodium.so.23" "$S/python/bin/python3.12" -ISB - "$S/candidate/baseline" "$D/source" <<'PY'
import sys,hashlib,zipfile,json
sys.path[:0]=sys.argv[1:3]
from cryptogenesis.crypto import OpenSSLCrypto
from h3_payment_readback import certified_funded_floor
from fresh_h45_receipts import check_floor
from fresh_h45_provider import H3,GENESIS
from pathlib import Path
proof=Path('H4-Owner-Proof.zip')
if hashlib.sha256(proof.read_bytes()).hexdigest()!='db44b05db2df7235024bf9441205a0c665ad12c1faf183d1e6a24090a9bfafe8':raise ValueError
with zipfile.ZipFile(proof) as z:
 pins=json.loads(z.read('proof-pins.json'))
 if pins['genesis']!=GENESIS or pins['h3_tip']!=H3:raise ValueError
 funded=certified_funded_floor(z.read('public-profile.json'),[z.read(f'seal-{i}.json') for i in (1,2,3)],z.read('retained-witnessed-3.json'),pins,OpenSSLCrypto())
check_floor(funded)
from fresh_h45_owner import Owner
from fresh_h45_journal import measured
from fresh_h45_claims import journal
from fresh_h45_binding import read_floor
from fresh_h45_receipts import scope,digest
from prepare_fresh_h45_deps import prepare
root=Path.cwd()
if prepare(root/"service",root/"adapters/trial_grants.py",root/"deps")!=5:raise ValueError
if len(measured(root/"deps"))!=4:raise ValueError
bank=scope(funded,1)
if bank["grants"]!=1 or bank["first_nonce"]!=1:raise ValueError
marker=dict(schema="community-00001-fresh-h45-prepared/1",authority=False,signing=False,activation=False,
            source=hashlib.sha256(Path("SOURCE.sha256").read_bytes()).hexdigest(),
            floor=H3,proof=hashlib.sha256(proof.read_bytes()).hexdigest(),
            sponsor_policy=bank["sponsor_policy_sha256"])
with open("PREPARED.json","x") as f: json.dump(marker,f,sort_keys=True,separators=(",",":"))
print("H45 PREPARED | H3 VERIFIED | SPONSOR NONCE 1 | 5/5 DEPENDENCIES | VAULT UNTOUCHED")
PY
rm -f -- kit.tar sovereign-validator-TEST.tar.gz
rm -rf -- "$D/kit"
printf 'PRIVATE STAGE %s\n' "$D"
