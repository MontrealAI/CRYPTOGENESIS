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

source = Path("multi_asset.wat").read_bytes()
assert sha256(source).hexdigest() == "21db0acb89f69fefa8f4c1a0f80e031051b2d4bd4fae448e3b1a9d05826ecbd4"
WAT = source.decode("utf-8")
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
def action(name,data,actor="member"):
    return fixture.ledger.transaction("compute",actor,dict(action=name,input=data))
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
w = fixture.ledger.state["accounts"]["worker"]["compute_id"]
m = fixture.ledger.state["accounts"]["member"]["compute_id"]
for args, op, actor, status in [
    ([1,1,10],1,"member","committed"),
    ([1,m,8],2,"member","committed"),
    ([1,w,4],3,"member","committed"),
    ([2,2,1],1,"member","committed"),
    ([2,m,1],2,"member","committed"),
    ([2,w,1],3,"member","committed"),
    ([2,w,1],3,"member","reverted"),
]:
    call={"contract":13,"code":contract["code"],"epoch":contract["epoch"],"value":0,
          "dependencies":{},"call":{"operation":op,"args":args,"fuel":800}}
    assert include(action("invoke",call,actor))["receipt"]["status"]==status
words=fixture.ledger.state["compute"]["contracts"]["13"]["words"]
assert words[str(4096+65536+w)]==4 and words[str(4096+2*65536+w)]==1
assert words[str(4096+65536+m)]==4 and str(4096+2*65536+m) not in words
include(fixture.ledger.transaction("transfer", "member", {"to": "worker", "amount": 7}))
outside_profile = wasmtime.wat2wasm(
    '(module (func (export "execute") (param i64 i64 i64 i64 i64) (result i64) f64.const 1 drop i64.const 1) '
    '(func (export "query") (param i64 i64 i64 i64 i64) (result i64) i64.const 1))')
with Path("parity-history.json").open("w") as f:
    json.dump({"genesis": genesis, "seals": fixture.seals, "rows": rows, "module_digest": sha256(module).hexdigest(), "valid_unimplemented": b64encode(outside_profile).decode()}, f, separators=(",",":"))
