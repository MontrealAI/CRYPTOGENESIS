"""Key-free, payment-only qualification of a pinned Community TEST H3 floor."""
from hashlib import sha256
from cryptogenesis import history
from cryptogenesis.codec import canonical, loads
from cryptogenesis.submission import transaction_id
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _wire(raw, pin, limit):
    _require(type(raw) is bytes and 0 < len(raw) <= limit
             and sha256(raw).hexdigest() == pin, "wrong exact readback bytes")
    item = loads(raw,max_bytes=limit)
    encoded = canonical(item,max_bytes=limit)
    _require(raw in (encoded,encoded+b"\n"), "readback is not canonical")
    return item


def certified_funded_floor(profile_raw, seal_raws, owner_proof_raw, pins, backend):
    """Return the certified ledger/recipient without choosing an operating window.

    All pins come independently from the reviewed exact original release and
    durable field records, never from the gateway response or caller's claim.
    Historical authentication uses the certified proof's issuance time, not a
    forged current time. The result alone must never authorize a restore.
    """
    _require(set(pins)=={"profile","seals","owner_proof","genesis","h2_tip","h3_tip","grant"}
             and len(seal_raws)==len(pins["seals"])==3, "need the pinned H1/H2/H3 inputs")
    p=_wire(profile_raw,pins["profile"],262144)
    _require(set(p)=={"genesis","chain","pin","policy"} and sha256(canonical(p["genesis"])).hexdigest()==pins["genesis"],
             "wrong exact Community Genesis")
    history.require_dual_family_witnesses(p["policy"])
    _require(p["policy"]["witness_threshold"]==2 and len(p["policy"]["witnesses"])==3,
             "wrong history witness roster")
    head=StandardNativeLedger(p["genesis"],backend)
    _require(head.chain_id==p["chain"] and head.genesis["native_asset"]=={"symbol":"TEST","decimals":0}
             and head.genesis["native_fees"]=={"collector":"fees","transfer":9,"registration":14},
             "outside the original valueless payment rules")
    for i,(raw,pin) in enumerate(zip(seal_raws,pins["seals"]),1):
        seal=_wire(raw,pin,head.round_envelope_budget+1)
        head=verify_certified(head,seal)
        _require(head.height==i and head.chain_id==p["chain"], "non-contiguous chain")
        if i==2:
            _require(head.tip==pins["h2_tip"], "wrong H2 parent")
    _require(head.tip==pins["h3_tip"], "wrong certified H3 tip")
    block=seal["native_block"]
    txs=block["body"]["transactions"]
    _require(len(txs)==1 and len(block["certificate"])==3
             and transaction_id(txs[0])==pins["grant"], "H3 must contain the original grant once")
    b=txs[0]["body"]
    _require(b["actor"]=="sponsor" and b["kind"]=="sponsor_account"
             and b["payload"]["amount"]==100 and b["payload"]["fee"]==14,
             "H3 was not the original TEST wallet funding")
    participant=b["payload"]["account"]
    wallet=head.state["accounts"][participant]
    _require(wallet["balance"]==100 and wallet["nonce"]==0 and "alice" in head.state["accounts"]
             and sum(x["balance"] for x in head.state["accounts"].values())==10000,
             "funded wallet or supply differs from the certified state")
    o=_wire(owner_proof_raw,pins["owner_proof"],3<<20)
    cp=o["checkpoint"]
    _require(o["schema"]=="community-00001-owner-proof/1" and o["height"]==3
             and o["txid"]==pins["grant"] and o["tip"]==head.tip
             and len(cp["approvals"])==len(o["witness_fragments"])==2
             and history.assemble(o["witness_fragments"])==cp,
             "H3 witness proof is not the exact funding receipt")
    anchor,keys=history.authenticate(p["policy"],p["pin"],cp,
        at_unix=cp["statement"]["issued_at"],minimum_height=3,backend=backend)
    _require(anchor["height"]==3 and anchor["block_id"]==head.tip
             and anchor["state_root"]==head.state_commitment(), "H3 witness floor differs")
    history._observes_history(keys,anchor)(head,block)
    return {"head":head,"profile":p,"grant_account":participant,"retained":cp,"anchor":anchor,
            "seal":seal,"proposal":{"amount":7,"fee":9,"recipient":"alice","spend_nonce":0}}


