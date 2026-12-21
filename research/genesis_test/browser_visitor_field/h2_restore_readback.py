"""Offline H2 revalidation and four-seat readback, no runner or remote access.

Inputs are public native evidence bytes plus independently supplied private pins.
Do not import or call the former H1→H2 orchestration entrypoint.
"""
from hashlib import sha256
from typing import TypedDict
import re

from cryptogenesis import history, submission
from cryptogenesis.codec import canonical, loads
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger

HEX=re.compile(r"[0-9a-f]{64}")


class HistoricalPins(TypedDict):
    chain: str
    genesis_digest: str
    witness_policy_pin: str
    h1_raw_sha256: str
    h2_raw_sha256: str
    h2_previous_txid: str
    h2_retained_sha256: str


def digest(raw):
    return sha256(raw).hexdigest()


def decode(raw, expected_sha256, cap):
    if (type(raw) is not bytes or type(expected_sha256) is not str
            or not HEX.fullmatch(expected_sha256) or digest(raw)!=expected_sha256):
        raise ValueError("evidence does not match its independent byte pin")
    return loads(raw,max_bytes=cap)


def _checkpoint(value, previous_txid, seal_sha256):
    if (type(value) is dict and set(value)=={"schema","statement","approvals"}
            and value["schema"]==history.BUNDLE):
        return value
    if (type(value) is dict and value.get("schema") in ("community-00001-first-checkpoint/1","community-00001-next-checkpoint/1")
            and value.get("txid")==previous_txid and value.get("seal_digest")==seal_sha256
            and history.assemble(value["witness_fragments"])==value["checkpoint"]):
        return value["checkpoint"]
    raise ValueError("retained witness wrapper does not bind the existing H2 seal and ID")


def verify_h2(genesis, policy, backend, pins:HistoricalPins, h1_raw, h2_raw, old_raw,
              renewed_raw=None, renewed_sha256=None, *, now=None):
    """Replay exact original native H1/H2 and authenticate retained/fresh H2.

    Stock ledger constructor and history verifier never start peers. Historical
    freshness is checked at prior signed issuance; a renewal must be checked at
    the actual current time. For wrapped packets the seal digest is the original
    canonical SHA-256 used at the operator's witness exchange, not the raw-byte
    package digest; native finality and timestamp continuity are replayed.
    """
    first=StandardNativeLedger(genesis,backend)
    if first.chain_id!=pins["chain"] or digest(canonical(genesis))!=pins["genesis_digest"]:
        raise ValueError("genesis differs from the independently pinned H2 chain")
    if history.policy_digest(policy)!=pins["witness_policy_pin"]:
        raise ValueError("history policy differs from the independently pinned H2 witness policy")
    h1_seal=decode(h1_raw,pins["h1_raw_sha256"],first.round_envelope_budget)
    h1=verify_certified(first,h1_seal)
    h2_seal=decode(h2_raw,pins["h2_raw_sha256"],h1.round_envelope_budget)
    h2=verify_certified(h1,h2_seal)
    items=h2_seal["native_block"]["body"]["transactions"]
    if h1.height!=1 or h2.height!=2 or len(items)!=1 or submission.transaction_id(items[0])!=pins["h2_previous_txid"]:
        raise ValueError("replayed H2 does not contain the preserved prior operation")
    seal_sha=digest(canonical(h2_seal,max_bytes=h2.round_envelope_budget))
    old_packet=decode(old_raw,pins["h2_retained_sha256"],3<<20)
    old=_checkpoint(old_packet,pins["h2_previous_txid"],seal_sha)
    old_anchor,old_keys=history.authenticate(policy,pins["witness_policy_pin"],old,
        at_unix=old["statement"]["issued_at"],minimum_height=2,backend=backend)
    history._observes_history(old_keys,old_anchor)(h2,h2_seal["native_block"])
    if (old_anchor["height"],old_anchor["block_id"],old_anchor["state_root"])!=(2,h2.tip,h2.state_commitment()):
        raise ValueError("retained checkpoint conflicts with replayed H2 state")
    qualified={"chain":h2.chain_id,"height":2,"tip":h2.tip,"state_root":h2.state_commitment(),
               "historical_verified":True,"previous_txid":pins["h2_previous_txid"]}
    if renewed_raw is None and renewed_sha256 is None:
        return qualified
    if type(now) is not int:
        raise ValueError("renewed H2 requires current authenticated operator time")
    renewed_packet=decode(renewed_raw,renewed_sha256,3<<20)
    fresh=_checkpoint(renewed_packet,pins["h2_previous_txid"],seal_sha)
    anchor,witness_keys=history.authenticate(policy,pins["witness_policy_pin"],fresh,
        previous=old_anchor,at_unix=now,minimum_height=2,backend=backend)
    history._observes_history(witness_keys,anchor)(h2,h2_seal["native_block"])
    if ((anchor["height"],anchor["block_id"],anchor["state_root"])!=(2,h2.tip,h2.state_commitment())
        or anchor["issued_at"]<=old_anchor["issued_at"]):
        raise ValueError("renewal did not advance issuance on the exact retained H2 floor")
    qualified.update(witnesses=len(fresh["approvals"]),valid_until=fresh["statement"]["valid_until"],
                     issued_at=anchor["issued_at"],offline_only=True)
    return qualified


def verify_four_reports(h2, expected_seats, reports, *, now):
    """Verify adapter-normalized readbacks from four authenticated channel sessions.

    expected_seats contains independently pinned per-seat runtime, binding and
    allowed channel scope. The source adapter, which is not a network client,
    must preserve each actual raw response and independently verify it before
    normalizing. Never manufacture a report from the plan or from another seat.
    """
    if (type(now) is not int or h2.get("valid_until",0)<=now or h2.get("witnesses",0)<2
            or len(expected_seats)!=4 or set(reports)!=set(expected_seats)):
        raise ValueError("missing fresh H2 or exact four-seat coverage")
    bindings=set()
    channels=set()
    for seat,pinned in expected_seats.items():
        row=reports[seat]
        fields={"seat","runtime","binding","channel","chain","height","tip","state_root",
                "pending","active_round","already_enrolled","persistent_disk_verified",
                "stop_timer_active","local_fence_verified","native_runtime_verified"}
        if (set(pinned)!={"runtime","binding","channel"} or set(row)!=fields or row["seat"]!=seat
            or any(row[k]!=pinned[k] for k in ("runtime","binding","channel"))
            or any(type(pinned[k]) is not str or not HEX.fullmatch(pinned[k]) for k in pinned)
            or any(row[k]!=h2[k] for k in ("chain","height","tip","state_root"))
            or type(row["pending"]) is not int or row["pending"]!=0 or row["active_round"] is not False
            or any(row[k] is not True for k in ("already_enrolled","persistent_disk_verified",
                       "stop_timer_active","local_fence_verified","native_runtime_verified"))):
            raise ValueError("one seat did not establish its exact safe retained H2 state")
        bindings.add(row["binding"])
        channels.add(row["channel"])
    if len(channels)!=4 or len(bindings)!=4:
        raise ValueError("seat or channel binding reused")
    return {"chain":h2["chain"],"height":2,"tip":h2["tip"],"pending":0,
            "active_round":False,"persisted":sorted(reports)}

