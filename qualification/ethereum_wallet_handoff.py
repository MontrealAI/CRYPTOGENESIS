"""Exercise an Ethereum-shaped call through the desktop wallet and certified native admission."""

from argparse import ArgumentParser
from base64 import b64encode
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
from secrets import token_urlsafe
from subprocess import check_output
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter_ns
from types import SimpleNamespace

from cryptogenesis import backup, custody, ledger, sdk, submission, wallet, wallet_sdk
from cryptogenesis.codec import canonical, loads
from cryptogenesis.wallet_app import WalletApplication
from qualification import commission_pool_campaign as procurement
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.prague_scale import escrow_abi
from qualification.universal_compute import encode
from sovereign_compute import evm, native_sdk, prague_rpc


OWNER = procurement.BUYER
RECIPIENT = procurement.FIRST
FUNDED, WITHDRAWN = 19, 7
GAS = 100_000
ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


@contextmanager
def serving(server):
    with server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join(8)


def cast_output(cast, *args):
    return check_output([cast, *args], text=True, timeout=20).strip()


def rpc(cast, url, method, *params):
    return json.loads(cast_output(cast, "rpc", "--rpc-url", url, method, *params))


class RetainedHistory:
    def __init__(self, root, genesis, head):
        self.history = NativeHistory(genesis, head["chain_id"], seal_reader(root / "seals"))
        self.advance(head)

    def advance(self, head):
        actual, _ = self.history.advance(head["height"], head["block_id"])
        require(state_head(actual) == head, "certified history differs from the retained pin")

    def ledger(self):
        return self.history.ledger

    def receipt(self, identity):
        return wallet_sdk.certify(self.history.blocks, identity)


def put(directory, name, value):
    wallet.write_json(directory / name, value)


def account_alias(chain, name):
    return "0x" + evm.native_address(chain.state["accounts"][name]["compute_id"])


def prepare_deployment(fixture, keys, compiled):
    chain = fixture.ledger
    proposal = native_sdk.proposal(chain, OWNER, "evm_create", {"gas": 500_000, "value": 0, "data": compiled["create"]})
    body = chain.transaction("compute", OWNER, proposal["payload"], valid_for=1)
    packet = ledger.envelope(body, wallet.sign_message(chain.crypto, keys[OWNER], ledger.tx_message(body)))
    fixture.include(packet)
    receipt = fixture.ledger.state["compute"]["receipts"][submission.transaction_id(packet)]
    require(receipt["status"] == "committed", "the certified escrow deployment failed")
    return receipt["evm"]["address"]


def refuse(controls, name, action, reason):
    try:
        action()
    except ValueError as error:
        require(reason in str(error), f"unexpected refusal for {name}")
        controls[name] = str(error)
    else:
        raise ValueError(f"failed to refuse {name}")


def state_observation(cast, chain, owner_alias, contract):
    key = cast_output(cast, "calldata", "deposits(address)", owner_alias)
    with serving(prague_rpc.LoopbackRPC(0, prague_rpc.CheckpointView(chain))) as endpoint:
        retained_code = rpc(cast, endpoint, "eth_getCode", contract, "latest")
        raw = rpc(cast, endpoint, "eth_call", json.dumps({"from": owner_alias, "to": contract, "data": key}), "latest")
    return {"head": state_head(chain), "code": evm.code_commitment(retained_code[2:]), "deposit": int(raw, 16)}


def wallet_submit(root, selected, history, app, pool, fixture, handoff, label, passphrase, controls):
    before = history.ledger()
    review = app.prepare_compute({"account": OWNER, "proposal": canonical(handoff).decode("ascii")})
    approval = review["review"]["approval"]
    fragments = app.sign({"request": review["request"], "approval": approval,
                          "credentials": [{"vault": selected, "password": b64encode(passphrase.encode()).decode("ascii"),
                                           "purpose": "authorize"}]})
    parts = loads(fragments["fragments"])
    if label == "fund":
        refuse(controls, "one-family-approval", lambda: app.assemble(
            {"request": review["request"], "approval": approval, "fragments": [canonical(parts[:1]).decode("ascii")]}),
            "insufficient distinct active signature families")
    assembly = app.assemble({"request": review["request"], "approval": approval, "fragments": [fragments["fragments"]]})
    ready = app.submit({"envelope": assembly["envelope"]})
    require(ready["id"] == assembly["id"] and ready["gateway_report"] == "queued", "native admission did not queue the signed call")
    plans = pool._plans(before, [seal["native_block"] for seal in fixture.seals], reserve=False, count=1)
    require(len(plans) == 1 and plans[0][0] == assembly["id"], "the certified fixture did not select the queued envelope")
    fixture.include(plans[0][1]["transactions"][0])
    after = fixture.ledger
    put(root, f"seals/{after.height:08d}.json", fixture.seals[-1])
    history.advance(state_head(after))
    pool._plans(history.ledger(), [seal["native_block"] for seal in fixture.seals], reserve=False, count=1)
    require(app.gateway.receipt(assembly["id"])["state"] == "certified", "gateway lost track of certified inclusion")
    certified = history.receipt(assembly["id"])
    require(certified and certified["state"] == "verified", "wallet failed to verify the native receipt")
    proof = native_sdk.record_proof(after, "receipts", assembly["id"])
    exported = {"handoff": handoff, "wallet_review": review, "fragments": parts, "envelope": loads(assembly["envelope"]),
                "admission": ready, "verified_inclusion": certified, "proof": proof, "head": state_head(after)}
    put(root, label + ".json", exported)
    return exported


