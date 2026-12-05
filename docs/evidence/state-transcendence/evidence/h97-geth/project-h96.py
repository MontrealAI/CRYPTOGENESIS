"""Authenticate the exact frozen history and export only its public h96/h97 EVM execution data."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output
import sys

SOURCE = "ad1c1aa2cb9262182dee5054029baaf8cae14c08"
H57 = "1ff1f5422f2a531735c0314f7339fb5a1de7a41462f33b4c383d5d76219bd7c9"
H92 = "c16671e8756c8c0e348b3614f21943aed0e159a10a398a3179e9136f2b23962c"
GENESIS = "0157321026b1250946718da72dccb883aff5cb22094a27db4508cc032bb0a7b0"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read_exact(path, expected):
    raw = path.read_bytes()
    check(sha256(raw).hexdigest()==expected, "independently retained input differs: "+path.name)
    return json.loads(raw)


def project_world(chain, leaf_kind):
    world = {}
    for key, row in chain._state["compute"]["evm"].items():
        tree = row["storage"]
        words = {node["slot"]:node["value"] for _,node in tree.objects() if node["kind"]==leaf_kind}
        check(len(words)==len(tree) and all(tree.get(name)==word for name,word in words.items()),
              "authenticated storage enumeration differs")
        world[key] = {name:row[name] for name in ("balance","nonce","code")} | {"storage":words}
    return world


def verify(args):
    actual = check_output(["git","-C",str(args.source),"rev-parse","HEAD"],text=True).strip()
    dirty = check_output(["git","-C",str(args.source),"status","--porcelain","--untracked-files=no"])
    check(actual==SOURCE and not dirty, "select the exact clean certified producer source")
    sys.path.insert(0, str(args.source.resolve()))
    from cryptogenesis import evm_storage_tree, ledger
    from cryptogenesis.submission import transaction_id
    from qualification.native_history import NativeHistory, seal_reader
    from qualification.public_commerce import pins
    from sovereign_compute import evm, prague_state_intent

    genesis = read_exact(args.evidence/"genesis.json",GENESIS)
    expected57 = read_exact(args.evidence/"h57-pins.json",H57)
    expected92 = read_exact(args.evidence/"h92-pins.json",H92)
    read_seal = seal_reader(args.evidence/"seals")
    with closing(NativeHistory(genesis,expected92["chain_id"],read_seal,retain_blocks=False)) as replay:
        replay.advance(92, expected92["tip"])
        check(pins(replay.ledger)==expected92 and replay.tip_at(57)==expected57["tip"],
              "native prefix differs from independent retained h57/h92")
        print("h92 retained prefix independently verified",file=sys.stderr,flush=True)
        for height in range(93,98):
            seal=read_seal(height)
            block=seal["native_block"]["body"]
            prior=replay.ledger
            current,_=replay.advance(height,ledger.block_id(block))
            print(f"h{height} round and execution verified",file=sys.stderr,flush=True)
    check(prior.height==96 and current.height==97 and
          prior.compute_config()["evm"]==current.compute_config()["evm"]==prague_state_intent.PROFILE,
          "unexpected exact h96/h97 profile or height")
    (packet,) = block["transactions"]
    body = packet["body"]
    intent = body["payload"]
    action, signed = intent["action"], intent["input"]
    check(action=="evm_call" and signed["runtime"]==prague_state_intent.PROFILE and
          set(packet["signatures"])==set(ledger.PQ_ONLY_ALGORITHMS) and
          block["parent_hash"]==prior.tip,
          "h97 action or exact dual-family native authority differs")
    actor = body["actor"]
    payer = intent.get("fee_sponsor",{}).get("account",actor)
    accounts = prior._state["accounts"]
    old = accounts[actor]
    check(body["nonce"]==old["nonce"] and current._state["accounts"][actor]["nonce"]==old["nonce"]+1,
          "native signer nonce differs")
    origin = evm.native_address(old["compute_id"])
    worlds = [project_world(item,evm_storage_tree.LEAF_KIND) for item in (prior,current)]
    check(evm.code_commitment(worlds[0][signed["to"]]["code"])==signed["code"],"h97 target code differs")
    identifier = transaction_id(packet)
    receipt = current._state["compute"]["receipts"][identifier]
    study = json.loads((args.evidence/"steps"/"00000097.json").read_bytes())
    check(study["signed_input"]==intent and study["transaction"]==identifier and study["receipt"]==receipt
          and study["tip"]==current.tip and receipt["evm_meter"]["reserved_fee"]==intent["fee"],
          "archived h97 reference differs from replay")
    alloc = {evm.native_address(account["compute_id"]):{"nonce":account["nonce"],
             "balance":account["balance"]-(intent["fee"] if name==payer else 0)}
             for name,account in accounts.items()}
    check(all(row["balance"]>=0 for row in alloc.values()), "negative reserved sender balance")
    return {"scope":"Exact authenticated h96/h97 projection. Native payer reserve is debited before projecting the EVM context.",
            "source":SOURCE,"h57_pin_sha256":H57,"h92_pin_sha256":H92,"predecessor":pins(prior),"terminal":pins(current),
            "height":block["height"],"timestamp":block["timestamp"],"slot":block["slot"],
            "transaction":identifier,"actor":actor,"origin":origin,"payer":payer,"origin_nonce":body["nonce"],
            "signed_input":signed,"receipt":receipt,"native_principals_before_execution":alloc,
            "h96_evm_state":worlds[0],"h97_evm_state":worlds[1],
            "h96_step_kind":read_seal(96)["native_block"]["body"]["transactions"][0]["body"]["kind"]}


def main():
    cli=ArgumentParser(description=__doc__)
    for field in ("source","evidence","output"):
        cli.add_argument("--"+field,type=Path,required=True)
    args=cli.parse_args()
    result=verify(args)
    with args.output.open("x") as file:
        json.dump(result,file,sort_keys=True,separators=(",",":"))
        file.write("\n")


if __name__=="__main__":
    main()
