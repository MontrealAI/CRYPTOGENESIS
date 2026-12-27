"""Offline TEST. Exercise the pinned JS wallet against independent native replay."""
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
from threading import Timer

# A single ephemeral Node process holds the random disposable code. No code,
# private key or signing handle crosses the pipe or appears on the command line.
RUNNER = r"""
import {createInterface} from 'node:readline'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const load = path => import(pathToFileURL(path))
await load(process.argv[1])
const {operate,createRecovery} = await load(process.argv[2]+'/wallet.mjs')
const {certifiedState,verifyReturn,copy} = await load(process.argv[2]+'/journey.mjs')
const input=createInterface({input:process.stdin,terminal:false})[Symbol.asyncIterator]()
const receive=async()=>JSON.parse((await input.next()).value)
const reply=msg=>process.stdout.write(JSON.stringify(msg)+'\n')
const code=createRecovery()
try {
  const {floor,recipient}=await receive()
  const run=request=>operate(code.slice(),floor.chain,request)
  const first=await run({kind:'identify'})
  const {account}=first
  reply({account})
  const five=await receive()
  assert.deepEqual(await run({kind:'identify'}),first)
  const state=certifiedState(five,floor,account)
  assert.equal(state.owner,null)
  const {body,proof}=await run({kind:'visitor_grant',state,account,ttlBlocks:12})
  reply({body,proof})
  const six=await receive()
  const after=certifiedState(six,floor,account,recipient)
  assert.equal(after.owner.balance,25)
  const {wire,id}=await run({kind:'pay',state:after,from:account,to:recipient,amount:7,fee:9,nonce:0})
  reply({wire,id})
  const {history,receipts}=await receive()
  const final=certifiedState(history,floor,account)
  assert.equal(final.owner.balance,9)
  assert.equal(final.owner.nonce,1)
  const origin='https://disposable.invalid'
  const ids=[receipts[0].id,id]
  for(const lang of ['en','fr']){
    // Supply only Python's native replay and native receipt results by value.
    const result=await verifyReturn(lang,[origin],floor,ids,
      async selected=>{assert.equal(selected,origin);return {...history,origin}},
      async (h,key)=>receipts.find(p=>p.id===key),{singleGateway:true})
    assert.deepEqual(result.proofs,receipts)
    assert.deepEqual(result.messages,[5,7].map(h=>copy[lang].verified+h))
  }
  reply({verified:['en','fr']})
} finally {code.fill(0)}
"""


def main(build, site):
    sys.dont_write_bytecode = True
    os.environ["FIXTURE_RUNTIME"] = str(site / "runtime")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import lab_ledger as f
    from check_build import EXPECTED
    from build_candidate import names, read
    from check_publication import need, refused

    overlay = build / "overlay"
    manifest = json.loads(read(build / "candidate.json", EXPECTED))
    need(manifest["live"] is False and manifest["signing"] is False and
         names(overlay) == set(manifest["files"]), "inactive build scope")
    for name, digest in manifest["files"].items():
        read(overlay / name, digest)
    pq = site / "runtime/pq.js"
    read(pq, "be434653832542e15b488c373112c2d26d7c4820a474124ef771e9e8792e738f")

    lab = f.Lab()

    def history():
        payload = lab.payload()
        rows = f.port.Reader(f.port.decode_parts(payload), lab.reader_pins()).rows
        need(all(sum(v[0] for v in r["accounts"].values()) == 10000 and
                 len(r["validators"]) == 4 and len(r["certificate"]) >= 3 for r in rows),
             "supply or certification")
        return dict(payload=payload, rows=rows)

    before = history()
    original = lab.reader_pins()
    five_id = before["rows"][-1]["ids"][0]
    print("PASS disposable native H5", flush=True)
    with subprocess.Popen(["node", "--input-type=module", "-e", RUNNER, str(pq), str(overlay/"public")],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          env={"PATH":os.environ["PATH"]}) as node:
        def exchange(msg):
            node.stdin.write(json.dumps(msg, separators=(",",":")).encode()+b"\n")
            node.stdin.flush()
            raw = node.stdout.readline(1024*1024)
            need(raw.endswith(b"\n"), "wallet failed")
            return json.loads(raw)

        deadline = Timer(600, node.kill)
        deadline.start()
        try:
            account = exchange(dict(floor=original, recipient=lab.recipient))["account"]
            pins = lab.renew()
            five = history()
            need(pins["head"] != original["head"] and pins["tip"] == original["tip"] and
                 five["rows"][-1]["ids"] == [five_id], "changed H5 payment")
            grant = exchange(five)
            gid = lab.grant(grant)
            refused("duplicate grant", lambda: lab.grant(grant))
            six = history()
            r6 = six["rows"][-1]
            need(lab.visitor == account and r6["ids"] == [gid] and r6["fees"] == 14 and
                 r6["accounts"][account] == [25,0], "H6 registration")
            print("PASS H5 renewal and JS possession proof, H6 grant 25+14", flush=True)
            sent = exchange(six)
            txid = lab.pay(sent["wire"])
            refused("duplicate payment", lambda: lab.pay(sent["wire"]))
            seven = history()
            r7 = seven["rows"][-1]
            need(sent["id"] == txid and r7["ids"] == [txid] and r7["fees"] == 9 and
                 r7["accounts"][account] == [9,1] and r7["accounts"][lab.recipient] == [114,0],
                 "H7 payment")
            proofs = [f.port.payment_receipt(seven["payload"], pins, key) for key in (five_id,txid)]
            need([p["height"] for p in proofs] == [5,7] and proofs[1]["amount"] == 7 and
                 proofs[1]["fee"] == 9 and proofs[1]["sender"] == account, "native receipts")
            need(exchange(dict(history=seven, receipts=proofs)) == dict(verified=["en","fr"]),
                 "return verification")
            node.stdin.close()
            need(node.wait(timeout=10)==0, "unclean wallet exit")
        finally:
            deadline.cancel()
            if node.poll() is None:
                node.kill()
    print("PASS disposable JS H7 payment 7+9, native replay, conservation, duplicate refusals,"
          " JS verifyReturn EN/FR H5 and H7. No live settlement.")


if __name__ == "__main__":
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    if len(sys.argv) != 3:
        raise SystemExit("usage: check_wallet.py BUILD SITE")
    main(*(Path(p).resolve(strict=True) for p in sys.argv[1:]))