def run(root, cast, expected_source):
    began = perf_counter_ns()
    source = check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    require(source == expected_source and not check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT),
            "the wallet campaign requires its clean expected source")
    root.mkdir(mode=0o700)
    (root / "seals").mkdir()
    genesis, fixture, keys = procurement.native_material(source)
    compiled = escrow_abi()
    contract = "0x" + prepare_deployment(fixture, keys, compiled)
    for height, seal in enumerate(fixture.seals, 1):
        put(root, f"seals/{height:08d}.json", seal)
    put(root, "genesis.json", genesis)
    opening = state_head(fixture.ledger)
    wallet_history = RetainedHistory(root, genesis, opening)
    owner = account_alias(wallet_history.ledger(), OWNER)
    recipient = account_alias(wallet_history.ledger(), RECIPIENT)
    controls, observations = {}, [state_observation(cast, wallet_history.ledger(), owner, contract)]
    expected_code = evm.code_commitment(compiled["runtime"])
    require(observations[0]["code"] == expected_code and observations[0]["deposit"] == 0,
            "unexpected certified escrow opening state")
    passphrase = token_urlsafe(32)

    def form(calldata, value):
        return {"schema": native_sdk.ETHEREUM_CALL_HANDOFF, "chain_id": opening["chain_id"], "code": expected_code,
                "max_fee": hex(GAS + 10), "call": {"from": owner, "to": contract, "data": calldata,
                                                    "value": hex(value), "gas": hex(GAS)}}

    with TemporaryDirectory(prefix="sovereign-ethereum-handoff-") as temporary:
        private_root = Path(temporary)
        pool = submission.TransactionPool(private_root / "pool", opening["chain_id"])
        vault = wallet_sdk.Vault(private_root / "vault")
        source_keys = keys.pop(OWNER)
        encrypted = backup._seal(canonical(wallet.wallet_document(source_keys)), passphrase)
        vault.restore("owner", encrypted, passphrase)
        del source_keys, encrypted
        view = SimpleNamespace(current=wallet_history.ledger)
        with serving(submission.AdmissionServer(0, view, pool)) as gateway:
            app = WalletApplication(wallet_history, vault, wallet_sdk.Gateway(gateway, allow_loopback=True))
            first = form(cast_output(cast, "calldata", "fund()"), FUNDED)
            cases = [
                ("foreign native chain", {**first, "chain_id": "0" * 96 + ":" + "0" * 96}, OWNER, "different native chain"),
                ("different selected owner", first, RECIPIENT, "not the selected native owner's alias"),
                ("different certified code", {**first, "code": "0" * 96 + ":" + "0" * 96}, OWNER, "expected certified code"),
                ("fee above limit", {**first, "max_fee": "0x0"}, OWNER, "exceeds the handoff budget"),
                ("ambiguous calldata", {**first, "call": {**first["call"], "input": first["call"]["data"]}}, OWNER,
                 "exactly one Ethereum input field"),
            ]
            for name, draft, account, reason in cases:
                refuse(controls, name, lambda: app.prepare_compute({"account": account,
                       "proposal": canonical(draft).decode("ascii")}), reason)
            fund = wallet_submit(root, "owner", wallet_history, app, pool, fixture, first, "fund", passphrase, controls)
            observations.append(state_observation(cast, wallet_history.ledger(), owner, contract))
            refuse(controls, "stale approved request", lambda: custody.inspect_request(
                wallet_history.ledger(), loads(fund["wallet_review"]["request"])), "independently pinned archive head")
            withdraw = form(cast_output(cast, "calldata", "withdraw(address,uint256)", recipient, str(WITHDRAWN)), 0)
            wallet_submit(root, "owner", wallet_history, app, pool, fixture, withdraw, "withdraw", passphrase, controls)
            observations.append(state_observation(cast, wallet_history.ledger(), owner, contract))
    terminal = state_head(fixture.ledger)
    require([item["deposit"] for item in observations] == [0, FUNDED, FUNDED - WITHDRAWN], "unexpected provider readback")
    put(root, "pins.json", {"opening": opening, "terminal": terminal})
    put(root, "provider.json", {"tool": cast_output(cast, "--version"), "observations": observations})
    put(root, "controls.json", controls)
    result = verify(root, opening, terminal)
    result.update(source=source, wall_ms=(perf_counter_ns() - began) // 1_000_000)
    put(root, "report.json", result)
    return result


def verify(root, opening, terminal):
    genesis = wallet.read_json(root / "genesis.json")
    require("financial_authority" not in genesis, "the handoff must replay only valueless evidence")
    history = RetainedHistory(root, genesis, opening)
    before = history.ledger()
    owner_before = before.state["accounts"][OWNER]
    recipient_before = before.state["accounts"][RECIPIENT]["balance"]
    supply = sdk.native_supply(before)["total"]
    abi = escrow_abi()
    expected_code = evm.code_commitment(abi["runtime"])
    owner_alias = account_alias(before, OWNER)
    recipient_alias = account_alias(before, RECIPIENT)
    expected = {"fund": (encode(abi, "fund()"), FUNDED),
                "withdraw": (encode(abi, "withdraw(address,uint256)", int(recipient_alias, 16), WITHDRAWN), 0)}
    results = []
    for label in ("fund", "withdraw"):
        entry = wallet.read_json(root / f"{label}.json")
        call = entry["handoff"]["call"]
        request = loads(entry["wallet_review"]["request"])
        body, approval = request["transaction"], entry["wallet_review"]["review"]["approval"]
        payload = native_sdk.read_proposal(before, OWNER, entry["handoff"])
        expected_calldata, expected_value = expected[label]
        displayed = WalletApplication._review_compute(before, OWNER, entry["handoff"])
        require(displayed == entry["wallet_review"] and call["from"] == owner_alias
                and call["data"] == "0x" + expected_calldata and int(call["value"], 16) == expected_value
                and payload["input"]["code"] == expected_code, "the approval display, address, ABI bytes or value differ")
        require(body == before.transaction("compute", OWNER, payload, valid_for=1), "stored handoff differs from the replayed request")
        assembled = wallet_sdk.assemble(before, request, approval, entry["fragments"])
        require(assembled["envelope"] == entry["envelope"] and set(entry["envelope"]["signatures"]) == set(ledger.PQ_ONLY_ALGORITHMS),
                "native signatures differ from the retained envelope")
        identity = assembled["id"]
        head = entry["head"]
        require(head["height"] == before.height + 1, "wallet request did not settle at the next certified height")
        history.advance(head)
        after = history.ledger()
        inclusion = history.receipt(identity)
        require(inclusion == entry["verified_inclusion"], "native inclusion differs from the public wallet receipt")
        receipt = native_sdk.verify_record_proof(entry["proof"], head["state_root"], "receipts", identity)
        require(receipt["status"] == "committed" and receipt["evm"]["outcome"] == "success" and receipt["fee"] == payload["fee"],
                "certificate did not bind successful execution and exact fee")
        require(after.state["accounts"][OWNER]["nonce"] == body["nonce"] + 1 and sdk.native_supply(after)["total"] == supply,
                "wallet nonce did not advance exactly once or native supply changed")
        results.append({"action": label, "transaction_id": identity, "block_id": inclusion["block_id"], "height": inclusion["height"],
                        "state_root": head["state_root"], "native_nonce": body["nonce"], "policy_version": body["policy_version"],
                        "valid_until": body["valid_until"], "fee": receipt["fee"], "gas_used": receipt["evm"]["gas_used"],
                        "log_count": len(receipt["evm"]["logs"]), "reviewed_call_sha256": sha256(canonical(call)).hexdigest(),
                        "owner_debit": before.state["accounts"][OWNER]["balance"] - after.state["accounts"][OWNER]["balance"]})
        before = after
    require(state_head(before) == terminal and before.state["accounts"][OWNER]["nonce"] == owner_before["nonce"] + 2,
            "wallet replay did not reach the separately supplied terminal head")
    require(before.state["accounts"][RECIPIENT]["balance"] - recipient_before == WITHDRAWN
            and results[0]["owner_debit"] == FUNDED + results[0]["fee"] and results[1]["owner_debit"] == results[1]["fee"],
            "escrow transfer, fee or owner debit differs")
    return {"schema": "sovereign.ethereum-wallet-handoff-qualification.v1", "status": "PASS_VALUELESS_NATIVE_HANDOFF",
            "scope": "One local administration with real owner and finality signatures, a real loopback admission gateway and native receipt proof. No public or financial network.",
            "owner": OWNER, "owner_alias": owner_alias, "recipient": RECIPIENT, "recipient_alias": recipient_alias,
            "code": expected_code, "recipient_credit": WITHDRAWN, "conserved_native_supply": supply,
            "opening": opening, "terminal": terminal, "transactions": results}


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("certify", "verify"))
    cli.add_argument("directory", type=Path)
    cli.add_argument("--cast")
    cli.add_argument("--source")
    cli.add_argument("--trusted-pins", type=Path)
    args = cli.parse_args()
    if args.action == "certify":
        require(args.cast and args.source, "certification needs the chosen Foundry cast and exact source")
        result = run(args.directory, args.cast, args.source)
    else:
        require(args.trusted_pins, "verification needs independently retained checkpoint pins")
        pins = wallet.read_json(args.trusted_pins)
        result = verify(args.directory, pins["opening"], pins["terminal"])
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
