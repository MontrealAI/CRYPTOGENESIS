"""Local disposable mixed-history fixture; no operator keys or production use."""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path

import wasmtime
from cryptogenesis import ledger, submission, wallet
from qualification.wallet_journey import SealingFixture
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import native

WAT = """(module
  (import "sovereign" "read" (func $r (param i64) (result i64)))
  (import "sovereign" "write" (func $w (param i64 i64)))
  (import "sovereign" "emit" (func $e (param i64 i64 i64)))
  (func (export "execute") (param i64 i64 i64 i64 i64) (result i64) (local $n i64) (local $i i64)
    i64.const 13 call $r local.set $n
    i64.const 13 i64.const 111 call $w
    local.get 2 local.set $i
    block $done
      loop $count
        local.get $i i64.eqz br_if $done
        local.get $n i64.const 1 i64.add local.set $n
        local.get $i i64.const 1 i64.sub local.set $i
        br $count
      end
    end
    local.get 3 i64.eqz
    if i64.const 13 local.get $n call $w
    else i64.const 13 local.get $n local.get 3 i64.add call $w
    end
    i64.const 5 local.get $n local.get 3 call $e
    local.get $n)
  (func (export "query") (param i64 i64 i64 i64 i64) (result i64) i64.const 13 call $r))"""
crypto = StandardCrypto()
validators = tuple(f"validator-{n}" for n in range(4))
governors = tuple(f"governor-{n}" for n in range(4))
accounts = ("member", "worker", "collector")
keys = {n:wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS) for n in (*validators,*governors,*accounts)}
def policy(n):
    return ledger.make_policy(keys[n].values())
genesis = ledger.make_genesis(
    {n:dict(balance=10_000,policy=policy(n)) for n in accounts},
    {n:policy(n) for n in validators},
    pq_only=True,validator_replacement=True,native_rounds=True,sustained_rounds=True,
    governors={n:policy(n) for n in governors},
    native_fees=dict(collector="collector",transfer=2,registration=5),
    native_compute=dict(profile=native.PROFILE,base_fee=2,fuel_price=1))
fixture = SealingFixture(StandardNativeLedger(genesis,crypto),validators,keys)
def action(name,data):
    return fixture.ledger.transaction("compute","member",dict(action=name,input=data))
module = bytes(wasmtime.wat2wasm(WAT))
rows = []
def include(body):
    signed = ledger.envelope(body,wallet.sign_message(crypto,keys[body["actor"]],ledger.tx_message(body)))
    fixture.include(signed)
    cid = submission.transaction_id(signed)
    rows.append({"root": fixture.ledger.state_commitment(), "receipt": fixture.ledger.state["compute"]["receipts"].get(cid),
                 "txid": cid, "contract": fixture.ledger.state["compute"]["contracts"]["13"]["words"]})
    return rows[-1]

include(action("deploy", {"contract": 13, "module": b64encode(module).decode()}))
contract = fixture.ledger.state["compute"]["contracts"]["13"]
for limit, turns, branch, status, expected_after in [
    (1, 3, 0, "reverted", {}),
    (55, 8, 0, "reverted", {}),
    (200, 3, 0, "committed", {"13": 3}),
    (220, 4, 8, "committed", {"13": 15}),
]:
    call = {"contract": 13, "code": contract["code"], "epoch": contract["epoch"], "value": 7, "dependencies": {},
            "call": {"operation": 1, "args": [turns, branch, 0], "fuel": limit}}
    row = include(action("invoke", call))
    receipt = row["receipt"]
    assert receipt["status"] == status, receipt
    assert row["contract"] == expected_after, row
    if status == "reverted":
        assert receipt["fuel_used"] is None and receipt["events"] == [], receipt
        assert fixture.ledger.state["compute"]["contracts"]["13"]["balance"] == 0
    else:
        assert receipt["fuel_used"] > 0
include(fixture.ledger.transaction("transfer", "member", {"to": "worker", "amount": 7}))
outside_profile = wasmtime.wat2wasm(
    '(module (func (export "execute") (param i64 i64 i64 i64 i64) (result i64) f64.const 1 drop i64.const 1) '
    '(func (export "query") (param i64 i64 i64 i64 i64) (result i64) i64.const 1))')
with Path("parity-history.json").open("w") as f:
    json.dump({"genesis": genesis, "seals": fixture.seals, "rows": rows, "module_digest": sha256(module).hexdigest(), "valid_unimplemented": b64encode(outside_profile).decode()}, f, separators=(",",":"))
