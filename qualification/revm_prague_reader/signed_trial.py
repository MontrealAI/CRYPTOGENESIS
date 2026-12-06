"""Certify scoped OpenZeppelin proxy execution and independently replay the seals."""

from argparse import ArgumentParser
from contextlib import closing, nullcontext
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
from time import perf_counter_ns
from unittest.mock import patch

from cryptogenesis import evolution_constitution, ledger, sdk, wallet
from cryptogenesis import evolution_registry as registry
from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.prague_live_launcher import operator_launcher
from qualification.tokenogenesis.native_demo import KeylessCrypto
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import batch_campaign, evm, native_sdk, omega_campaign, prague
from sovereign_compute import prague_resource_execution, prague_resources, prague_state_execution
from sovereign_compute import prague_state_intent, prague_temporal_execution, prague_temporal_intent
from sovereign_compute.native_campaign import AS_OF

from .qualification_broker import worker_session


IMPLEMENTATION_SLOT = "360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"
OWNER = "sponsor-0"
OTHER = "sponsor-1"
COVERAGE = {
    "uups": "@openzeppelin/contracts/proxy/utils/UUPSUpgradeable.sol",
    "proxy": "@openzeppelin/contracts/proxy/ERC1967/ERC1967Proxy.sol",
    "storage": "@openzeppelin/contracts/proxy/ERC1967/ERC1967Utils.sol",
    "initializer": "@openzeppelin/contracts/proxy/utils/Initializable.sol",
    "owner": "@openzeppelin/contracts-upgradeable/access/OwnableUpgradeable.sol",
}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _pinned_json(path, expected_digest, description):
    raw = read_bounded(path, 2 * 1024 * 1024)
    _require(sha256(raw).hexdigest() == expected_digest, f"{description} differs from its independently selected SHA-256")
    return loads(raw)


def _selector(signature):
    from ethereum.crypto.hash import keccak256

    return keccak256(signature.encode("ascii"))[:4].hex()


def _word(value):
    return f"{value:064x}"


def _address_data(address, data):
    length = len(data) // 2
    return address.zfill(64) + _word(64) + _word(length) + data + ("00" * (-length % 32))


def _upgrade(address, internal=""):
    return _selector("upgradeToAndCall(address,bytes)") + _address_data(address, internal)


def _checked_compilation(path, inventory_path, expected_digest):
    artifact = _pinned_json(path, expected_digest, "compiled OpenZeppelin workload")
    _require(artifact["schema"] == "sovereign-uups-qualification-compilation.v1" and artifact["fork"] == "prague",
             "compiler qualification profile differs")
    with gzip.open(inventory_path, "rt", encoding="utf-8") as source:
        inventory = json.load(source)
    accepted = {}
    for entry in inventory["packages"]:
        pin = entry["pin"]
        if pin["version"] == "5.6.1":
            for name, record in entry["shipped_solidity"].items():
                if record["source_relation"] == "EXACT":
                    accepted[f"@openzeppelin/{pin['family']}/{name}"] = record["sha256"]
    _require(bool(artifact["sources"]) and all(accepted.get(name) == expected for name, expected in artifact["sources"].items()),
             "compiled OpenZeppelin imports differ from the previously verified npm and Git bytes")
    _require(set(COVERAGE.values()) <= artifact["sources"].keys(), "compiled workload omitted a required source")
    return artifact


