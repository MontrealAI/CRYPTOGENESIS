"""New TEST v6 authenticated capacity execution, reusing exact v5 slot validation.

Only legacy-compatible Prague native messages, not full Ethereum envelopes.
A deterministic resource overrun is distinct from unavailable worker/host.
"""
from pathlib import Path
from socket import socketpair
from subprocess import DEVNULL,Popen,SubprocessError
import sys
from time import monotonic
from cryptogenesis import native_accounts
from cryptogenesis.codec import MAX_BYTES,canonical,loads
from cryptogenesis.ledger import LedgerError,_integer,_object
from . import evm,prague,prague_state_intent,prague_state_execution,prague_resource_execution,prague_temporal_execution
from . import capacity_v6_intent as intent,capacity_policy_v6 as policy
from .isolated_vm import WorkerUnavailable

class Exceeded(Exception):
    def __init__(self,dimension,observed):
        self.dimension,self.observed=dimension,observed

def _exchange(request, account_lookup, slot_lookup, budget):
    deadline = monotonic() + prague._DEADLINE
    accounts, slots = set(), set()
    reply_bytes = 0
    parent, child = socketpair()
    with parent, child, parent.makefile("rb") as stream:
        process = None
        try:
            worker = Path(__file__).with_name("capacity_v6_worker.py")
            process = Popen([sys.executable, "-I", "-B", str(worker)], stdin=child, stdout=child,
                            stderr=DEVNULL, close_fds=True, env={"LANG": "C"})
            child.close()
            encoded = canonical(request) + b"\n"
            for _ in range(prague.MAX_ADDRESSES + prague_state_intent.MAX_SLOT_READS + 1):
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise TimeoutError("authenticated Prague worker deadline exceeded")
                parent.settimeout(remaining)
                parent.sendall(encoded)
                line = stream.readline(MAX_BYTES + 2)
                if not line.endswith(b"\n"):
                    raise ValueError("incomplete authenticated Prague worker frame")
                message = _object(loads(line[:-1]), label="authenticated Prague worker frame")
                if set(message) == {"result"}:
                    if process.wait(timeout=max(0, deadline - monotonic())):
                        raise ValueError("authenticated Prague worker failed")
                    return message["result"], accounts, slots, reply_bytes
                if set(message) == {"read"}:
                    address = message["read"]
                    evm.hex_bytes(address, 20, exact=20, label="account read address")
                    if address in accounts:
                        raise ValueError("duplicate authenticated account read")
                    if len(accounts) >= budget["account_reads"]:
                        raise Exceeded("account_reads",len(accounts)+1)
                    accounts.add(address)
                    reply = {"row": account_lookup(address)}
                else:
                    _object(message, {"slot"}, "Prague slot request")
                    coordinate = message["slot"]
                    if type(coordinate) is not list or len(coordinate) != 2:
                        raise ValueError("invalid authenticated Prague slot coordinate")
                    address, key = coordinate
                    raw = evm.hex_bytes(address, 20, exact=20, label="slot account address")
                    evm.hex_bytes(key, 32, exact=32, label="slot read key")
                    pair = (address, key)
                    if (address not in accounts or raw.startswith(evm.ADDRESS_PREFIX) or pair in slots
                             ):
                        raise ValueError("unexpected authenticated Prague slot read")
                    if len(slots) >= budget["slot_reads"]:
                        raise Exceeded("slot_reads",len(slots)+1)
                    slots.add(pair)
                    reply = {"word": slot_lookup(address, key)}
                encoded = canonical(reply) + b"\n"
                reply_bytes += len(encoded)
                if reply_bytes > budget["state_reply_bytes"]:
                    raise Exceeded("state_reply_bytes",reply_bytes)
            raise ValueError("authenticated Prague worker exhausted the exchange")
        except (OSError, SubprocessError, ValueError) as error:
            raise WorkerUnavailable("isolated authenticated Prague worker unavailable") from error
        finally:
            if process is not None and process.poll() is None:
                process.kill()
                process.wait()


