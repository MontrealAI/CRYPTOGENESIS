"""Disposable four-seat qualification. No connection to retained networks."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
from pathlib import Path
from secrets import token_urlsafe
from subprocess import check_output
import sys
from tempfile import TemporaryDirectory

from eth_hash.auto import keccak
from cryptogenesis import backup, sdk, submission, wallet, wallet_sdk
from cryptogenesis.codec import canonical, digest
from cryptogenesis.wallet_app import WalletApplication
from qualification.ethereum_wallet_handoff import RetainedHistory, put
from qualification.prague.developer.rpc import NativeCampaign, StandardCrypto, need, state_head
from sovereign_compute import evm, native_sdk, prague
from .sdk import Request, Signer, address, approve, message, selector, word

BASE = "31122067454524c44aa08b03b299a596aecd8865"
H, A, B = ("sponsor-"+str(i) for i in range(3))
HERE = Path(__file__).parent


def policy(rev, target, amount, calls, *, kind=0, data="", code="", start=1, end=80):
    types = "uint8,address,bytes32,bytes32," + ",".join(["uint64"]*6)
    return (selector("replace(uint256,("+types+"))") + word(rev) + word(kind)
            + word(int(target, 16)) + (keccak(bytes.fromhex(code)).hex() if kind != 2 else word(0))
            + keccak(bytes.fromhex(data)).hex()
            + "".join(map(word, (start, end, amount, amount, 500000, calls))))


def refuse(action, error):
    try:
        action()
    except ValueError as exc:
        if str(exc) == error:
            return
        raise
    raise AssertionError(error)


def run(root, tmp):
    artifacts = json.loads(check_output(["node", HERE/"compile.cjs"]))
    creation = artifacts["Mandate"]["evm"]["bytecode"]["object"]
    runtime = evm.code_commitment(artifacts["Mandate"]["evm"]["deployedBytecode"]["object"])
    register = artifacts["Register"]["evm"]["bytecode"]["object"]
    plan = {"native_actor_roles": {"owner": H, "first": A, "second": B}, "base": BASE}
    c = NativeCampaign(root, plan, digest("participants-v1", plan), StandardCrypto(
        memory_library="/lib/x86_64-linux-gnu/libcrypto.so.3"))
    c.activate(evm.PROFILE, evm.specification())
    c.activate(prague.PROFILE, prague.specification())
    history = RetainedHistory(root, c.genesis, state_head(c.chain))
    accounts = {name: address(c.chain, name) for name in (H, A, B)}
    passwords = {name: token_urlsafe(32) for name in accounts}
    apps = {}
    for name in accounts:
        vault = wallet_sdk.Vault(tmp/name)
        encrypted = backup._seal(canonical(wallet.wallet_document(c.keys.pop(name))), passwords[name])
        if name == H:
            owner_backup = encrypted
        else:
            vault.restore(name, encrypted, passwords[name])
        apps[name] = WalletApplication(history, vault)
    events = []

    def include(packet, success=True):
        key = submission.transaction_id(packet)
        c.include(packet)
        head = state_head(c.chain)
        history.advance(head)
        need(history.receipt(key)["state"] == "verified", "missing transaction")
        proof = native_sdk.record_proof(c.chain, "receipts", key)
        receipt = native_sdk.verify_record_proof(proof, head["state_root"], "receipts", key)
        print(head["height"], packet["body"]["actor"], receipt["status"], flush=True)
        need((receipt["status"] == "committed") == success, "unexpected outcome")
        need(sdk.native_supply(c.chain)["total"] == c.supply, "supply")
        events.append({"id": key, "head": head, "status": receipt["status"]})
        return receipt.get("evm", {}).get("address")

    def send(name, data, target=None, amount=0, success=True):
        tx = message(c.chain, name, data, target, amount)
        if not events:
            from .browser import authorize
            packet = authorize(apps[name], name, passwords[name], tx, c.chain.chain_id, owner_backup)
        elif not success:
            # Disposable delegate signs outside the SDK to check the contract's independent refusal.
            c.keys[name] = apps[name].vault._unlock(name, passwords[name])
            try:
                packet = c.sign(name, "evm_call", {"to": target, "code": runtime, "value": 0,
                                                   "data": data, "gas": evm.MAX_GAS})
            finally:
                del c.keys[name]
        else:
            packet = approve(apps[name], name, passwords[name], tx, c.chain.chain_id, 2100000)
        return include(packet, success)

    escrows = {n: send(H, creation+word(int(accounts[n], 16)), amount=20) for n in (A, B)}
    x, y = escrows.values()
    agents = {n: Signer(apps[n], n, c.chain.chain_id, escrows[n], runtime,
                        str(tmp/"journal.db"), 20000000) for n in (A, B)}

    def reserve(n, req):
        return agents[n].reserve(req, passwords[n])

    def balance(n):
        return c.chain.state["accounts"][n]["balance"]

    send(H, policy(0, accounts[B], 7, 2), x)
    send(H, policy(0, accounts[H], 5, 1), y)
    one, two = Request(1, 0, 7), Request(1, 0, 5)
    refuse(lambda: reserve(A, replace(one, amount=8)), "OUT_OF_SCOPE")
    refuse(lambda: reserve(A, replace(one, data="ff")), "OUT_OF_SCOPE")
    with ThreadPoolExecutor(3) as pool:
        first, second, retry = pool.map(reserve, (A, B, A), (one, two, one))
    need(first == retry, "non-idempotent retry")
    refuse(lambda: reserve(A, replace(one, amount=1)), "PENDING")
    before = balance(B)
    include(first)
    need(balance(B) == before+7, "wrong credit")
    # Reopen the encrypted vault and reconstruct history from public certificates.
    restored = wallet_sdk.Vault(tmp/"recovered")
    restored.restore(B, apps[B].vault.extract(B), passwords[B])
    history = RetainedHistory(root, c.genesis, state_head(c.chain))
    for app in apps.values():
        app.history = history
    apps[B].vault = restored
    before = balance(H)
    refreshed = reserve(B, two)
    need(second != refreshed, "expired reservation")
    include(refreshed)
    need(balance(H) == before+5, "wrong owner credit")
    refuse(lambda: reserve(A, Request(1, 1, 1)), "OUT_OF_SCOPE")
    # Direct native calls exercise settlement independently of the request filter.
    send(A, Request(1, 1, 1).encode("execute"), x, success=False)
    send(B, selector("stop()"), x, success=False)
    send(H, policy(1, "0", 0, 1, kind=2, data=register), x)
    deployment = Request(2, 1, 0, register)
    old = set(c.chain.state["compute"]["evm"])
    include(reserve(A, deployment))
    shared, = set(c.chain.state["compute"]["evm"])-old
    record = selector("record()")
    send(H, record, shared)
    code = c.chain.state["compute"]["evm"][shared]["code"]
    send(H, policy(2, shared, 0, 2, kind=1, data=record, code=code), x)
    include(reserve(A, Request(3, 2, 0, record)))
    for who in (accounts[H], x):
        result = prague.query(c.chain, H, shared, evm.code_commitment(code),
                               selector("entries(address)")+word(int(who, 16)))
        need(result["output"] == word(1), "shared register mismatch")
    pending = Request(3, 3, 0, record)
    reserve(A, pending)
    send(H, selector("stop()"), x)
    refuse(lambda: reserve(A, pending), "OUT_OF_SCOPE")
    send(A, pending.encode("execute"), x, success=False)
    send(H, policy(4, accounts[A], 3, 1), x)
    send(A, pending.encode("execute"), x, success=False)
    before = balance(A)
    send(H, policy(1, accounts[A], 3, 1), y)
    include(reserve(B, Request(2, 1, 3)))
    need(balance(A) == before+3, "reverse payment")
    from .browser import verify
    history.chain_id = c.chain.chain_id
    verify(apps[H], events[5]["id"])
    put(root, "events.json", events)
    put(root, "pin.json", state_head(c.chain))
    print(state_head(c.chain))


if __name__ == "__main__":
    with TemporaryDirectory() as work:
        run(Path(sys.argv[1]), Path(work))