def _network(source, backend, *, evidence_domain="revm-signed-openzeppelin-qualification-v1"):
    _, seats, keys, genesis = batch_campaign.material(backend)
    omega_campaign.policies(genesis)
    genesis["native_asset"] = {"symbol": "TEST", "decimals": 2}
    genesis["accounts"][OWNER]["balance"] += 60_000_000
    genesis["accounts"][OTHER]["balance"] += 60_000_000
    genesis["certified_time"] = {"anchor": AS_OF, "max_clock_error": 2, "max_staleness": 20}
    evidence = digest(evidence_domain, source)
    reviewers = {component: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for component in registry.BASE}
    genesis[registry.FIELD] = {
        "constitution": evolution_constitution.pin(),
        "active": {component: registry.descriptor(profile, source, evidence, evidence, evidence)
                   for component, profile in registry.BASE.items()},
        "reviewers": {component: ledger.make_policy(pair.values()) for component, pair in reviewers.items()},
    }
    fixture = SealingFixture(StandardNativeLedger(genesis, backend), seats, keys)
    for implementation, specification in (
        (evm.PROFILE, evm.specification()), (prague.PROFILE, prague.specification()),
        (prague_resources.PROFILE, prague_resource_execution.specification()),
        (prague_temporal_intent.PROFILE, prague_temporal_execution.specification()),
        (prague_state_intent.PROFILE, prague_state_execution.specification()),
    ):
        chain = fixture.ledger
        prior = registry.active(chain.state, "evm")
        candidate = registry.descriptor(implementation, source, prague.dependencies(), specification, evidence)
        tx = chain.transaction(registry.KIND, "governance", {
            "component": "evm", "previous": digest("evolution-capability-v1", prior), "successor": candidate,
            "parent": chain.tip, "state_root": chain.state_commitment(), "height": chain.height + 1,
            "constitution": evolution_constitution.pin(),
        }, valid_for=1)
        approvals = {name: wallet.sign_message(backend, keys[name], ledger.tx_message(tx))
                     for name in sorted(genesis["governors"])[:chain.quorum]}
        proof = wallet.sign_message(backend, reviewers["evm"], ledger.proof_message(tx))
        timestamp = AS_OF + 1 if implementation == prague_state_intent.PROFILE else None
        fixture.include(ledger.envelope(tx, approvals=approvals, proof=proof), timestamp=timestamp)
    return fixture, genesis


def _packet(chain, keys, actor, action, parameters, *, signing_actor=None):
    proposal = native_sdk.proposal(chain, actor, action, parameters)
    tx = chain.transaction("compute", actor, proposal["payload"], valid_for=1)
    return ledger.envelope(tx, wallet.sign_message(chain.crypto, keys[signing_actor or actor], ledger.tx_message(tx)))