def execute(ledger,state,actor,action,data,height,wire_bytes,*,static=False):
    from .runtime import ExecutionFailure

    config=ledger.compute_config(state)["capacity_v6"]
    message=intent.prepare(action,data,config,wire_bytes=wire_bytes)
    budget=data["reservation"]
    actual=policy.zeros()
    # Ingress charges the signed declared wire reservation; actual signed
    # bytes are checked before execution. The unsigned review has no signatures.
    actual.update(wire_bytes=budget["wire_bytes"],calldata_bytes=len(message["data"])//2)
    timestamp = prague_temporal_execution._certified_timestamp(state, height)
    accounts, records = state["accounts"], state["compute"]["evm"]
    origin = accounts[actor]
    if action == "evm_call":
        target = records.get(message["to"])
        if not target or evm.code_commitment(target["code"]) != message["code"]:
            raise LedgerError("EVM target differs from the exact signed runtime commitment")
    if message["value"] > origin["balance"]:
        raise LedgerError("insufficient native funds for the signed EVM message")
    prefix = evm.ADDRESS_PREFIX.hex()
    principals = {}

    def account_lookup(address):
        if not address.startswith(prefix):
            record = records.get(address)
            if record is None:
                return None
            return {"balance": record["balance"], "nonce": record["nonce"], "code": record["code"],
                    "storage_count": len(record["storage"])}
        number = int(address[len(prefix):], 16)
        name = actor if number == origin["compute_id"] else native_accounts.compute_name(accounts, number)
        if name is None:
            return None
        account = accounts[name]
        principals[address] = account
        return {"balance": account["balance"], "nonce": account["nonce"]}

    def slot_lookup(address, key):
        row = records.get(address)
        return None if row is None else row["storage"].get(key)

    request = {"actor": origin["compute_id"], "chain": ledger.chain_id,
               "tip": None if static else ledger.tip, "height": height, "timestamp": timestamp,
               "static": static, "message": message,"block_gas":config["policy"]["block"]["gas"]}
    try:
        result,accessed,slots,reply_bytes=_exchange(request,account_lookup,slot_lookup,budget)
    except Exceeded as error:
        actual[error.dimension]=error.observed
        return None,actual,"resource-exhausted"
    if result == {"limit": True}:
        # Old worker limit reason is opaque; never invent a measured overrun.
        # No certificate/fee settlement from an unavailable result.
        raise WorkerUnavailable("v6 inherited worker limit lacks authenticated resource attribution")
    actual.update(account_reads=len(accessed),slot_reads=len(slots),state_reply_bytes=reply_bytes)
    try:
        _object(result, {"records", "balances", "receipt"}, "authenticated Prague execution result")
        receipt = _object(result["receipt"], label="authenticated Prague receipt")
        intent.validate_receipt(receipt,action,budget["gas"])
        if receipt["gas_used"] > message["gas"]:
            raise LedgerError("Prague execution exceeds the signed gas reservation")
        if action == "evm_call" and receipt["address"] != message["to"]:
            raise LedgerError("Prague receipt changes the signed destination")
        changed = _object(result["records"], label="authenticated Prague account writes")
        balances = _object(result["balances"], label="native Prague balance writes")
        if (not balances.keys() <= principals.keys()
                or ((static or receipt["outcome"] != "success") and (changed or balances))):
            raise LedgerError("Prague effects modify unproved accounts, a static query, or a failed message")
        actual.update(gas=receipt["gas_used"],account_writes=len(changed)+len(balances),
                      slot_writes=sum(len(v["slots"]) for v in changed.values() if v is not None),
                      log_bytes=len(canonical(receipt["logs"])),return_bytes=len(receipt["output"])//2)
        if receipt["outcome"] != "success" or static:
            if not policy.fits(actual,budget): return None,actual,"resource-exhausted"
            return receipt,actual,receipt["outcome"]
        effects = prague_state_execution._validated_delta(changed, accessed, slots, records)
        from cryptogenesis.state_pages import EVM_RECORD_RESERVE
        from cryptogenesis.evm_storage import WORD_RESERVE
        # Positive incremental *reserved* footprint, not measured serialized
        # growth. No deletion credit; global application reservation governs.
        actual["storage_growth_bytes"]=sum(
            (EVM_RECORD_RESERVE if records.get(a) is None else 0)
            +WORD_RESERVE*max(0,len(v["storage"])-len((records.get(a) or {"storage":{}})["storage"]))
            for a,v in effects.items() if v is not None)
        actual["runtime_code_bytes"]=sum(len(v["code"])//2 for a,v in effects.items()
            if v is not None and v["code"]!=(records.get(a) or {}).get("code",""))
        if not policy.fits(actual,budget): return None,actual,"resource-exhausted"
        total = sum((record or {}).get("balance", 0) - (records.get(address) or {}).get("balance", 0)
                    for address, record in effects.items())
        for address, value in balances.items():
            account = principals[address]
            delta = _integer(value, label="Prague native balance") - account["balance"]
            if not delta or (delta < 0 and (account is not origin or -delta > message["value"])):
                raise LedgerError("Prague effects exceed the signed native debit")
            if delta > 0 and not ledger._account_ready(account, set(state["retired_families"])):
                raise LedgerError("native EVM recipient has no active ownership policy")
            total += delta
        if total:
            raise LedgerError("Prague effects violate native currency conservation")
        if action == "evm_create":
            prague_resource_execution._validate_creation(receipt, effects, records, origin)
            predecessor = records.get(receipt["address"])
            if predecessor is not None and len(predecessor["storage"]):
                raise LedgerError("CREATE receipt cannot replace populated storage")
    except ValueError as error:
        raise WorkerUnavailable("authenticated Prague worker returned invalid effects") from error

    for address, record in effects.items():
        if record is None:
            del records[address]
        else:
            records[address] = record
    for address, value in balances.items():
        principals[address]["balance"] = value
    return receipt,actual,"success"


def query(ledger,actor,address,code,data,*,gas=100000):
    config=ledger.compute_config()["capacity_v6"]
    p=config["policy"]
    budget=dict(p["tx"],gas=gas)
    raw={"to":address,"code":code,"data":data,"gas":gas,"value":0,
         "runtime":intent.PROFILE,"policy":intent.verify_reservation(config),"reservation":budget}
    receipt,actual,outcome=execute(ledger,ledger._state,actor,"evm_call",raw,ledger.height,1,static=True)
    if receipt is None:
        raise LedgerError("capacity query exceeded its reviewed reservation")
    return receipt
