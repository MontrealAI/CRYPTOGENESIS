"""Certify atomic synchronous calls on the native Prague profile and replay them without keys."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output
from time import perf_counter

from cryptogenesis import evolution_registry, wallet
from cryptogenesis.submission import transaction_id
from qualification import commission_pool_campaign as procurement, institution_fixture
from qualification.native_history import seal_reader
from qualification.public_commerce import pins
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import evm, native_sdk


PUBLIC = Path(__file__).with_name("prague")
OPERATOR = procurement.BUYER
OTHER = procurement.WORKERS[0]
FRAME_CAP = 12


@dataclass(frozen=True)
class Case:
    name: str
    frames: int
    budget: int
    expected: int
    commits: bool = False
    gas: int = 200_000
    actor: str = OPERATOR
    internal: bool = False


CASES = (
    Case("ten synchronous frames", 10, 10, 55, True),
    Case("stop at caller's eighth frame", 10, 8, 55),
    Case("reject result after ten frames", 10, 10, 54),
    Case("reject unsupported frame count", 13, 12, 91),
    Case("internal entry requires the contract", 2, 10, 10, internal=True),
    Case("only the native operator may start", 9, 9, 45, actor=OTHER),
    Case("insufficient message gas", 10, 10, 55, gas=12_000),
    Case("nine synchronous frames after rollback", 9, 9, 45, True),
    Case("twelve synchronous frames at the application cap", 12, 12, 78, True),
)


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def artifact():
    bundle = json.loads((PUBLIC / "frame-calibration.json").read_bytes())
    require(bundle["source_sha256"] == sha256((PUBLIC / "FrameCalibration.sol").read_bytes()).hexdigest(),
            "committed Solidity source differs from the compiled bundle")
    return bundle["artifacts"]["FrameCalibration"]


def call(case, contract):
    selector = "visit(uint8,uint8,uint8)" if case.internal else "run(uint8,uint8,uint64)"
    return contract["selectors"][selector] + "".join(f"{i:064x}" for i in (case.frames,case.budget,case.expected))


def checked_trace(logs, address, topic, frames):
    require(type(frames) is int and 1 <= frames <= FRAME_CAP, "unsupported trace length")
    expected = [(i,0) for i in range(1,frames+1)] + [(i,1) for i in range(frames,0,-1)]
    require(len(logs)==len(expected), "missing synchronous entry or return")
    for record, (depth, returning) in zip(logs,expected,strict=True):
        require(record == {"address":address,"topics":[topic],"data":f"{depth:064x}{returning:064x}"},
                "event depth, nesting, contract or signature differs")
    return len(expected)


def execute(directory):
    directory.mkdir(parents=True, exist_ok=False)
    (directory/"seals").mkdir()
    source = check_output(["git","-C",str(PUBLIC.parents[1]),"rev-parse","HEAD"],text=True).strip()
    genesis, net, keys = procurement.native_material(source)
    contract = artifact()
    timings = []
    def include(actor, action, message):
        chain = net.ledger
        proposal = native_sdk.proposal(chain,actor,action,message)
        tick = perf_counter()
        packet = institution_fixture.signed(chain,keys,"compute",actor,proposal["payload"])
        net.include(packet)
        timings.append(perf_counter()-tick)
        return net.ledger.state["compute"]["receipts"][transaction_id(packet)]["evm"]
    created = include(OPERATOR,"evm_create",{"value":0,"gas":500_000,"data":contract["create"]})
    require(created["outcome"]=="success","calibration contract creation failed")
    address = created["address"]
    code = evm.code_commitment(contract["runtime"])
    for case in CASES:
        include(case.actor,"evm_call",{"value":0,"gas":case.gas,"to":address,"code":code,"data":call(case,contract)})
    wallet.write_json(directory/"genesis.json",genesis)
    for height, seal in enumerate(net.seals,1):
        wallet.write_json(directory/"seals"/f"{height:08d}.json",seal)
    head = pins(net.ledger)
    wallet.write_json(directory/"pins.json",head)
    result = verify(directory,head)
    result["sign_and_certify_seconds_per_message"] = timings
    return result


def verify(directory, trusted):
    from eth_hash.auto import keccak

    clock = perf_counter()
    contract = artifact()
    code = evm.code_commitment(contract["runtime"])
    topic = keccak(b"Trace(uint8,bool)").hex()
    genesis = wallet.read_json(directory/"genesis.json")
    chain = StandardNativeLedger(genesis,StandardCrypto())
    require(chain.chain_id==trusted["chain_id"] and trusted["height"]==len(CASES)+2,"incorrect genesis or campaign length")
    read = seal_reader(directory/"seals")
    chain = verify_certified(chain,read(1))
    require(evm.admitted(chain.state),"governed Prague admission missing")
    source = evolution_registry.active(chain.state,"evm")["source"]
    address = None
    reports = []
    original = procurement.supply(chain)
    for height in range(2,trusted["height"]+1):
        seal = read(height)
        packet = seal["native_block"]["body"]["transactions"][0]
        body = packet["body"]
        before = chain.state
        chain = verify_certified(chain,seal)
        after = chain.state
        receipt = after["compute"]["receipts"][transaction_id(packet)]
        effects = receipt["evm"]
        require(procurement.supply(chain)==original, "native supply changed")
        actor = body["actor"]
        for name, opening in before["accounts"].items():
            credit = receipt["fee"] if name == genesis["native_fees"]["collector"] else 0
            debit = receipt["fee"] if name == actor else 0
            require(after["accounts"][name]["balance"] == opening["balance"]+credit-debit, "unexpected native movement")
        if height == 2:
            require(actor == OPERATOR and body["payload"]["action"]=="evm_create"
                    and body["payload"]["input"]=={"value":0,"gas":500_000,"data":contract["create"]}
                    and effects["outcome"]=="success","unexpected deployed calibration")
            address = effects["address"]
            require(after["compute"]["evm"][address]["code"]==contract["runtime"],"unexpected reviewed bytecode")
            reports.append({"height":height,"name":"deploy","gas":effects["gas_used"],"fee":receipt["fee"]})
            continue
        case = CASES[height-3]
        require(body["actor"]==case.actor and body["payload"]["action"]=="evm_call"
                and body["payload"]["input"]=={"value":0,"gas":case.gas,"to":address,"code":code,"data":call(case,contract)},
                "wrong signed calibration case, sender, gas or destination")
        status = "committed" if case.commits else "reverted"
        require(receipt["status"]==status and effects["outcome"]==("success" if case.commits else "reverted"),
                "unexpected calibration result")
        if case.commits:
            logs = checked_trace(effects["logs"],address,topic,case.frames)
        else:
            require(not effects["logs"] and before["compute"]["evm"]==after["compute"]["evm"],
                    "reverted frames retained contract state or events")
            logs = 0
        reports.append({"height":height,"name":case.name,"status":status,"frames_on_success":case.frames if case.commits else 0,
                        "ordered_events":logs,"gas_limit":case.gas,"gas":effects["gas_used"],"fee":receipt["fee"]})
    require(pins(chain)==trusted,"terminal checkpoint mismatch")
    for field, expected in (("total()",178),("runs()",3),("operator()",int(procurement.as_address(chain,OPERATOR),16))):
        stored = evm.query(chain,OPERATOR,address,code,contract["selectors"][field],gas=30_000)
        require(stored["outcome"]=="success" and int(stored["output"],16)==expected,"terminal operating state differs")
    return {"schema":"sov.prague-bounded-frames.v1","source":source,"trusted":trusted,
            "peak_successful_frames":12,"nested_external_calls":11,"application_frame_cap":FRAME_CAP,
            "successful_calls":3,"rejected_calls":len(CASES)-3,"state_total":178,
            "all_rejections_rolled_back":True,"supply_conserved":True,"native_fees":sum(r["fee"] for r in reports),
            "native_gas_used":sum(r["gas"] for r in reports),"messages":reports,"verify_seconds":perf_counter()-clock}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("run","verify"))
    parser.add_argument("directory",type=Path)
    parser.add_argument("--pins",type=Path)
    args = parser.parse_args()
    if args.mode=="verify" and not args.pins:
        parser.error("a verifier needs a separately retained checkpoint")
    result = execute(args.directory) if args.mode=="run" else verify(args.directory,wallet.read_json(args.pins))
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