def verified_h3_renewal(head, retained, renewed, *, tip_pin, retained_pin,
                        witness_policy, witness_pin, backend, now, stop):
    """Bind stock restore to a fresh proof of this already certified H3 only.

    A verified renewal is not operational authorization. The trusted provider
    adapter determines the genuine stop time independently of this payload.
    """
    _require(type(now) is int and type(stop) is int and 0 <= now < stop,
             "no current authenticated operating interval")
    _require(head.height == 3 and head.tip == tip_pin
             and sha256(canonical(retained)).hexdigest() == retained_pin,
             "restore requires the exact certified H3 floor")
    history.require_dual_family_witnesses(witness_policy)
    _require(witness_policy["witness_threshold"] == 2 and len(witness_policy["witnesses"]) == 3
             and len(retained["approvals"]) == len(renewed["approvals"]) == 2,
             "expected two distinct history witnesses")
    previous, _ = history.authenticate(witness_policy, witness_pin, retained,
        at_unix=retained["statement"]["issued_at"], minimum_height=3, backend=backend)
    current, keys = history.authenticate(witness_policy, witness_pin, renewed,
        at_unix=now, minimum_height=3, previous=previous, backend=backend)
    _require(all(x["height"] == 3 and x["block_id"] == tip_pin
                 and x["state_root"] == head.state_commitment() for x in (previous, current))
             and current["issued_at"] > previous["issued_at"]
             and stop < renewed["statement"]["valid_until"],
             "renewal must preserve the exact H3 floor and cover the run")
    return current, keys


def verified_h4_for_witness(funded, seal_raw, request, expected_run, expected_txid,
                            expected_h3_tip):
    """Key-free check of the exact conditional H4 request before local witness signing."""
    parent=funded["head"]; visitor=funded["grant_account"]
    _require(parent.height==3 and parent.tip==expected_h3_tip
             and set(request)=={"run_id","height","before_tip","seal_sha256","txid","request_id"},
             "wrong conditional Safari witness scope")
    fields={k:v for k,v in request.items() if k!="request_id"}
    _require(request["run_id"]==expected_run and request["height"]==4
             and request["before_tip"]==expected_h3_tip and request["txid"]==expected_txid
             and sha256(canonical(fields)).hexdigest()==request["request_id"],
             "changed conditional Safari witness request")
    seal=_wire(seal_raw,request["seal_sha256"],parent.round_envelope_budget+1)
    block=seal["native_block"]
    txs=block["body"]["transactions"]
    _require(len(txs)==1 and len(block["certificate"])==3 and transaction_id(txs[0])==expected_txid,
             "not the one authorized native Safari payment")
    body=txs[0]["body"]
    _require(body["kind"]=="transfer" and body["actor"]==visitor and body["nonce"]==0
             and body["payload"]=={"to":"alice","amount":7,"fee":9},
             "payment differs from the reviewed funded-wallet operation")
    next_head=verify_certified(parent,seal)
    after=next_head.state["accounts"];before=parent.state["accounts"]
    _require(next_head.height==4 and next_head.chain_id==parent.chain_id
             and after[visitor]["balance"]==84 and after[visitor]["nonce"]==1
             and after["alice"]["balance"]==before["alice"]["balance"]+7
             and after["fees"]["balance"]==before["fees"]["balance"]+9
             and after["sponsor"]==before["sponsor"]
             and sum(x["balance"] for x in after.values())==10000,
             "payment accounting does not preserve the reviewed H4 state")
    return next_head,seal