def _workload(fixture, artifact, counters):
    history, reads = [], []
    owner = evm.native_address(fixture.ledger.state["accounts"][OWNER]["compute_id"])
    stranger = evm.native_address(fixture.ledger.state["accounts"][OTHER]["compute_id"])

    def include(label, action, parameters, *, actor=OWNER, failure=None):
        chain = fixture.ledger
        packet = _packet(chain, fixture.keys, actor, action, parameters)
        next_time = chain.state["certified_time"]["timestamp"] + 1
        fixture.include(packet, timestamp=next_time)
        txid = transaction_id(packet)
        result = fixture.ledger.state["compute"]["receipts"][txid]
        evm_result = result["evm"]
        expected = "reverted" if failure is not None else "success"
        _require(evm_result["outcome"] == expected, f"{label} produced an unexpected certified outcome")
        if failure is not None:
            _require(evm_result["output"].startswith(failure) and not evm_result["logs"],
                     f"{label} did not retain the expected refusal and empty log set")
        history.append({"label": label, "actor": actor, "height": fixture.ledger.height,
                        "transaction": txid, "receipt": result})
        return evm_result

    def create(label, data, failure=None):
        return include(label, "evm_create", {"gas": 3_000_000, "value": 0, "data": data}, failure=failure)

    def call_params(address, data):
        code = fixture.ledger.state["compute"]["evm"][address]["code"]
        return {"to": address, "code": evm.code_commitment(code), "gas": 500_000, "value": 0, "data": data}

    def call(label, address, data, **kwargs):
        return include(label, "evm_call", call_params(address, data), **kwargs)

    def inspect(label, address, signature, expected):
        args = call_params(address, _selector(signature))
        result = prague_state_execution.query(fixture.ledger, OWNER, address, args["code"], args["data"])
        _require(result["outcome"] == "success" and int(result["output"], 16) == expected,
                 f"{label} differs from the expected OpenZeppelin state")
        reads.append({"label": label, "height": fixture.ledger.height, "address": address,
                      "function": signature, "expected": str(expected), "receipt": result})

    v1 = create("deploy-v1", artifact["artifacts"]["GovernedCounter"]["creation"])["address"]
    v2 = create("deploy-v2", artifact["artifacts"]["GovernedCounterV2"]["creation"])["address"]
    initial = _selector("initialize(address,uint256)") + owner.zfill(64) + _word(41)
    proxy = create("deploy-and-initialize-proxy", artifact["artifacts"]["ERC1967Proxy"]["creation"]
                   + _address_data(v1, initial))["address"]
    inspect("initial-count", proxy, "count()", 41)
    inspect("initial-owner", proxy, "owner()", int(owner, 16))
    inspect("initial-revision", proxy, "revision()", 1)
    inspect("interface-version", proxy, "UPGRADE_INTERFACE_VERSION()", int(_word(32) + _word(5) + "352e302e30" + "00" * 27, 16))

    # A syntactically valid transaction signed by the wrong native principal
    # must fail before the execution broker sees any request.
    chain = fixture.ledger
    attempted = _packet(chain, fixture.keys, OWNER, "evm_call", call_params(proxy, _selector("increment()")),
                        signing_actor=OTHER)
    number = counters["calls"]
    try:
        chain.prepare_block([attempted], timestamp=chain.state["certified_time"]["timestamp"] + 1)
    except ledger.LedgerError as error:
        _require(str(error) == "invalid cryptographic signature",
                 f"unexpected native authorization refusal: {error}")
        _require(number == counters["calls"], "invalid native authorization reached REVM")
    else:
        raise ValueError("incorrect dual-PQ actor signature was accepted")

    unauthorized = _selector("OwnableUnauthorizedAccount(address)") + stranger.zfill(64)
    call("reject-unauthorized-increment", proxy, _selector("increment()"), actor=OTHER, failure=unauthorized)
    call("reject-unauthorized-upgrade", proxy, _upgrade(v2), actor=OTHER, failure=unauthorized)
    call("authorized-increment", proxy, _selector("increment()"))
    inspect("before-upgrade-count", proxy, "count()", 42)
    upgraded = call("upgrade-and-call", proxy, _upgrade(v2, _selector("increment()")))
    from ethereum.crypto.hash import keccak256

    topic = keccak256(b"Upgraded(address)").hex()
    _require({"address": proxy, "topics": [topic, v2.zfill(64)], "data": ""} in upgraded["logs"],
             "OpenZeppelin Upgraded event did not identify the certified implementation")
    call("reject-second-initialization", proxy, initial, failure=_selector("InvalidInitialization()"))
    call("reject-direct-implementation-upgrade", v1, _upgrade(v2), failure=_selector("UUPSUnauthorizedCallContext()"))
    call("increment-through-v2", proxy, _selector("increment()"))
    create("refused-creation", "5f5ffd", failure="")
    inspect("retained-owner", proxy, "owner()", int(owner, 16))
    inspect("retained-count-after-upgrade", proxy, "count()", 44)
    inspect("selected-revision", proxy, "revision()", 2)
    record = fixture.ledger.state["compute"]["evm"][proxy]
    _require(record["storage"].get(IMPLEMENTATION_SLOT) == v2.zfill(64),
             "proxy implementation slot does not commit to V2")
    return history, reads, {"proxy": proxy, "v1": v1, "v2": v2, "count": 44, "native_owner": owner,
                            "implementation_slot": IMPLEMENTATION_SLOT}


def produce(args):
    _require(re.fullmatch(r"[0-9a-f]{40}", args.source), "supply the exact canonical source commit")
    artifact = _checked_compilation(args.compile, args.inventory, args.compilation_sha256)
    backend = StandardCrypto(memory_library=args.libcrypto)
    fixture, genesis = _network(args.source, backend)
    start_state = state_head(fixture.ledger)
    supply = sdk.native_supply(fixture.ledger)["total"]
    with worker_session(args.worker, args.worker_sha256) as counters:
        history, reads, contract = _workload(fixture, artifact, counters)
    terminal = state_head(fixture.ledger)
    _require(sdk.native_supply(fixture.ledger)["total"] == supply, "native test supply changed during signed execution")
    root = args.directory
    root.mkdir()
    (root / "seals").mkdir()
    wallet.write_json(root / "genesis.json", genesis)
    for height, sealed in enumerate(fixture.seals, 1):
        wallet.write_json(root / "seals" / f"{height:08d}.json", sealed)
    wallet.write_json(root / "checkpoint.json", terminal)
    report = {"schema": "sovereign-revm-openzeppelin-signed-v1", "source": args.source,
              "qualification_start": start_state, "terminal": terminal, "native_test_supply": str(supply),
              "compile_sha256": args.compilation_sha256, "native_authorization_refused_before_worker": True,
              "coverage": {"status": "adapted-native-execution", "upstream_test_cases_executed": 0,
                           "openzeppelin_version": "5.6.1", "executed_components": COVERAGE,
                           "governed_registrations": 5, "signed_lifecycle_cases": len(history),
                           "read_cases": len(reads)},
              "signed_effects": history, "queries": reads, "contract": contract, "revm": counters}
    wallet.write_json(root / "production.json", report)
    return {"terminal": terminal, "signed_effects": len(history), "queries": len(reads),
            "native_test_supply": str(supply), "worker_calls": counters["calls"]}


