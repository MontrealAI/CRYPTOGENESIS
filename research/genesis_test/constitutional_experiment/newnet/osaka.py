"""Fresh TEST only. Bind the unchanged RC9 Osaka adapter at the origin.

This is an initial choice of execution engine for a different experimental
network. It never represents a vote or transition on an existing ledger.
"""
from cryptogenesis import evolution_registry
from cryptogenesis.codec import digest
from cryptogenesis.ledger import PQ_ONLY_LAUNCH_PROFILE, SUSTAINED_ROUND_PROFILE
from sovereign_compute import evm, forks, native, native_sdk

from .program import _receipt, _require, _supply, compute_config


SOURCE = "d7fff46df42c710583a2a89cd70e12de75cf0b7a"
SCHEMA = "sovereign.constitutional-test.fresh.v1"
DEPENDENCIES = ("a89d1c5e619c8ea289c7b930df32b2c312458de16e6115b8508f53696c1ee8af1fbb7cf6af678e68408bdc5a26a3f020:"
                "d75463b610702f6a104d4b4d70207e66caa385ecc82f73a1ecf892718cc0bcd80f6fb4c00d5e0e7429c4a3e23b16beac")
SPECIFICATION = ("df91c7104d9c5e1cb22e1943fd0f691f2ef3d81eb7986b1e64f4cc16f0fe8904d1d4cf0ec07f4dc4f0367e8dcc817b47:"
                 "78ccaeaf2aca97ce509a84cc6a386bedff3dbbbd84ad02a96f0b19825c8d37c99d12218b51d73441abeb8e86be644268")


def descriptor():
    evidence = digest("fresh-test-execution-inputs-v1", {
        "wheel_sha256": "785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa",
        "source": SOURCE, "schema": SCHEMA, "engine": "ethereum-execution==2.20.0",
        "dependencies": DEPENDENCIES, "specification": SPECIFICATION})
    result = evolution_registry.descriptor(forks.OSAKA, SOURCE, DEPENDENCIES, SPECIFICATION, evidence)
    _require(forks.matches(result), "Osaka adapter or dependency commitments differ from RC9")
    return result


def check_genesis(genesis):
    _require(genesis.get("constitutional_test", {}).get("schema") == SCHEMA
             and "financial_authority" not in genesis and "test_federation" not in genesis
             and genesis.get("launch_profile") == PQ_ONLY_LAUNCH_PROFILE
             and genesis.get("round_protocol") == SUSTAINED_ROUND_PROFILE
             and genesis.get("native_asset") == {"symbol": "TEST", "decimals": 9}
             and genesis.get("native_compute") == compute_config()
             and genesis.get("evolution_registry", {}).get("active", {}).get("evm") == descriptor(),
             "expected exact isolated TEST enrollment with a pinned Osaka runtime")


def _register(owner):
    """A TEST word register. Only its native deployer can write. No deposits."""
    # Branch to REVERT on value, malformed input or unauthorized writes.
    # Empty calldata reads slot 0. A 32-byte calldata word writes it.
    fail = "5b5f5ffd"                # JUMPDEST PUSH0 PUSH0 REVERT
    read = "5b5f545f5260205ff3"      # SLOAD(0) -> memory[0] -> RETURN(0,32)
    store = "5f355f55"               # SSTORE(0, CALLDATALOAD(0))
    checks = ("3460XX57"             # CALLVALUE
              "361560YY57"           # ISZERO(CALLDATASIZE)
              "366020141560XX57"     # CALLDATASIZE != 32
              "3373" + owner + "141560XX57")  # CALLER != enrolled address
    offset = len(checks + store) // 2
    checks = checks.replace("YY", f"{offset:02x}").replace("XX", f"{offset + len(read)//2:02x}")
    runtime = checks + store + read + fail
    size = len(runtime) // 2
    init = f"60{size:02x}600a5f3960{size:02x}5ff3" + runtime
    return init, runtime


def journey(ledger, actor, submit):
    """Deploy, write, prove and read one contract using two PQ native transactions."""
    check_genesis(ledger.genesis)
    _require(ledger.compute_config().get("evm") == forks.OSAKA, "Osaka is not active")
    starter = ledger.state
    owner = evm.native_address(starter["accounts"][actor]["compute_id"])
    init, runtime = _register(owner)
    _require(all(record["code"] != runtime for record in starter["compute"].get("evm", {}).values()),
             "reconcile existing register before attempting another deployment")
    supply = _supply(ledger)
    _require(supply == 10**18, "incorrect TEST atom supply")

    def execute(action, data):
        inputs = {"value": 0, "gas": 100_000, "runtime": forks.OSAKA, **data}
        body = ledger.transaction("compute", actor, {"action": action, "input": inputs}, valid_for=1)
        preview = native_sdk.simulate(ledger, body)["execution"]
        _require(preview["status"] == "committed" and preview["evm"]["outcome"] == "success",
                 "Osaka execution preview declined the requested action")
        height = ledger.height + 1
        result = submit(body)
        receipt = _receipt(ledger, body, result, preview, height)
        _require(_supply(ledger) == supply, "TEST supply changed")
        return receipt

    deployment = execute("evm_create", {"data": init})
    address = deployment["evm"]["address"]
    code = evm.code_commitment(runtime)
    _require(ledger.state["compute"]["evm"][address]["code"] == runtime, "deployed code differs")
    word = f"{888:064x}"
    invocation = execute("evm_call", {"to": address, "code": code, "data": word})
    _require(invocation["evm"]["address"] == address and invocation["evm"]["output"] == word,
             "unexpected output from certified call")
    root = ledger.state_commitment()
    proof = native_sdk.record_proof(ledger, "evm", address)
    row = native_sdk.verify_record_proof(proof, root, "evm", address)
    _require(row["code"] == runtime and row["balance"] == 0 and row["storage"] == {"0" * 64: word},
             "authenticated EVM account differs from expected runtime or state")
    query = forks.query(ledger, actor, address, code, "")
    malformed = forks.query(ledger, actor, address, code, "01")
    _require(query["outcome"] == "success" and query["output"] == word
             and malformed["outcome"] == "reverted" and ledger.state_commitment() == root,
             "static reads or rollback did not match the certified storage proof")
    native.validate_snapshot(ledger, ledger.state, ledger.height)
    evolution_registry.validate_snapshot(ledger.genesis, ledger.state, ledger.height)
    return {"runtime": forks.OSAKA, "address": address, "code": code, "value": int(word, 16),
            "receipts": [deployment, invocation], "fees_atoms": deployment["fee"] + invocation["fee"],
            "state_root": root, "malformed_static_call": malformed["outcome"]}
