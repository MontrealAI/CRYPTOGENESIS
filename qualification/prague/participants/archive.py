"""Check reconciliation after actual eviction from the native receipt window."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from subprocess import check_output

from cryptogenesis import submission
from qualification.ethereum_wallet_handoff import RetainedHistory
from sovereign_compute import native, native_sdk
from .run import BASE, H, HERE, NativeCampaign, StandardCrypto, digest, evm, need, prague, state_head
from .sdk import reconcile, selector


def exercise(root):
    plan = {"native_actor_roles": {"actor": H}, "base": BASE}
    c = NativeCampaign(root, plan, digest("participant-archive-v1", plan),
                       StandardCrypto(memory_library="/lib/x86_64-linux-gnu/libcrypto.so.3"))
    c.activate(evm.PROFILE, evm.specification())
    c.activate(prague.PROFILE, prague.specification())
    creation = json.loads(check_output(["node", HERE/"compile.cjs"]))["Register"]["evm"]["bytecode"]["object"]
    packet = c.sign(H, "evm_create", {"gas": evm.MAX_GAS, "data": creation, "value": 0})
    c.include(packet)
    original = state_head(c.chain)
    key = submission.transaction_id(packet)
    record = c.chain.state["compute"]["receipts"][key]
    target = record["evm"]["address"]
    code = evm.code_commitment(c.chain.state["compute"]["evm"][target]["code"])
    for _ in range(native.MAX_RECEIPTS):
        c.include(c.sign(H, "evm_call", {"gas": evm.MAX_GAS, "data": selector("record()"),
                                         "to": target, "code": code, "value": 0}))
    terminal = state_head(c.chain)
    history = RetainedHistory(root, c.genesis, terminal)
    try:
        need(key not in history.ledger().state["compute"]["receipts"], "receipt still present")
        result = reconcile(history, c.chain.chain_id, key)
        need(result["proof_height"] == original["height"] and result["root"] == original["state_root"]
             and result["certificate"]["block_id"] == original["block_id"], "wrong historical root")
        need(native_sdk.verify_record_proof(result["proof"], original["state_root"], "receipts", key)
             == record, "historical receipt changed")
        need(state_head(history.ledger()) == terminal, "observer rolled back")
        print(json.dumps({"receipt": key, "inclusion": original, "verified_through": terminal}))
    finally:
        history.history.close()


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        exercise(Path(directory))
