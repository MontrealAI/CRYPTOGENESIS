"""Execute the actual authorized h97 message against the exact independently replayed h96 application state."""

from argparse import ArgumentParser
import gzip
from hashlib import sha256
import json
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

GETH = "80059f4a313234c29efdf86b3eacb3b8abf20c432cb50a1d867f8e0f37f29ed8"
CAPTURE = 24_000_000
CREATION_OPS = {"CREATE","CREATE2"}
CALL_OPS = {"CALL","CALLCODE","STATICCALL","DELEGATECALL"}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("ascii")


def normalized(data):
    return data.lower().removeprefix("0x")


def state_hash(value):
    return sha256(canonical(value)).hexdigest()


def load(path, limit):
    with path.open("rb") as stream:
        value = stream.read(limit+1)
    check(0<len(value)<=limit,"retained input exceeds the declared read budget")
    return value


def address(word):
    return f"{int(word,16)&((1<<160)-1):040x}"


def manager_effect_trace(trace, target):
    frames = [{"emitter":target,"last":None,"logs":[]}]
    environments = set()
    for operation in trace:
        if "opName" not in operation:
            continue
        opname,depth = operation["opName"],operation["depth"]
        if opname in {"TIMESTAMP","NUMBER","GASLIMIT","BLOCKHASH","CHAINID","COINBASE","PREVRANDAO",
                      "DIFFICULTY","BASEFEE","BLOBBASEFEE","BLOBHASH"}:
            environments.add(opname)
        if depth>len(frames):
            first=frames[-1]
            last=first["last"]
            check(depth==len(frames)+1 and last and last["opName"] in CALL_OPS,
                  "a nested creation or unexpected Geth trace entry prevents exact emitter mapping")
            source=last["opName"]
            emitter=first["emitter"] if source in ("DELEGATECALL","CALLCODE") else address(last["stack"][-2])
            frames.append({"emitter":emitter,"last":None,"logs":[]})
        while depth<len(frames):
            child=frames.pop()
            last=child["last"]
            if child["logs"]:
                check(last is not None and last["opName"] not in CREATION_OPS,
                      "cannot establish completion of a Geth emitting frame")
                if last["opName"]!="REVERT" and not last.get("error"):
                    check(last["opName"] in ("STOP","RETURN","SELFDESTRUCT"),
                          "emitting frame has no recognized successful terminal opcode")
                    frames[-1]["logs"].extend(child["logs"])
        frame=frames[-1]
        if opname in ("LOG0","LOG1","LOG2","LOG3","LOG4"):
            count=int(opname[-1])
            stack=operation["stack"]
            offset,length=(int(stack[-1],16),int(stack[-2],16))
            check(0<=length<=8192 and (not length or offset<=2_000_000),"unexpected Geth log memory coordinates")
            memory=bytes.fromhex(normalized(operation.get("memory",""))) if length else b""
            data=memory[offset:offset+length].ljust(length,b"\x00").hex()
            topics=[f"{int(stack[-3-i],16):064x}" for i in range(count)]
            frame["logs"].append({"address":frame["emitter"],"topics":topics,"data":data})
        frame["last"]=operation
    check(len(frames)==1,"Geth message does not terminate at the original frame")
    return frames[0]["logs"],sorted(environments)


def geth_prestate(native):
    principal = native["native_principals_before_execution"]
    stores = native["h96_evm_state"]
    check(not principal.keys()&stores.keys(),"overlapping native and EVM account coordinates")
    allocation = {}
    for key,row in (principal|stores).items():
        account = {name:hex(row[name]) for name in ("balance","nonce")}
        if row.get("code"):
            account["code"]="0x"+row["code"]
        if row.get("storage"):
            account["storage"]={"0x"+k:"0x"+v for k,v in row["storage"].items()}
        allocation["0x"+key]=account
    config={field:0 for field in ("homesteadBlock","eip150Block","eip155Block","eip158Block","byzantiumBlock",
            "constantinopleBlock","petersburgBlock","istanbulBlock","muirGlacierBlock","berlinBlock","londonBlock",
            "mergeNetsplitBlock","terminalTotalDifficulty","shanghaiTime","cancunTime","pragueTime")}
    config["chainId"]=int(native["terminal"]["chain_id"][:16],16)
    config["blobSchedule"]={"cancun":{"target":3,"max":6,"baseFeeUpdateFraction":3338477},
                            "prague":{"target":6,"max":9,"baseFeeUpdateFraction":5007716}}
    return {"config":config,"number":"0x0","timestamp":hex(native["timestamp"]),
            "coinbase":"0x"+"0"*40,"baseFeePerGas":"0x0","difficulty":"0x0",
            "mixHash":"0x"+"0"*64,"gasLimit":hex(native["signed_input"]["gas"]),"alloc":allocation}


def application(raw, exclude):
    world={}
    for key,row in raw["accounts"].items():
        key=normalized(key)
        if key in exclude:
            continue
        code=normalized(row.get("code",""))
        balance,nonce=int(row["balance"]),int(row["nonce"])
        words={normalized(slot).zfill(64):normalized(value).zfill(64)
               for slot,value in row.get("storage",{}).items() if int(value,16)}
        if balance or nonce or code or words:
            world[key]={"code":code,"balance":balance,"nonce":nonce,"storage":words}
    return world


