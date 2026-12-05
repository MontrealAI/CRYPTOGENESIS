"""Compare deadline rollback and single effect on governed V5 and signed Geth transitions."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re

from cryptogenesis import sdk
from qualification.superiority.prague_geth import digest as file_digest
from qualification.superiority.prague_v5_context import (
    EXECUTION_GAS, GETH_EVM, GETH_PARAMS, OWNER, ZERO_ADDRESS, archive_and_replay, deploy, governed_fixture,
    native_transaction, official_contracts, reference, require, write_json,
)
from sovereign_compute import evm, prague_state_intent
from sovereign_compute.native_campaign import AS_OF


DEPLOYED_AT = AS_OF + 1
DEADLINE = DEPLOYED_AT + 86_400
PREMATURE = 2
DUPLICATE = 3
TOPIC = 122
CASES = (
    ("before", -1, 0, PREMATURE, 23_179, 0),
    ("at", 0, 0, PREMATURE, 23_179, 0),
    ("after", 1, 1, 1, 23_172, 1),
    ("repeat", 2, 0, DUPLICATE, 2_132, 1),
)


def contract():
    # The duplicate path only reads slot zero. All other calls tentatively write
    # one and emit a log. A deadline failure must undo both tentative effects.
    prefix = ("5f5460{duplicate:02x}57"                      # SLOAD and jump if already settled
              "60015f55"                                    # SSTORE one at slot zero
              "60015f52"                                    # MSTORE one at offset zero
              f"60{TOPIC:02x}60205fa1"                       # LOG1 the tentative effect
              f"63{DEADLINE:08x}4211"                        # Compare TIMESTAMP > deadline
              "60{success:02x}57"                            # Jump to success only after deadline
              f"60{PREMATURE:02x}5f5260205ffd")              # REVERT with early reason
    duplicate = f"5b60{DUPLICATE:02x}5f5260205ffd"
    successful = "5b60205ff3"
    duplicate_offset = len(prefix.format(duplicate=0, success=0)) // 2
    success_offset = duplicate_offset + len(duplicate) // 2
    return prefix.format(duplicate=duplicate_offset, success=success_offset) + duplicate + successful


def native_cases(source, runtime, output):
    fixture, chain_id, genesis = governed_fixture(source, runtime, "deadline")
    deployment, target = deploy(fixture, runtime)
    inputs = {"to": target, "code": evm.code_commitment(runtime), "data": "", "gas": EXECUTION_GAS, "value": 0}
    opening = fixture.ledger
    rows = []
    for name, offset, *_ in CASES:
        before = fixture.ledger
        identifier, receipt = native_transaction(fixture, "evm_call", inputs, DEADLINE + offset)
        after = fixture.ledger
        old_accounts = before._state["accounts"]
        accounts = after._state["accounts"]
        record = after._state["compute"]["evm"][target]
        header = fixture.seals[-1]["native_block"]["body"]
        rows.append({"case": name, "height": header["height"], "slot": header["slot"], "timestamp": header["timestamp"],
                     "transaction_id": identifier, "receipt": receipt,
                     "actor_nonce_delta": accounts[OWNER]["nonce"] - old_accounts[OWNER]["nonce"],
                     "actor_charge": old_accounts[OWNER]["balance"] - accounts[OWNER]["balance"],
                     "collector_credit": accounts["collector"]["balance"] - old_accounts["collector"]["balance"],
                     "contract_balance": record["balance"], "contract_nonce": record["nonce"],
                     "storage_words": len(record["storage"]), "stored_word": int(record["storage"].get("0" * 64, "0"), 16)})
    final = fixture.ledger
    head = archive_and_replay(fixture, genesis, output)
    return {"profile": final.compute_config()["evm"], "head": head, "chain_id": chain_id, "target": target,
            "entrypoint": inputs, "deployment_id": deployment, "deployment_timestamp": DEPLOYED_AT,
            "deadline": DEADLINE, "supply_before": sdk.native_supply(opening)["total"],
            "supply_after": sdk.native_supply(final)["total"], "keyless_replay": True, "rows": rows}


def reference_cases(output, executable, contracts, native, runtime, fork):
    output.mkdir()
    state = None
    rows = []
    for index, sample in enumerate(native["rows"]):
        root = output / sample["case"]
        reference_context = {"target": native["target"], "chain_id": native["chain_id"], "height": sample["height"]}
        compared = reference(root, executable, contracts, reference_context, fork, timestamp=sample["timestamp"],
                             beneficiary=ZERO_ADDRESS, runtime=runtime, prestate=state, tx_nonce=index)
        rows.append({"case": sample["case"], **compared})
        state = json.loads((root / "alloc.json").read_bytes())
    return rows


def check_cases(native, references):
    target = native["target"]
    checks = {}
    for index, (name, offset, success, output, gas, stored) in enumerate(CASES):
        candidate = native["rows"][index]
        receipt = candidate["receipt"]
        data = f"{output:064x}"
        logs = [{"address": target, "topics": [f"{TOPIC:064x}"], "data": data}] if success else []
        charges = receipt["evm_meter"]
        checks[name] = {
            "native": (
                candidate["case"] == name and candidate["timestamp"] == DEADLINE + offset
                and candidate["slot"] == DEADLINE + offset - AS_OF
                and candidate["actor_nonce_delta"] == 1
                and candidate["contract_nonce"] == 1 and candidate["contract_balance"] == 0
                and candidate["stored_word"] == candidate["storage_words"] == stored
                and receipt["status"] == ("committed" if success else "reverted")
                and receipt["evm"]["output"] == data and receipt["evm"]["logs"] == logs
                and receipt["evm"]["gas_used"] == gas and charges["charged_gas"] == gas
                and charges["settlement"] == "execution"
                and candidate["actor_charge"] == candidate["collector_credit"] == receipt["fee"] == gas + 3),
        }
        for fork, rows in references.items():
            comparison = rows[index]
            opcodes = comparison["opcodes"]
            effect_steps = [opcode for opcode in opcodes if opcode in ("SSTORE", "LOG1")]
            checks[name][fork] = (
                comparison["case"] == name and comparison["status"] == success and comparison["timestamp"] == DEADLINE + offset
                and comparison["output"] == data and comparison["logs"] == logs
                and comparison["message_gas"] == comparison["trace_gas"] == gas
                and opcodes[-1:] == (["RETURN"] if success else ["REVERT"])
                and effect_steps == ([] if name == "repeat" else ["SSTORE", "LOG1"])
                and comparison["actor_nonce"] == index + 1
                and comparison["contract_nonce"] == 1 and comparison["contract_balance"] == 0
                and comparison["storage"] == ({"0": stored} if stored else {}))
    checks["continuity"] = {"native": native["profile"] == prague_state_intent.PROFILE and native["keyless_replay"]
                           and native["supply_before"] == native["supply_after"]
                           and len({row["transaction_id"] for row in native["rows"]}) == len(CASES)}
    return checks


def campaign(executable, params, source, output):
    require(re.fullmatch(r"[a-f0-9]{40}", source) is not None, "supply the measured source revision")
    require(file_digest(executable) == GETH_EVM, "Geth binary digest differs")
    contracts = official_contracts(params)
    output.mkdir()
    runtime = contract()
    native = native_cases(source, runtime, output)
    references = {fork: reference_cases(output / fork, executable, contracts, native, runtime, fork)
                  for fork in ("Prague", "BPO2")}
    checks = check_cases(native, references)
    result = {"schema": "sovereign.prague-v5-geth-deadline.v1", "candidate_source": source,
              "module_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
              "geth_evm_sha256": GETH_EVM, "geth_protocol_params_sha256": GETH_PARAMS,
              "runtime": runtime, "native": native, "references": references, "checks": checks,
              "all_matched": all(all(row.values()) for row in checks.values())}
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