def _check_retained(chain, report):
    _require(state_head(chain) == report["terminal"], "replay differs from the exact terminal state")
    _require(str(sdk.native_supply(chain)["total"]) == report["native_test_supply"], "replay differs from TEST supply")
    state = chain.state["compute"]
    _require(all(state["receipts"][row["transaction"]] == row["receipt"] for row in report["signed_effects"]),
             "the replay differs on a signed application receipt")
    proxy = report["contract"]
    _require(state["evm"][proxy["proxy"]]["storage"].get(IMPLEMENTATION_SLOT) == proxy["v2"].zfill(64),
             "the replay differs on the authenticated ERC-1967 slot")


def _replay(args, report, mode):
    genesis = wallet.read_json(args.directory / "genesis.json")
    pin = report["terminal"]
    observed = {"calls": 0, "exchange_ns": 0}
    original = prague_state_execution._exchange

    def timed(request, account, slot):
        start = perf_counter_ns()
        result = original(request, account, slot)
        observed["exchange_ns"] += perf_counter_ns() - start
        observed["calls"] += 1
        return result

    chosen = worker_session(args.worker, args.worker_sha256) if mode == "revm" else patch.object(
        prague_state_execution, "_exchange", timed)
    supervisor = operator_launcher(1) if mode == "supervised" else nullcontext()
    start = perf_counter_ns()
    with supervisor, chosen as registered, closing(NativeHistory(
            genesis, pin["chain_id"], seal_reader(args.directory / "seals"), retain_blocks=False,
            backend=KeylessCrypto(memory_library=args.libcrypto))) as history:
        if mode == "supervised":
            launcher = prague_state_execution.Popen
            _require(launcher.supervisor is not None, "supervised EELS failed to start")
        history.advance(pin["height"], pin["block_id"])
        _check_retained(history.ledger, report)
        if mode == "supervised":
            _require(not launcher.reported_fallback, "supervised EELS fell back to stock")
    elapsed = perf_counter_ns() - start
    if mode == "revm":
        observed = {key: registered[key] for key in ("exchange_ns", "calls")}
    return {"elapsed_ns": elapsed, **observed}


def verify(args):
    report = _pinned_json(args.directory / "production.json", args.report_sha256, "producer report")
    expected = _pinned_json(args.directory / "checkpoint.json", args.checkpoint_sha256, "terminal checkpoint")
    _require(report["terminal"] == expected, "workload report and exact terminal pin differ")
    modes = args.modes
    _require(len(set(modes)) == len(modes), "each requested verification mode must be distinct")
    measurements = {mode: [] for mode in modes}
    for trial in range(args.repetitions):
        offset = trial % len(modes)
        for mode in modes[offset:] + modes[:offset]:
            measurements[mode].append(_replay(args, report, mode))
    return {"status": "VERIFIED", "terminal": expected, "matched_signed_effects": len(report["signed_effects"]),
            "replay_measurements": measurements, "native_test_supply": report["native_test_supply"]}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--worker", required=True, type=Path)
    parser.add_argument("--worker-sha256", required=True)
    parser.add_argument("--libcrypto", required=True)
    operation = parser.add_subparsers(dest="operation", required=True)
    maker = operation.add_parser("produce")
    maker.add_argument("--source", required=True)
    maker.add_argument("--compile", required=True, type=Path)
    maker.add_argument("--compilation-sha256", required=True)
    maker.add_argument("--inventory", required=True, type=Path)
    verifier = operation.add_parser("verify")
    verifier.add_argument("--checkpoint-sha256", required=True)
    verifier.add_argument("--report-sha256", required=True)
    verifier.add_argument("--modes", nargs="+", choices=["stock", "supervised", "revm"],
                          default=["stock", "supervised", "revm"])
    verifier.add_argument("--repetitions", type=int, choices=range(1, 6), default=1)
    for action in (maker, verifier):
        action.add_argument("directory", type=Path)
    args = parser.parse_args(argv)
    outcome = (produce if args.operation == "produce" else verify)(args)
    print(canonical(outcome).decode("ascii"))


if __name__ == "__main__":
    main()
