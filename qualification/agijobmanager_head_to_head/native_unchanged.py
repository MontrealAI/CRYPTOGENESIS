"""Execute and keylessly restore the unchanged Manager constructor on a fresh native V5 history."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import resource
import subprocess
import time

from eth_abi import encode
from eth_utils import keccak

from cryptogenesis import evolution_constitution, evolution_registry as registry, ledger, sdk, wallet
from cryptogenesis.codec import digest
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import (
    batch_campaign, evm, native_sdk, omega_campaign, prague, prague_resource_execution,
    prague_resources, prague_state_execution, prague_state_intent,
    prague_temporal_execution, prague_temporal_intent,
)
from sovereign_compute.native_campaign import AS_OF

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "freeze.json").read_bytes())
SOURCE = PLAN["native"]["source"]
OWNER = "sponsor-0"
CONTRACT = ("contracts/AGIJobManager.sol", "AGIJobManager")
MOCK = ("contracts/test/MockERC20.sol", "MockERC20")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def profiles():
    return (
        (evm.PROFILE, evm.specification()),
        (prague.PROFILE, prague.specification()),
        (prague_resources.PROFILE, prague_resource_execution.specification()),
        (prague_temporal_intent.PROFILE, prague_temporal_execution.specification()),
        (prague_state_intent.PROFILE, prague_state_execution.specification()),
    )


def material():
    crypto, seats, keys, genesis = batch_campaign.material(StandardCrypto())
    omega_campaign.policies(genesis)
    genesis["accounts"][OWNER]["balance"] = 150_000_000
    genesis["certified_time"] = {"anchor": AS_OF, "max_clock_error": 2, "max_staleness": 20}
    evidence = digest("matched-agijobmanager-freeze-v1", PLAN)
    reviewers = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in registry.BASE}
    genesis[registry.FIELD] = {
        "constitution": evolution_constitution.pin(),
        "active": {name: registry.descriptor(profile, SOURCE, evidence, evidence, evidence)
                   for name, profile in registry.BASE.items()},
        "reviewers": {name: ledger.make_policy(material.values()) for name, material in reviewers.items()},
    }
    return genesis, SealingFixture(StandardNativeLedger(genesis, crypto), seats, keys), reviewers["evm"], evidence


def admit(fixture, reviewer, evidence):
    for implementation, specification in profiles():
        chain = fixture.ledger
        terms = {"component": "evm", "successor": registry.descriptor(
            implementation, SOURCE, prague.dependencies(), specification, evidence),
            "constitution": evolution_constitution.pin(),
            "previous": digest("evolution-capability-v1", registry.active(chain.state, "evm")),
            "parent": chain.tip, "state_root": chain.state_commitment(), "height": chain.height + 1}
        body = chain.transaction(registry.KIND, "governance", terms, valid_for=1)
        approvals = {name: wallet.sign_message(chain.crypto, fixture.keys[name], ledger.tx_message(body))
                     for name in sorted(chain.state["governors"])[:chain.quorum]}
        review = wallet.sign_message(chain.crypto, reviewer, ledger.proof_message(body))
        packet = ledger.envelope(body, approvals=approvals, proof=review)
        if chain.state.get("certified_time", {}).get("activation_height"):
            fixture.include(packet, timestamp=AS_OF + chain.height + 1)
        else:
            fixture.include(packet)


def creation(fixture, data):
    chain = fixture.ledger
    before = chain.state["compute"].get("evm", {})
    old_balance = chain.state["accounts"][OWNER]["balance"]
    terms = native_sdk.proposal(chain, OWNER, "evm_create", {"gas": prague_resources.MAX_CREATE_GAS, "value": 0, "data": data})["payload"]
    body = chain.transaction("compute", OWNER, terms, valid_for=1)
    auth = wallet.sign_message(chain.crypto, fixture.keys[OWNER], ledger.tx_message(body))
    require(set(auth) == set(ledger.PQ_ONLY_ALGORITHMS), "expected dual-PQ owner authorization")
    packet = ledger.envelope(body, auth)
    tick = time.perf_counter_ns()
    fixture.include(packet, timestamp=AS_OF + chain.height + 1)
    elapsed = time.perf_counter_ns() - tick
    rec = fixture.ledger.state["compute"]["receipts"][transaction_id(packet)]
    require(old_balance - fixture.ledger.state["accounts"][OWNER]["balance"] == rec["fee"],
            "native fee does not reconcile")
    after = fixture.ledger.state["compute"].get("evm", {})
    return {
        "height": fixture.ledger.height, "wall_ns": elapsed, "transaction": transaction_id(packet),
        "fee": rec["fee"], "receipt": rec["evm"], "status": rec["status"],
        "application_state_equal_before_and_after": before == after,
        "initcode_sha256": sha256(bytes.fromhex(data)).hexdigest(),
    }


def link(template, references, addresses):
    chars = list(template)
    for source, libraries in references.items():
        for name, locations in libraries.items():
            address = addresses[(source, name)]
            for location in locations:
                offset, length = location["start"] * 2, location["length"] * 2
                require(length == 40, "unexpected link width")
                chars[offset:offset + length] = address
    return "".join(chars)


def verify_terminal(replay, pin, txid):
    chain = replay.ledger
    require(state_head(chain) == pin, "terminal native state root changed")
    receipt = chain.state["compute"]["receipts"][txid]
    expected = keccak(text="InvalidParameters()")[:4].hex()
    require(receipt["status"] == "reverted" and receipt["evm"]["output"] == expected,
            f"expected constructor policy refusal, encountered {receipt['evm']}")
    return receipt


def run(output, compiled):
    contract_outputs = json.loads(compiled.read_bytes())["contracts"]
    genesis, fixture, reviewer, evidence = material()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    admit(fixture, reviewer, evidence)
    NativeChainId = int(fixture.ledger.chain_id[:16], 16)
    require(NativeChainId not in (1, 11155111, 1337, 31337), "not an independent native chain")
    roles = {name: evm.native_address(fixture.ledger.state["accounts"][actor]["compute_id"])
             for name, actor in {"governor": "sponsor-1", "recipient30": "sponsor-2", "recipient10": "sponsor-3"}.items()}
    rows, addresses = [], {}

    def deploy(coordinate):
        if coordinate in addresses:
            return addresses[coordinate]
        source, name = coordinate
        bytecode = contract_outputs[source][name]["evm"]["bytecode"]
        refs = bytecode["linkReferences"]
        for parent, children in sorted(refs.items()):
            for child in sorted(children):
                deploy((parent, child))
        row = creation(fixture, link(bytecode["object"], refs, addresses))
        rows.append({"contract": name, **row})
        require(row["status"] == "committed", f"dependency creation refused: {name}")
        addresses[coordinate] = row["receipt"]["address"]
        return addresses[coordinate]

    mock = deploy(MOCK)
    bytecode = contract_outputs[CONTRACT[0]][CONTRACT[1]]["evm"]["bytecode"]
    refs = bytecode["linkReferences"]
    for parent, libraries in sorted(refs.items()):
        for name in sorted(libraries):
            deploy((parent, name))
    zero = "0x" + "0" * 40
    payload = encode(
        ["address", "string", "address[2]", "bytes32[4]", "bytes32[2]", "address[2]", "address"],
        ["0x" + mock, "ipfs://", [zero, zero], [bytes(32)] * 4, [bytes(32)] * 2,
         ["0x" + roles["recipient30"], "0x" + roles["recipient10"]], "0x" + roles["governor"]],
    )
    data = link(bytecode["object"], refs, addresses) + payload.hex()
    refused = creation(fixture, data)
    rows.append({"contract": "AGIJobManager", **refused})
    pin = state_head(fixture.ledger)
    require(refused["application_state_equal_before_and_after"], "refused deployment changed application state")
    require(sdk.native_supply(fixture.ledger)["total"] == sdk.native_supply(StandardNativeLedger(genesis, fixture.ledger.crypto))["total"],
            "native supply changed")
    wallet.write_json(output / "genesis.json", genesis)
    wallet.write_json(output / "head.json", pin)
    for index, seal in enumerate(fixture.seals, 1):
        wallet.write_json(output / "seals" / f"{index:08d}.json", seal)
    receipt = verify_terminal(fixture, pin, refused["transaction"])
    wallet.write_json(output / "results.json", {"head": pin, "evm_chain_id_decimal": str(NativeChainId),
                     "transactions": rows, "terminal_receipt": receipt, "unchanged_portability": "FAIL",
                     "application_jobs_executed": 0, "public_bundle_bytes": sum(path.stat().st_size
                        for path in output.rglob("*") if path.is_file())})
    print(json.dumps({"head": pin, "transaction": refused["transaction"], "outcome": receipt["evm"],
                      "native_fee": receipt["fee"]}, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    produce = commands.add_parser("execute")
    produce.add_argument("output", type=Path)
    produce.add_argument("compiled", type=Path)
    verify = commands.add_parser("restore")
    verify.add_argument("public", type=Path)
    verify.add_argument("pin", type=Path)
    verify.add_argument("txid")
    args = parser.parse_args()
    if args.mode == "execute":
        require(subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() == SOURCE,
                "native worktree is not the pinned release candidate")
        run(args.output, args.compiled)
    else:
        pin = wallet.read_json(args.pin)
        genesis = wallet.read_json(args.public / "genesis.json")
        start = time.monotonic()
        with closing(NativeHistory(genesis, pin["chain_id"], seal_reader(args.public / "seals"),
                                   retain_blocks=False)) as replay:
            replay.advance(pin["height"], pin["block_id"])
            receipt = verify_terminal(replay, pin, args.txid)
        print(json.dumps({"verified": True, "head": pin, "terminal_receipt": receipt,
                          "wall_seconds": time.monotonic() - start,
                          "reader_max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
                         sort_keys=True))


if __name__ == "__main__":
    main()
