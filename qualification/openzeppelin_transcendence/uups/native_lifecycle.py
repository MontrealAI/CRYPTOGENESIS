"""Certify and restore the local OpenZeppelin UUPS lifecycle on installed RC.11."""

from argparse import ArgumentParser
from contextlib import closing, nullcontext
import json
from pathlib import Path
import sys
from time import perf_counter_ns
from types import SimpleNamespace

from eth_hash.auto import keccak

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "erc4626_portability"))

from cryptogenesis import evolution_registry, ledger, sdk, wallet
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.prague_supervised_broker import supervised
from sovereign_compute import evm, native_sdk, prague_state_execution as engine
from sovereign_compute.native_campaign import AS_OF

from profile_rc11 import RC11_SOURCE, RC11_WHEEL, verify_release_wheel
from qualify import (
    PLAN_PATH, VerifyOnlyCrypto, hash_file, material, native_query, record, require,
    words,
)


INITIAL_UNITS = 128 * 10**36
IMPLEMENTATION_SLOT = "360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"
GAS_LIMIT = 2_000_000


def selector(signature):
    return keccak(signature.encode()).hex()[:8]


def address_and_bytes(address, payload):
    length = len(payload) // 2
    return words([int(address, 16), 64, length], {}) + payload.ljust(((length + 31) // 32) * 64, "0")


def state_of(chain, roles, addresses, sequence):
    proxy = addresses["proxy"][2:]
    storage = chain._state["compute"]["evm"][proxy]["storage"]

    def read(function):
        return str(int(native_query(chain, roles, addresses, "proxy", selector(function)), 16))

    return {
        "proxy": addresses["proxy"],
        "implementation": "0x" + storage.get(IMPLEMENTATION_SLOT)[-40:],
        "owner": "0x" + int(read("owner()")).to_bytes(20, "big").hex(),
        "units": read("recordedUnits()"),
        "sequence": read("sequence()") if sequence else None,
    }


def run(compiled, reference, output):
    plan = json.loads(PLAN_PATH.read_bytes())
    plan["native_source"] = RC11_SOURCE
    roles, code = plan["roles"], compiled["code"]
    genesis, fixture = material(SimpleNamespace(plan=plan))
    seals = output / "seals"
    seals.mkdir(mode=0o700)
    record(output / "genesis.json", genesis)
    for height, seal in enumerate(fixture.seals, 1):
        record(seals / f"{height:08}.json", seal)
    fixture.seals.clear()
    supply = sdk.native_supply(fixture.ledger)["total"]
    addresses = {role: "0x" + evm.native_address(fixture.ledger._state["accounts"][actor]["compute_id"])
                 for role, actor in roles.items()}
    expected = {case["name"]: case for case in reference["cases"]}
    cases = []

    def submit(name, target, data, *, role="alice", create=False):
        before = fixture.ledger
        sender = roles[role]
        fields = {"data": data, "value": 0, "gas": GAS_LIMIT}
        if not create:
            address = addresses[target][2:]
            fields.update(to=address, code=evm.code_commitment(before._state["compute"]["evm"][address]["code"]))
        action = "evm_create" if create else "evm_call"
        payload = native_sdk.proposal(before, sender, action, fields)["payload"]
        body = before.transaction("compute", sender, payload, valid_for=1)
        signatures = wallet.sign_message(before.crypto, fixture.keys[sender], ledger.tx_message(body))
        require(set(signatures) == set(ledger.PQ_ONLY_ALGORITHMS), "both native authorization families are required")
        packet = ledger.envelope(body, signatures)
        fixture.include(packet, timestamp=AS_OF + len(cases) + 2)
        chain = fixture.ledger
        record(seals / f"{chain.height:08}.json", fixture.seals.pop())
        identity = transaction_id(packet)
        receipt = chain._state["compute"]["receipts"][identity]
        result = receipt["evm"]
        success = result["outcome"] == "success"
        require(success == expected[name]["success"], f"unexpected native result for {name}: {result['outcome']}")
        old, fresh = before._state["accounts"][sender], chain._state["accounts"][sender]
        require(fresh["nonce"] == old["nonce"] + 1 and old["balance"] - fresh["balance"] == receipt["fee"]
                and sdk.native_supply(chain)["total"] == supply, "native fees or currency conservation differ")
        if not success:
            refusal = expected[name]["refusal"]["selector"].removeprefix("0x")
            if name == "non_owner_upgrade_refused":
                refusal += words([role], addresses)
            require(result["outcome"] == "reverted" and result["output"] == refusal
                    and not result["logs"] and before._state["compute"]["evm"] == chain._state["compute"]["evm"],
                    f"{name} changed EVM state or returned a different error")
        if create:
            address = result["address"]
            addresses[target] = "0x" + address
            runtime = bytearray.fromhex(code[target]["runtime"])
            for slot in code[target]["immutables"]:
                start, width = slot["start"], slot["length"]
                require(width == 32 and runtime[start:start + width] == bytes(width), "unexpected immutable template")
                runtime[start:start + width] = bytes.fromhex(address.rjust(width * 2, "0"))
            require(chain._state["compute"]["evm"][address]["code"] == runtime.hex(), "deployed runtime differs")
        cases.append({"name": name, "success": success, "head": state_head(chain),
                      "transaction": identity, "receipt": receipt})
        return result

    initialize = selector("initialize(address,uint256)") + words(["alice", INITIAL_UNITS], addresses)
    submit("deploy_v1", "v1", code["v1"]["creation"], create=True)
    submit("deploy_v2", "v2", code["v2"]["creation"], create=True)
    submit("implementation_initializer_refused", "v1", initialize)
    submit("deploy_proxy_and_initialize", "proxy",
           code["proxy"]["creation"] + address_and_bytes(addresses["v1"], initialize), create=True)
    opening = {"proxy": addresses["proxy"], "implementation": addresses["v1"],
               "owner": addresses["alice"], "units": str(INITIAL_UNITS), "sequence": None}
    require(state_of(fixture.ledger, roles, addresses, False) == opening, "initial proxy state differs")
    reinitialize = selector("initializeV2(uint256)") + words([37], {})
    upgrade = selector("upgradeToAndCall(address,bytes)") + address_and_bytes(addresses["v2"], reinitialize)
    submit("proxy_initializer_replay_refused", "proxy", initialize)
    submit("non_owner_upgrade_refused", "proxy", upgrade, role="bob")
    require(state_of(fixture.ledger, roles, addresses, False) == opening, "refused upgrade altered the proxy")
    upgraded = submit("owner_upgrade_and_reinitialize", "proxy", upgrade)
    event = keccak(b"Upgraded(address)").hex()
    require(any(log["address"] == addresses["proxy"][2:]
                and log["topics"][:2] == [event, addresses["v2"][2:].rjust(64, "0")] for log in upgraded["logs"]),
            "upgrade event did not record the certified implementation")
    submit("proxy_reinitializer_replay_refused", "proxy", selector("initializeV2(uint256)") + words([99], {}))
    terminal = opening | {"implementation": addresses["v2"], "sequence": "37"}
    require(state_of(fixture.ledger, roles, addresses, True) == terminal, "upgraded proxy state differs")
    require([case["name"] for case in cases] == list(expected), "native and local EVM case order differs")
    head = state_head(fixture.ledger)
    record(output / "terminal-pin.json", head)
    return {"head": head, "cases": cases, "addresses": addresses, "roles": roles, "terminal": terminal,
            "supply": supply, "compiled": compiled["fixture_sha256"]}


def restore(output, report):
    pin = json.loads((output / "terminal-pin.json").read_bytes())
    genesis = wallet.read_json(output / "genesis.json")
    require(evolution_registry.active(genesis, "evm")["source"] == RC11_SOURCE, "local history source differs")
    with closing(NativeHistory(genesis, pin["chain_id"], seal_reader(output / "seals"),
                               backend=VerifyOnlyCrypto())) as history:
        for entry in report["cases"]:
            head = entry["head"]
            history.advance(head["height"], head["block_id"])
            chain = history.ledger
            require(state_head(chain) == head and sdk.native_supply(chain)["total"] == report["supply"],
                    "restored checkpoint or supply differs")
            require(chain._state["compute"]["receipts"][entry["transaction"]] == entry["receipt"],
                    "restored receipt differs")
        last = state_of(history.ledger, report["roles"], report["addresses"], True)
        require(state_head(history.ledger) == pin and last == report["terminal"], "restored proxy state differs")
    return {"certificates": pin["height"], "receipts": len(report["cases"]), "keyless": True}


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("wheel", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--compiled", type=Path)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--archive", type=Path, help="restore an existing output directory into a new JSON receipt")
    parser.add_argument("--launcher", choices=("stock", "supervised"), default="supervised")
    args = parser.parse_args()
    if args.archive is None and (args.compiled is None or args.reference is None):
        parser.error("provide both --compiled and --reference for a fresh fixture")
    verify_release_wheel(args.wheel)
    stock = engine._exchange
    if args.archive is None:
        compiled = json.loads(args.compiled.read_bytes())
        reference = json.loads(args.reference.read_bytes())
        for key in ("compiler", "fork", "lock_sha256", "upstream", "fixture_sha256", "imports", "v1_layout", "v2_layout"):
            require(compiled[key] == reference[key], f"reference and native compilation differ in {key}")
        require(compiled["fixture_sha256"] == hash_file(Path(__file__).with_name("QualificationRecord.sol")),
                "compiled fixture source differs")
        args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    else:
        report = json.loads((args.archive / "native-readback.json").read_bytes())
        require(report["source"] == RC11_SOURCE and report["wheel_sha256"] == RC11_WHEEL,
                "archive receipt refers to a different release")
    started = perf_counter_ns()
    launcher = nullcontext(stock) if args.launcher == "stock" else supervised(
        specification=engine.specification(), dependencies=engine.dependencies())
    with launcher as active:
        engine._exchange = active
        try:
            if args.archive is None:
                report = run(compiled, reference, args.output)
            replay = restore(args.archive or args.output, report)
        finally:
            engine._exchange = stock
    elapsed = perf_counter_ns() - started
    if args.archive is None:
        record(args.output / "native-readback.json", report | {"replay": replay, "source": RC11_SOURCE,
               "wheel_sha256": RC11_WHEEL, "compilation_sha256": hash_file(args.compiled),
               "reference_sha256": hash_file(args.reference), "launcher": args.launcher,
               "scope": "Single-administrator valueless native certification and keyless replay."})
    else:
        record(args.output, {"replay": replay, "head": report["head"], "terminal": report["terminal"],
                             "launcher": args.launcher, "elapsed_ns": elapsed, "source": RC11_SOURCE,
                             "wheel_sha256": RC11_WHEEL})
    print(f"Verified {replay['receipts']} native UUPS receipts at height {replay['certificates']}.")


if __name__ == "__main__":
    main()
