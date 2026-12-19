"""Offline, public data only. Check native durable admission from two existing histories.

Invoke with python3 -ISB restart_member.py CANDIDATE REFERENCE V2_ZIP V3_ZIP.
CANDIDATE is the validator's candidate directory. REFERENCE is the public
research/genesis_test/persistent_review/candidate/runtime.json at bf264e15.
No wallet, witness signing, chain creation, listener or network access. No
private credentials are loaded. This tests membership persistence in storage,
not a functioning signer, owner consent, fresh finality or a v2 4→5 boundary.
"""
import hashlib
import json
import os
import sys
import tempfile
import zipfile
from contextlib import closing
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

if not (__debug__ and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
    raise SystemExit("Run with -ISB, assertions enabled")

def pin(path, expected):
    assert path.is_file() and not path.is_symlink()
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == expected, path.name
    return data

root, ref, v2, v3 = (Path(p).resolve() for p in sys.argv[1:])
files = json.loads(pin(ref, "121099f04533e9a85d94d53e8c6f2c4257cddfd2765969e76263be48f21f3b45"))["files"]
native = {k for k in files if k.startswith("baseline/")}
base = root / "baseline"
assert len(native) == 770 and not base.is_symlink()
assert native == {str(p.relative_to(root)) for p in base.rglob("*") if p.is_file() or p.is_symlink()}
for k in native | {"lib/libcrypto.so.3", "lib/libsodium.so.23", "lib/libssl.so.3"}:
    pin(root / k, files[k])
os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"] = str(root / "lib/libcrypto.so.3")
os.environ["CRYPTOGENESIS_LIBSODIUM"] = str(root / "lib/libsodium.so.23")
sys.path.insert(0, str(base))
from cryptogenesis import ledger
from cryptogenesis.codec import loads
from cryptogenesis.node import NodeError
from qualification import proof_components
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger, StandardNativeStore

def refuse(exc, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except exc:
        return
    raise AssertionError("expected refusal")

def replay(archive, component):
    prefix = "guardian-replay/" if component else "integration-candidate/"
    genesis = loads(archive.read(prefix+"genesis.json"))
    terminal = loads(archive.read(prefix+("terminal-checkpoint.json" if component else "checkpoint.json")))
    capacity = ledger.COMPONENT_TEST_PROFILE if component else ledger.EXPANDED_TEST_PROFILE
    assert genesis["validator_capacity"] == capacity
    crypto = StandardCrypto()
    current = StandardNativeLedger(genesis, crypto)
    assert current.chain_id == terminal["chain_id"]
    assert current.validator_count == (4 if component else 24)
    opening = current.validator_count
    retired_at = 3 if component else 4
    states, blocks = [], []
    for h in range(1, terminal["height"]+1):
        path = prefix+"seals/%08d" % h
        if component:
            manifest = archive.read(path+"/manifest.json")
            assert manifest.endswith(b"\n")
            def read_part(key, limit):
                raw = archive.read(path+"/parts/"+key+".bin")
                assert len(raw) <= limit
                return raw
            seal = proof_components.reconstruct(manifest[:-1],read_part,"seal",
                                               proof_components.anchor(current))["seal"]
        else:
            seal = loads(archive.read(path+".json"),max_bytes=current.round_envelope_budget)
        advanced = verify_certified(current,seal)
        block = seal["native_block"]
        tx, = block["body"]["transactions"]
        body = tx["body"]
        assert len(block["certificate"]) == current.quorum
        assert set(block["certificate"]) <= set(current.state["validators"])
        assert advanced.height == h and advanced.chain_id == current.chain_id
        if h == 1:
            assert body["kind"] == "add_validator"
            entrant = body["payload"]["incoming"]
            assert entrant not in block["certificate"]
            assert advanced.state["validators"] == {**current.state["validators"],entrant:body["payload"]["policy"]}
            assert advanced.state["accounts"] == current.state["accounts"]
            assert advanced.state["governance_nonce"] == current.state["governance_nonce"]+1
            assert advanced.state["epoch"] == current.state["epoch"]+1
        elif h == retired_at:
            assert body["kind"] == "retire_validator"
            assert entrant not in advanced.state["validators"]
            assert advanced.state["accounts"] == current.state["accounts"]
        else:
            assert body["kind"] == "transfer"
            if h == 2:
                assert entrant in block["certificate"]
                few = deepcopy(block)
                del few["certificate"][entrant]
                refuse(ledger.LedgerError, current.fork().commit, few)
        states.append(advanced)
        blocks.append(block)
        current = advanced
    assert current.tip == terminal["tip"] and current.state_commitment() == terminal["state_root"]
    assert current.validator_count == opening
    # Public policy comparison only. There is no private key, signer or wallet resolver.
    projected = {s:SimpleNamespace(public_key=p) for s,p in states[0].state["validators"][entrant]["keys"].items()}
    original = next(iter(genesis["validators"]))
    with tempfile.TemporaryDirectory() as work:
        def cold(identity=None):
            return StandardNativeStore(Path(work)/"observer",genesis,crypto=crypto,validator=identity)
        anchor = dict(validator=entrant,height=1,tip=states[0].tip)
        refuse(NodeError,cold,entrant)
        with closing(cold()) as obs:
            assert obs.validator is None and obs.keys is None
            refuse(NodeError,obs.install_member,original,None,anchor["tip"],projected,blocks=blocks[:1])
            refuse(NodeError,obs.install_member,entrant,None,states[1].tip,projected,blocks=blocks[:1])
            refuse(NodeError,obs.install_member,entrant,None,anchor["tip"],{},blocks=blocks[:1])
            assert obs.ledger.height == 0 and obs.export()["blocks"] == []
            assert obs.install_member(entrant,None,anchor["tip"],projected,blocks=blocks[:1]) == anchor
            assert obs.install_member(entrant,None,anchor["tip"],projected,blocks=blocks[:1]) == anchor
            assert obs.export()["blocks"] == blocks[:1]
        refuse(NodeError,cold,original)
        for h in range(1,retired_at+1):
            with closing(cold(entrant)) as store:
                assert store.keys is None and store.wallet_resolver is None
                assert store.db.execute("SELECT COUNT(*) FROM votes").fetchone() == (0,)
                assert store.ledger.tip == states[h-1].tip
                assert store.ledger.state_commitment() == states[h-1].state_commitment()
                assert store.export()["blocks"] == blocks[:h]
                if h == retired_at:
                    assert store.status()["validator_membership"] == "retired-read-only"
                    refuse(NodeError,store.commit,blocks[h])
                else:
                    assert store.status()["validator_membership"] == "active"
                    assert store.commit(blocks[h])["state_root"] == states[h].state_commitment()
                    if h+1 < retired_at:
                        assert store.commit(blocks[h])["already_committed"]
    print(json.dumps(dict(profile=capacity,opening=opening,admission_votes=len(blocks[0]["certificate"]),
                          next_payment_votes=len(blocks[1]["certificate"]),entrant_participated=True,
                          cold_reopens=retired_at,retired_read_only=True,local_signatures=0,
                          terminal_height=current.height,terminal_balance={n:current.state["accounts"][n]["balance"]
                          for n in ("alice","bob")})))

for path,digest,component in (
    (v2,"baaf3aa58e84abd9d4702a0437ec59cd718170314ada5462e01d004e912c5029",False),
    (v3,"eda907ab11d3547b8825ed59f5ec4fd5f3d36c328b98f32db80b0e1001e2e710",True),
):
    with zipfile.ZipFile(BytesIO(pin(path,digest))) as z:
        replay(z,component)