def main():
    cli = ArgumentParser(description=__doc__)
    for field in ("geth","projection","output"):
        cli.add_argument("--"+field,type=Path,required=True)
    args=cli.parse_args()
    check(sha256(load(args.geth,60_000_000)).hexdigest()==GETH,"Geth binary digest differs")
    raw=load(args.projection,3_000_000)
    native=json.loads(raw)
    check(native["height"]==97 and native["predecessor"]["height"]==96 and
          native["terminal"]["height"]==97 and native["receipt"]["height"]==97,
          "projection is not the actual h96/h97 transition")
    intent=native["signed_input"]
    check(intent["value"]==0 and native["receipt"]["evm"]["outcome"]=="success",
          "this effect comparison expects the signed zero-value h97 assignment")
    expected=native["receipt"]["evm"]
    prestate=canonical(geth_prestate(native))+b"\n"
    with TemporaryDirectory(prefix="r13-h97-geth-") as directory:
        pre=Path(directory)/"h96-geth-prestate.json"
        pre.write_bytes(prestate)
        command=[str(args.geth.resolve()),"run","--prestate",str(pre),"--sender","0x"+native["origin"],
                 "--receiver","0x"+intent["to"],"--input","0x"+intent["data"],"--gas",str(intent["gas"]),
                 "--trace","--trace.format","json","--trace.nomemory=false","--trace.nostorage","--dump"]
        observed=run(command,capture_output=True,timeout=16,check=False)
    check(len(observed.stderr)+len(observed.stdout)<=CAPTURE,"h97 trace exceeded the bounded capture")
    args.output.mkdir()
    for name,data in (("h96-geth-prestate.json.gz",prestate),("h97-geth.trace.jsonl.gz",observed.stderr),
                      ("h97-geth.state.json.gz",observed.stdout)):
        (args.output/name).write_bytes(gzip.compress(data,mtime=0))
    check(observed.returncode==0,"Geth message failed; raw output retained")
    trace=[json.loads(row) for row in observed.stderr.splitlines() if row.startswith(b"{")]
    summary=next(row for row in reversed(trace) if "output" in row and "gasUsed" in row)
    logs, environments=manager_effect_trace(trace,intent["to"])
    # evm run couples the execution cap and the block gasLimit. The native
    # candidate does not. Matching trace execution depends on the distinction
    # only if GASLIMIT is actually observed. Geth also lacks the native hash map.
    check(not set(environments)&{"GASLIMIT","BLOCKHASH","BLOBHASH","BLOBBASEFEE"},
          "Geth message adapter cannot faithfully reproduce an observed block field")
    for field,value in (("TIMESTAMP",native["timestamp"]),("NUMBER",native["height"]),
                        ("CHAINID",int(native["terminal"]["chain_id"][:16],16)),
                        ("COINBASE",0),("PREVRANDAO",0),("DIFFICULTY",0),("BASEFEE",0)):
        for index,row in enumerate(trace):
            if row.get("opName")==field:
                after=trace[index+1]
                check(after.get("depth")==row["depth"] and int(after["stack"][-1],16)==value,
                      "Geth observable environment differs on "+field)
    world=application(json.loads(observed.stdout),native["native_principals_before_execution"])
    report={"status":"PASS_EXACT_H97_V5_GETH_EQUALITY","scope":"Offline Geth Prague message; native finality, watchdog and currency are outside this comparator.",
            "geth_evm_sha256":GETH,"native_projection_sha256":sha256(raw).hexdigest(),
            "same_exact_signed_transaction":native["transaction"],"source":native["source"],
            "h96":native["predecessor"],"h97":native["terminal"],"actor":native["actor"],"origin":native["origin"],
            "exact_timestamp":native["timestamp"],"exact_native_height":97,"geth_execution_genesis_number":0,
            "observed_context_opcodes":environments,
            "signed_gas":intent["gas"],"native_gas":expected["gas_used"],"geth_gas":int(summary["gasUsed"],16),
            "native_gas_reservation":native["receipt"]["evm_meter"],"native_fee":native["receipt"]["fee"],
            "geth_output":normalized(summary["output"]),"geth_error":summary.get("error"),
            "native_state_sha256":state_hash(native["h97_evm_state"]),"geth_state_sha256":state_hash(world),
            "h96_manager_slots":len(native["h96_evm_state"][intent["to"]]["storage"]),
            "h97_manager_slots":len(world[intent["to"]]["storage"]),"geth_logs":logs,
            "raw_prestate_sha256":sha256(prestate).hexdigest(),"raw_geth_trace_sha256":sha256(observed.stderr).hexdigest(),
            "raw_geth_dump_sha256":sha256(observed.stdout).hexdigest()}
    matched=(summary.get("error") is None and report["geth_output"]==expected["output"] and
             report["geth_gas"]==report["native_gas"] and logs==expected["logs"] and world==native["h97_evm_state"])
    if not matched:
        report["status"]="NO_GO_EXACT_H97_GETH_DIFFERENCE"
    (args.output/"summary.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    check(matched,"raw Geth results retained; exact gas, logs or post-state differs")


if __name__=="__main__":
    main()
