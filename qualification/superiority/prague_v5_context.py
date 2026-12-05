"""Check one governed Prague V5 transaction against pinned Geth forks."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import re
from subprocess import run

from cryptogenesis import evolution_constitution, evolution_registry as registry, ledger, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.superiority.prague_geth import digest as file_digest
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import (
    batch_campaign, evm, native_sdk, omega_campaign, prague, prague_resource_execution, prague_resources,
    prague_state_execution, prague_state_intent, prague_temporal_execution, prague_temporal_intent,
)
from sovereign_compute.native_campaign import AS_OF


GETH_EVM = "80059f4a313234c29efdf86b3eacb3b8abf20c432cb50a1d867f8e0f37f29ed8"
GETH_PARAMS = "bb079ff1c63e02a1cb25a3061b4553de12e5c4bc052c493a07379a78bfbdef17"
GETH_ADDRESS = "0x7e5f4552091a69125d5dfcb7b8c2659029395bdf"
ZERO_ADDRESS = "0x" + "00" * 20
OTHER_BENEFICIARY = "0x" + "ab" * 20
OWNER = "sponsor-0"
EXECUTION_GAS = 300_000
EMPTY_LEGACY_INTRINSIC_GAS = 21_000
NORMAL_GAS = 111_886
TIMESTAMP = AS_OF + 86_401

# Store NUMBER, TIMESTAMP and CHAINID. Copy 42 through transient storage into slot
# three. Copy 107 with MCOPY into slot four, a LOG1 with topic 153 and return data.
# Read and discard the zero-address balance to detect a cold COINBASE access.
RUNTIME = ("435f554260015546600255602a5f5d5f5c600355606b5f5260205f60205e602051600455"
           "5f3150609960206020a160206020f3")


def write_json(path, value):
    path.write_bytes(canonical(value) + b"\n")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def admission(fixture, reviewer, source, evidence, profile, specification):
    chain = fixture.ledger
    terms = {"component": "evm", "successor": registry.descriptor(
                 profile, source, prague.dependencies(), specification, evidence),
             "constitution": evolution_constitution.pin(),
             "previous": digest("evolution-capability-v1", registry.active(chain._state, "evm")),
             "parent": chain.tip, "state_root": chain.state_commitment(), "height": chain.height + 1}
    body = chain.transaction(registry.KIND, "governance", terms, valid_for=1)
    approvals = {name: wallet.sign_message(chain.crypto, fixture.keys[name], ledger.tx_message(body))
                 for name in sorted(chain._state["governors"])[:chain.quorum]}
    proof = wallet.sign_message(chain.crypto, reviewer, ledger.proof_message(body))
    timestamp = AS_OF if chain.requires_certified_time else None
    fixture.include(ledger.envelope(body, approvals=approvals, proof=proof), timestamp=timestamp)


def native_transaction(fixture, action, fields, timestamp):
    chain = fixture.ledger
    terms = native_sdk.proposal(chain, OWNER, action, fields)["payload"]
    body = chain.transaction("compute", OWNER, terms, valid_for=1)
    authorization = wallet.sign_message(chain.crypto, fixture.keys[OWNER], ledger.tx_message(body))
    envelope = ledger.envelope(body, authorization)
    fixture.include(envelope, timestamp=timestamp)
    identifier = transaction_id(envelope)
    return identifier, fixture.ledger._state["compute"]["receipts"][identifier]


def governed_fixture(source, runtime, scenario):
    crypto = StandardCrypto()
    _, seats, keys, genesis = batch_campaign.material(crypto)
    omega_campaign.policies(genesis)
    genesis["accounts"][OWNER]["balance"] += 4_000_000
    genesis["certified_time"] = {"anchor": AS_OF, "max_clock_error": 2, "max_staleness": 20}
    evidence = digest("prague-v5-context-example", runtime)
    reviewers = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in registry.BASE}
    genesis[registry.FIELD] = {
        "constitution": evolution_constitution.pin(),
        "active": {name: registry.descriptor(profile, source, evidence, evidence, evidence)
                   for name, profile in registry.BASE.items()},
        "reviewers": {name: ledger.make_policy(keys.values()) for name, keys in reviewers.items()},
    }
    # Geth 1.17.11's command-line flag accepts a signed 64-bit chain ID.
    for suffix in range(64):
        genesis["name"] = f"Disposable Prague V5 {scenario} comparator {suffix}"
        initial = StandardNativeLedger(genesis, crypto)
        chain_id = int(initial.chain_id[:16], 16)
        if 1 <= chain_id < (1 << 63):
            break
    else:
        raise ValueError("could not generate a fixture chain ID supported by this Geth CLI")
    fixture = SealingFixture(initial, seats, keys)
    for implementation, specification in (
        (evm.PROFILE, evm.specification()),
        (prague.PROFILE, prague.specification()),
        (prague_resources.PROFILE, prague_resource_execution.specification()),
        (prague_temporal_intent.PROFILE, prague_temporal_execution.specification()),
        (prague_state_intent.PROFILE, prague_state_execution.specification()),
    ):
        admission(fixture, reviewers["evm"], source, evidence, implementation, specification)
    return fixture, chain_id, genesis


def deploy(fixture, runtime):
    size = len(runtime) // 2
    require(1 <= size <= 255, "comparison fixture runtime must fit a one-byte constructor length")
    creation = f"60{size:02x}600a5f3960{size:02x}5ff3{runtime}"
    deploy_id, deployment = native_transaction(
        fixture, "evm_create", {"data": creation, "gas": EXECUTION_GAS, "value": 0}, AS_OF + 1,
    )
    require(deployment["status"] == "committed", "native V5 deployment failed")
    return deploy_id, deployment["evm"]["address"]


def archive_and_replay(fixture, genesis, output):
    head = state_head(fixture.ledger)
    seals = output / "seals"
    seals.mkdir()
    write_json(output / "genesis.json", genesis)
    write_json(output / "head.json", head)
    for height, seal in enumerate(fixture.seals, 1):
        write_json(seals / f"{height:08d}.json", seal)
    with closing(NativeHistory(genesis, head["chain_id"], seal_reader(seals), retain_blocks=False)) as history:
        replay, _ = history.advance(head["height"], head["block_id"])
        require(state_head(replay) == head, "keyless fixture replay differs from retained checkpoint")
    return head


def native_fixture(source, output):
    fixture, chain_id, genesis = governed_fixture(source, RUNTIME, "context")
    deploy_id, target = deploy(fixture, RUNTIME)
    opening_nonce = fixture.ledger._state["accounts"][OWNER]["nonce"]
    call_id, receipt = native_transaction(
        fixture, "evm_call", {"to": target, "data": "", "code": evm.code_commitment(RUNTIME),
                              "gas": EXECUTION_GAS, "value": 0}, TIMESTAMP,
    )
    terminal = fixture.ledger
    head = archive_and_replay(fixture, genesis, output)
    record = terminal._state["compute"]["evm"][target]
    body = fixture.seals[-1]["native_block"]["body"]
    return {"profile": terminal.compute_config()["evm"], "head": head, "chain_id": chain_id, "target": target,
            "height": body["height"], "slot": body["slot"], "timestamp": body["timestamp"],
            "previous_timestamp": fixture.seals[-2]["native_block"]["body"]["timestamp"],
            "deployment_id": deploy_id, "transaction_id": call_id, "receipt": receipt,
            "actor_nonce_delta": terminal._state["accounts"][OWNER]["nonce"] - opening_nonce,
            "storage": {str(index): int(record["storage"].get(f"{index:064x}", "0"), 16) for index in range(5)},
            "storage_words": len(record["storage"]), "contract_nonce": record["nonce"],
            "contract_balance": record["balance"], "keyless_replay": True}


def official_contracts(params):
    require(file_digest(params) == GETH_PARAMS, "Geth protocol-parameter source digest differs")
    source = params.read_text(encoding="utf-8")
    deployment = {}
    for contract in ("BeaconRoots", "HistoryStorage", "WithdrawalQueue", "ConsolidationQueue"):
        address = re.search(rf'{contract}Address\s*=\s*common\.HexToAddress\("(0x[0-9a-fA-F]{{40}})"\)', source)
        code = re.search(rf'{contract}Code\s*=\s*common\.FromHex\("([0-9a-f]+)"\)', source)
        require(address is not None and code is not None, f"missing system contract {contract}")
        deployment[address[1].lower()] = {"balance": "0x0", "nonce": "0x1", "code": "0x" + code[1]}
    return deployment


def reference(root, executable, contracts, native, fork, *, timestamp, beneficiary, runtime=RUNTIME,
              prestate=None, tx_nonce=0):
    root.mkdir()
    target = "0x" + native["target"]
    if prestate is None:
        prestate = {**contracts, target: {"balance": "0x0", "nonce": "0x1", "code": "0x" + runtime},
                    GETH_ADDRESS: {"balance": "0xde0b6b3a7640000"}}
    environment = {"currentCoinbase": beneficiary, "currentGasLimit": hex(prague_resources.MAX_CREATE_GAS),
                   "currentNumber": hex(native["height"]), "currentTimestamp": hex(timestamp), "currentBaseFee": "0x0",
                   "currentRandom": "0x" + "00" * 32, "parentBeaconBlockRoot": "0x" + "00" * 32,
                   "parentBlobGasUsed": "0x0", "parentExcessBlobGas": "0x0", "withdrawals": []}
    # Published disposable fixture key (scalar 1). Geth signs locally. It has no funds outside this prestate.
    tx = {"secretKey": "0x" + f"{1:064x}", "nonce": hex(tx_nonce), "gas": hex(EXECUTION_GAS + EMPTY_LEGACY_INTRINSIC_GAS),
          "gasPrice": "0x0", "to": target, "value": "0x0", "input": "0x", "r": "0x0", "s": "0x0", "v": "0x0"}
    for name, value in (("alloc", prestate), ("env", environment), ("txs", [tx])):
        write_json(root / ("input-" + name + ".json"), value)
    command = [str(executable), "t8n", "--state.fork", fork, "--state.chainid", str(native["chain_id"]),
               "--state.reward=-1", "--input.alloc", "input-alloc.json", "--input.env", "input-env.json",
               "--input.txs", "input-txs.json", "--trace", "--trace.returndata"]
    processes = run(command, cwd=root, capture_output=True, timeout=20, text=True)
    (root / "geth.log").write_text(processes.stdout + processes.stderr, encoding="utf-8")
    require(processes.returncode == 0, f"Geth {fork} failed. See {root / 'geth.log'}")
    result = json.loads((root / "result.json").read_bytes())
    require(len(result["receipts"]) == 1 and not result.get("rejected"), "reference transaction was rejected")
    receipt = result["receipts"][0]
    allocation = json.loads((root / "alloc.json").read_bytes())
    account = allocation[target]
    trace, = root.glob("trace-*.jsonl")
    steps = [json.loads(line) for line in trace.read_text(encoding="utf-8").splitlines()]
    terminal = steps[-1]
    message_gas = int(receipt["gasUsed"], 16) - EMPTY_LEGACY_INTRINSIC_GAS
    return {"fork": fork, "timestamp": timestamp, "beneficiary": beneficiary, "status": int(receipt["status"], 16),
            "receipt_gas": int(receipt["gasUsed"], 16), "message_gas": message_gas,
            "trace_gas": int(terminal["gasUsed"], 16), "output": terminal["output"],
            "opcodes": [step["opName"] for step in steps if "opName" in step],
            "logs": [{"address": entry["address"][2:], "data": entry["data"][2:],
                      "topics": [topic[2:] for topic in entry["topics"]]} for entry in receipt["logs"]],
            "storage": {str(int(slot, 16)): int(value, 16) for slot, value in account.get("storage", {}).items()},
            "actor_nonce": int(allocation[GETH_ADDRESS]["nonce"], 16),
            "contract_nonce": int(account.get("nonce", "0x0"), 16), "contract_balance": int(account["balance"], 16)}


def campaign(executable, params, source, output):
    require(re.fullmatch(r"[0-9a-f]{40}", source) is not None, "supply the exact candidate source revision")
    require(file_digest(executable) == GETH_EVM, "Geth binary digest differs")
    contracts = official_contracts(params)
    output.mkdir()
    native = native_fixture(source, output)
    prague_ref, bpo2_ref = (reference(output / fork, executable, contracts, native, fork,
                                     timestamp=TIMESTAMP, beneficiary=ZERO_ADDRESS) for fork in ("Prague", "BPO2"))
    old_time = reference(output / "BPO2-old-time", executable, contracts, native, "BPO2",
                         timestamp=AS_OF + 1, beneficiary=ZERO_ADDRESS)
    cold = reference(output / "BPO2-cold-zero", executable, contracts, native, "BPO2",
                     timestamp=TIMESTAMP, beneficiary=OTHER_BENEFICIARY)
    expected = {"0": native["height"], "1": TIMESTAMP, "2": native["chain_id"], "3": 42, "4": 107}
    receipt = native["receipt"]
    evm_receipt = receipt["evm"]
    expected_output = f"{107:064x}"
    expected_log = [{"address": native["target"], "topics": [f"{153:064x}"], "data": expected_output}]
    checks = {
        "native_environment_and_effects": (
            native["profile"] == prague_state_intent.PROFILE and native["timestamp"] == TIMESTAMP
            and native["slot"] == 86_401 and TIMESTAMP - native["previous_timestamp"] == 86_400
            and native["actor_nonce_delta"] == 1 and native["keyless_replay"]
            and native["contract_nonce"] == 1 and native["contract_balance"] == 0
            and native["storage_words"] == 5 and native["storage"] == expected
            and receipt["status"] == "committed" and evm_receipt["logs"] == expected_log
            and evm_receipt["output"] == expected_output and evm_receipt["gas_used"] == NORMAL_GAS
            and receipt["evm_meter"]["charged_gas"] == NORMAL_GAS),
        "geth_prague_and_bpo2_match": all(
            row["status"] == 1 and row["storage"] == expected
            and row["contract_nonce"] == 1 and row["contract_balance"] == 0
            and row["logs"] == expected_log and row["output"] == expected_output
            and row["message_gas"] == row["trace_gas"] == NORMAL_GAS for row in (prague_ref, bpo2_ref)),
        "different_timestamp_is_detected": (old_time["storage"] == {**expected, "1": AS_OF + 1}
                                           and old_time["logs"] == expected_log and old_time["message_gas"] == NORMAL_GAS),
        "cold_address_is_detected": (cold["storage"] == expected and cold["logs"] == expected_log
                                    and cold["message_gas"] == cold["trace_gas"] == NORMAL_GAS + 2500),
    }
    result = {"schema": "sovereign.prague-v5-geth-context.v1", "candidate_source": source,
              "module_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
              "geth_evm_sha256": GETH_EVM, "geth_protocol_params_sha256": GETH_PARAMS,
              "runtime": RUNTIME, "native": native, "references": [prague_ref, bpo2_ref],
              "controls": {"older_timestamp": old_time, "cold_zero_address": cold}, "checks": checks,
              "all_matched": all(checks.values())}
    write_json(output / "result.json", result)
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--geth-evm", type=Path, required=True)
    parser.add_argument("--geth-protocol-params", type=Path, required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = campaign(args.geth_evm.resolve(), args.geth_protocol_params.resolve(), args.source, args.output.resolve())
    print(json.dumps(result["checks"], indent=2, sort_keys=True))
    return 0 if result["all_matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
