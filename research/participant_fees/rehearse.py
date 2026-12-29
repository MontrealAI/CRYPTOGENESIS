"""Disposable fee reconciliation and cold replay. No retained network or key input."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from secrets import token_urlsafe
from subprocess import check_output
from tempfile import TemporaryDirectory

from cryptogenesis import backup, ledger, sdk, submission, wallet, wallet_sdk
from cryptogenesis.codec import canonical, digest
from cryptogenesis.wallet_app import WalletApplication
from qualification.checkpoint_sync import state_head
from qualification.ethereum_wallet_handoff import RetainedHistory, put
from qualification.native_history import NativeHistory, seal_reader
from qualification.prague.developer.rpc import NativeCampaign, StandardCrypto, need
from qualification.prague.participants.run import A, H, HERE, policy, refuse
from qualification.prague.participants.sdk import Request, Signer, address, message, word
from sovereign_compute import ethereum_intent, evm, native_sdk, prague

from .guard import certified_fees, reserve


def program():
    artifact = json.loads(check_output(["node", HERE/"compile.cjs"]))["Mandate"]["evm"]
    return artifact["bytecode"]["object"], evm.code_commitment(artifact["deployedBytecode"]["object"])


def rehearse(root):
    plan = {"native_actor_roles": {"owner": H, "delegate": A},
            "base": check_output(["git", "rev-parse", "HEAD"], text=True).strip()}
    creation, runtime = program()
    c = NativeCampaign(root, plan, digest("test-participant-fees-v1", plan),
                       StandardCrypto(memory_library="/lib/x86_64-linux-gnu/libcrypto.so.3"))
    c.activate(evm.PROFILE, evm.specification())
    c.activate(prague.PROFILE, prague.specification())
    init = creation + word(int(address(c.chain, A), 16))
    deploy = c.sign(H, "evm_create", {"data": init, "gas": evm.MAX_GAS, "value": 7})
    c.include(deploy)
    escrow = c.chain.state["compute"]["receipts"][submission.transaction_id(deploy)]["evm"]["address"]
    rule = policy(0, address(c.chain, H), 7, 2)
    c.include(c.sign(H, "evm_call", {"data": rule, "gas": evm.MAX_GAS,
                                     "value": 0, "to": escrow, "code": runtime}))
    password = token_urlsafe(32)
    sealed = backup._seal(canonical(wallet.wallet_document(c.keys.pop(A))), password)
    prior = None
    for ticket, amount in enumerate((3, 4)):
        # The first vault and journal are gone only after its sole packet is certified.
        with TemporaryDirectory() as private:
            directory = Path(private)
            vault = wallet_sdk.Vault(directory/"vault")
            vault.restore(A, sealed, password)
            head = state_head(c.chain)
            history = RetainedHistory(root, c.genesis, head)
            try:
                request = Request(1, ticket, amount)
                chain = history.ledger()
                tx = message(chain, A, request.encode("execute"), escrow)
                _, body = ethereum_intent.prepare(chain, A, tx, chain_id=chain.chain_id, max_fee=2_100_000)
                fee = body["payload"]["fee"]
                if prior is None:
                    # Both TEST messages use the same gas and fixed-length calldata.
                    ceiling = 2 * fee
                else:
                    need(prior + fee == ceiling, "fixture fee changed")
                journal = directory/"journal.db"
                signer = Signer(WalletApplication(history, vault), A, chain.chain_id,
                                escrow, runtime, str(journal), ceiling)
                if ticket:
                    refuse(lambda: reserve(replace(signer, fees=ceiling-1), request, password, head=head),
                           "native fee exceeds wallet budget")
                    need(not journal.exists(), "over-budget request reached the journal")
                with ThreadPoolExecutor(2) as pool:
                    packet, retry = pool.map(lambda _: reserve(signer, request, password, head=head), range(2))
                need(packet == retry and packet["body"] == body, "pending request differs")
                c.include(packet)
                prior = fee
                key = submission.transaction_id(packet)
                need(c.chain.state["compute"]["receipts"][key]["status"] == "committed", "settlement")
                print(json.dumps({"height": c.chain.height, "ticket": ticket, "id": key, "fee": fee,
                                  "cap": ceiling, "same_packet": True, "lower_cap_refused": bool(ticket)}),
                      flush=True)
            finally:
                history.history.close()
    put(root, "pin.json", state_head(c.chain))
    print(sha256((root/"pin.json").read_bytes()).hexdigest())


def verify(root, fingerprint):
    raw = (root/"pin.json").read_bytes()
    need(sha256(raw).hexdigest() == fingerprint, "wrong pin")
    head = json.loads(raw)
    genesis = wallet.read_json(root/"genesis.json")
    need("financial_authority" not in genesis and head["height"] == 6, "wrong TEST scope")
    seals = seal_reader(root/"seals")
    history = NativeHistory(genesis, head["chain_id"], seals, retain_blocks=False)
    try:
        creation, runtime = program()
        chain, _ = history.advance(6, head["block_id"])
        need(state_head(chain) == head, "receipt root")
        spent = certified_fees(history, A, head=head)
        records = []
        receipts = chain.state["compute"]["receipts"]
        for height in range(3, 7):
            packet, = history.blocks[height-1]["body"]["transactions"]
            key = submission.transaction_id(packet)
            proof = native_sdk.record_proof(chain, "receipts", key)
            receipt = native_sdk.verify_record_proof(proof, head["state_root"], "receipts", key)
            body = packet["body"]
            payload = body["payload"]
            args = payload["input"]
            need(receipt == receipts[key] and receipt["height"] == body["valid_until"] == height
                 and receipt["status"] == "committed" and payload["fee"] == receipt["fee"]
                 and set(packet["signatures"]) == set(ledger.PQ_ONLY_ALGORITHMS), "certificate")
            if height == 3:
                escrow = receipt["evm"]["address"]
                expected = creation + word(int(address(chain, A), 16))
                need(evm.code_commitment(chain.state["compute"]["evm"][escrow]["code"]) == runtime,
                     "runtime")
            elif height == 4:
                expected = policy(0, address(chain, H), 7, 2)
            else:
                expected = Request(1, height-5, height-2).encode("execute")
            need(body["actor"] == (H if height < 5 else A) and args["data"] == expected
                 and args["value"] == (7 if height == 3 else 0) and args["gas"] == evm.MAX_GAS
                 and (height == 3 or (args["to"] == escrow and args["code"] == runtime)), "intent")
            records.append({"id": key, "fee": receipt["fee"], "height": height})
        need(spent == sum(r["fee"] for r in records[2:]) == 2*records[2]["fee"], "fees")
        need(chain.state["compute"]["evm"][escrow]["balance"] == 0, "escrow")
        for actor in (H, A):
            before = genesis["accounts"][actor]["balance"]
            charges = certified_fees(history, actor, head=head)
            need(before-chain.state["accounts"][actor]["balance"] == charges, "accounting")
        initial = NativeHistory(genesis, head["chain_id"], seals)
        try:
            supply = sdk.native_supply(initial.ledger)["total"]
        finally:
            initial.close()
        need(sdk.native_supply(chain)["total"] == supply, "supply")
        print(json.dumps({"pin": fingerprint, "supply": supply, "agent_fees": spent,
                          "returned_to_owner": 7, "records": records}))
    finally:
        history.close()


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--pin")
    args = cli.parse_args()
    if args.pin is None:
        rehearse(args.output)
    else:
        verify(args.output, args.pin)
