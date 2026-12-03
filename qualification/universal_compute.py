"""Certify general-purpose tape interpreters in the existing native Wasm and Prague profiles."""

from argparse import ArgumentParser
from base64 import b64encode
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from subprocess import check_output
from time import perf_counter_ns

from cryptogenesis import application_storage, evolution_archive, evolution_constitution, evolution_registry as registry
from cryptogenesis import evolution_transitions, ledger, sdk, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import batch_campaign, evm, native, native_sdk, omega_campaign, prague_rpc, proof_bundle, wasm_memory


HERE = Path(__file__).resolve().parent / "prague"
AUTHOR = "sponsor-0"
OTHER = "sponsor-1"
BENEFICIARY = "worker-0"
GAS = 390_000
FUEL = 25_000
REFUSALS = {"premature_escrow", "foreign_escrow", "duplicate_escrow", "wasm_foreign_author",
            "prague_foreign_author", "wasm_insufficient_fuel", "prague_insufficient_gas",
            "wasm_reconfiguration_after_start", "prague_reconfiguration_after_start", "duplicate_create2",
            "splitter_unlisted_recipient", "splitter_duplicate_payment"}
STORAGE_CONTRACTS = application_storage.MAX_PAGES - 1  # One page is reserved for the existing funded job.
STORAGE_RECORDS = [["contracts", "1"], ["contracts", str(STORAGE_CONTRACTS)], ["jobs", "verification-0"]]
SPLIT = ((OTHER, 13), (BENEFICIARY, 26))


def programs():
    test = wallet.read_json(HERE / "universal-tape-programs.json")
    if test["schema"] != "sovereign.tape-programs.v1":
        raise ValueError("unexpected program qualification set")
    return test["programs"]


def reference(program):
    """Independent model with individually addressed sparse symbols."""
    rules = {(state, read): (write, move, next_state) for state, read, write, move, next_state in program["rules"]}
    tape = dict(program["seed"])
    state, position, steps = program["first"], 0, 0
    for budget in program["slices"]:
        completed = 0
        for _ in range(budget):
            if state == 0:
                break
            instruction = rules.get((state, tape.get(position, 0)))
            if instruction is None:
                state = 0
                break
            symbol, move, state = instruction
            if symbol:
                tape[position] = symbol
            else:
                tape.pop(position, None)
            position += move
            steps += 1
            completed += 1
        logical_pages = {((2 * cell) if cell >= 0 else (-2 * cell - 1)) // 31
                         for cell, symbol in tape.items() if symbol}
        yield {"state": state, "position": position, "steps": steps, "pages": len(logical_pages),
               "cells": [tape.get(at, 0) for at in program["cells"]], "completed": completed}


def artifacts():
    compiler = wallet.read_json(HERE / "universal-tape-solidity.json")
    if compiler["source_sha256"] != sha256((HERE / "UniversalTape.sol").read_bytes()).hexdigest():
        raise ValueError("Solidity program differs from the compiler receipt")
    return compiler["artifacts"], b64encode((HERE / "universal_tape.wasm").read_bytes()).decode("ascii")


def payment_splitter():
    return wallet.read_json(HERE / "payment-splitter-solidity.json")["artifacts"]["PaymentSplitter"]


def alias(chain, account):
    return evm.native_address(chain._state["accounts"][account]["compute_id"])


def encode(artifact, function, *arguments):
    return artifact["selectors"][function] + "".join(f"{arg % (1 << 256):064x}" for arg in arguments)


def decode(result):
    raw = evm.hex_bytes(result, 32, exact=32, label="ABI return word")
    return int.from_bytes(raw, "big", signed=True)


def observe(chain, contract, address, abi, cells):
    wasm = chain._state["compute"]["contracts"][str(contract)]
    code = evm.code_commitment(chain._state["compute"]["evm"][address]["code"])

    def scalar(field, at):
        a = native.query(chain, contract, wasm["code"], wasm["epoch"], field, [at, 0, 0], FUEL)["result"]
        q = evm.query(chain, AUTHOR, address, code, encode(abi, "inspect(uint64,int64)", field, at))
        if q["outcome"] != "success" or a != decode(q["output"]):
            raise ValueError("certified runtime views disagree")
        return a

    return {name: scalar(field, 0) for field, name in ((0, "state"), (1, "position"), (2, "steps"), (4, "pages"))} | {
        "cells": [scalar(3, at) for at in cells]}


def source():
    root = HERE.parents[1]
    revision = check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    paths = ("qualification/universal_compute.py", "sovereign_compute/prague_rpc.py",
             "qualification/prague/UniversalTape.sol",
             "qualification/prague/universal-tape-solidity.json", "qualification/prague/universal_tape.c",
             "qualification/prague/universal_tape.wasm", "qualification/prague/universal-tape-programs.json",
             "qualification/prague/payment-splitter-solidity.json", "qualification/prague/build.cjs",
             "qualification/prague/toolchain/package-lock.json")
    checks = {}
    for file in paths:
        content = (root / file).read_bytes()
        if content != check_output(["git", "-C", str(root), "show", f"{revision}:{file}"]):
            raise ValueError("campaign source differs from its exact commit")
        checks[file] = sha256(content).hexdigest()
    return revision, checks


def certify(output, backend=None):
    abi, binary = artifacts()
    revision, checks = source()
    crypto, seats, keys, genesis = batch_campaign.material(backend)
    for account in (AUTHOR, OTHER, BENEFICIARY):
        genesis["accounts"][account]["balance"] += 80_000_000
    omega_campaign.policies(genesis)
    reviewer_keys = {role: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for role in registry.BASE}
    review = digest("universal-compute-campaign-source-v1", checks)
    genesis[registry.FIELD] = {"constitution": evolution_constitution.pin(), "history": evolution_archive.PROFILE,
        "active": {role: registry.descriptor(name, revision, review, review, review)
                   for role, name in registry.BASE.items()},
        "reviewers": {role: ledger.make_policy(pair.values()) for role, pair in reviewer_keys.items()}}
    output.mkdir(mode=0o700)
    wallet.write_json(output / "genesis.json", genesis)
    network = SealingFixture(StandardNativeLedger(genesis, crypto), seats, keys)
    initial_supply = sdk.native_supply(network.ledger)["total"]

    def certify_packet(packet):
        network.include(packet)
        current = network.ledger
        wallet.write_json(output / f"seals/{current.height:08d}.json", network.seals.pop())
        if sdk.native_supply(current)["total"] != initial_supply:
            raise ValueError("certified operation changed native supply")
        return current

    def admit(component, implementation, dependencies, specification):
        current = network.ledger
        previous = registry.predecessor(current._state[registry.FIELD]["active"], component)
        successor = registry.descriptor(implementation, revision, dependencies, specification, review)
        motion = current.transaction(registry.KIND, "governance", {"component": component, "successor": successor,
            "previous": digest("evolution-capability-v1", previous), "constitution": evolution_constitution.pin(),
            "parent": current.tip, "state_root": current.state_commitment(), "height": current.height + 1},
            valid_for=1)
        approvals = {name: wallet.sign_message(crypto, keys[name], ledger.tx_message(motion))
                     for name in sorted(genesis["governors"])[:current.quorum]}
        proof = wallet.sign_message(crypto, reviewer_keys[component], ledger.proof_message(motion))
        certify_packet(ledger.envelope(motion, approvals=approvals, proof=proof))

    def action(kind, data, *, actor=AUTHOR, outcome="committed"):
        before = network.ledger
        proposal = native_sdk.proposal(before, actor, kind, data)
        body = before.transaction("compute", actor, proposal["payload"], valid_for=1)
        payment = ledger.envelope(body, wallet.sign_message(crypto, keys[actor], ledger.tx_message(body)))
        current = certify_packet(payment)
        row = current._state["compute"]["receipts"][transaction_id(payment)]
        if row["status"] != outcome:
            raise ValueError(f"{kind} failed the expected {outcome} outcome: {row}")
        if outcome == "reverted":
            if any(before._state["compute"].get(k) != current._state["compute"].get(k) for k in ("contracts", "evm")):
                raise ValueError("failed computation changed application state or custody")
            row_before, row_after = before._state["accounts"][actor], current._state["accounts"][actor]
            if row_after["nonce"] != row_before["nonce"] + 1 or row_before["balance"] - row_after["balance"] != row["fee"]:
                raise ValueError("failed computation changed the native nonce or fee semantics")
        return row

    def wasm(contract, operation, *args, fuel=FUEL, **kwargs):
        target = network.ledger._state["compute"]["contracts"][str(contract)]
        words = [*args, *([0] * (3 - len(args)))]
        return action("invoke", {"contract": contract, "code": target["code"], "epoch": target["epoch"],
                                 "value": 0, "call": {"operation": operation, "args": words, "fuel": fuel},
                                 "dependencies": {}}, **kwargs)

    def prague(address, artifact, function, *args, gas=GAS, **kwargs):
        code = evm.code_commitment(network.ledger._state["compute"]["evm"][address]["code"])
        return action("evm_call", {"to": address, "code": code, "value": 0, "gas": gas,
                                   "data": encode(artifact, function, *args)}, **kwargs)

    admit("consensus", evolution_transitions.CONSENSUS_V2, review, evolution_transitions.specification("consensus"))
    admit("wasm", wasm_memory.COMPONENT, wasm_memory.dependencies(), wasm_memory.specification())
    action("deploy", {"contract": 1, "runtime": wasm_memory.COMPONENT, "module": binary})
    pre = deepcopy(network.ledger._state["compute"]["contracts"]["1"])
    lock = Path(evm.__file__).with_name("prague-requirements.txt").read_text()
    admit("evm", evm.PROFILE, digest("sovereign-prague-dependency-list-v1", lock), evm.specification())
    if pre != network.ledger._state["compute"]["contracts"]["1"]:
        raise ValueError("runtime admission changed an existing contract")
    machine = abi["UniversalTape"]
    runs, guards = [], {}
    for contract, program in enumerate(programs(), start=1):
        if contract != 1:
            action("deploy", {"contract": contract, "runtime": wasm_memory.COMPONENT, "module": binary})
        row = action("evm_create", {"value": 0, "data": machine["create"], "gas": 900_000})
        address = row["evm"]["address"]
        for st, symbol, write, direction, successor in program["rules"]:
            instruction = 1 + (8 * successor + 2 * write + (direction == 1))
            wasm(contract, 1, st, symbol, instruction)
            prague(address, machine, "rule(uint64,uint8,uint64)", st, symbol, instruction)
        for at, symbol in program["seed"]:
            wasm(contract, 2, at, symbol)
            prague(address, machine, "seed(int64,uint8)", at, symbol)
        wasm(contract, 3, program["first"], 0)
        prague(address, machine, "start(uint64,int64)", program["first"], 0)
        if contract == 1:
            escrow = abi["TapeResultEscrow"]
            depositor = network.ledger._state["accounts"][BENEFICIARY]["compute_id"]
            recipient = int(evm.native_address(depositor), 16)
            constructor = "".join(f"{arg:064x}" for arg in (int(address, 16), recipient, program["steps"]))
            row = action("evm_create", {"value": 29, "data": escrow["create"] + constructor, "gas": 730_000})
            vault = row["evm"]["address"]
            guards["premature_escrow"] = prague(vault, escrow, "release()", actor=BENEFICIARY,
                                                 outcome="reverted")["height"]
        measurements = []
        for budget, expected in zip(program["slices"], reference(program), strict=True):
            started = perf_counter_ns()
            w = wasm(contract, 4, budget)
            e = prague(address, machine, "advance(uint64)", budget)
            elapsed = (perf_counter_ns() - started) // 1000
            actual = observe(network.ledger, contract, address, machine, program["cells"])
            if (actual | {"completed": w["result"]} != expected or decode(e["evm"]["output"]) != w["result"]
                    or not w["events"] or not e["evm"]["logs"]):
                raise ValueError("bounded executions differ from the independent tape model")
            measurements.append({"height": network.ledger.height, "budget": budget, "wasm_fuel": w["fuel_used"],
                                 "prague_gas": e["evm"]["gas_used"], "elapsed_us": elapsed, "state": actual})
        if (actual["steps"], actual["pages"]) != (program["steps"], program["pages"]):
            raise ValueError("terminal program step or sparse page count differs")
        if contract == 1:
            guards["foreign_escrow"] = prague(vault, escrow, "release()", actor=OTHER, outcome="reverted")["height"]
            before = network.ledger._state["accounts"][BENEFICIARY]["balance"]
            released = prague(vault, escrow, "release()", actor=BENEFICIARY)
            after = network.ledger._state["accounts"][BENEFICIARY]["balance"]
            if (before + 29 - released["fee"] != after
                    or network.ledger._state["compute"]["evm"][vault]["balance"] != 0
                    or not released["evm"]["logs"]):
                raise ValueError("the program-dependent settlement did not credit the native beneficiary")
            guards["duplicate_escrow"] = prague(vault, escrow, "release()", actor=BENEFICIARY,
                                                 outcome="reverted")["height"]
        runs.append({"program": program["id"], "contract": contract, "address": address, "slices": measurements})

    guards.update({
        "wasm_foreign_author": wasm(2, 4, 1, actor=OTHER, outcome="reverted")["height"],
        "prague_foreign_author": prague(address, machine, "advance(uint64)", 1, actor=OTHER, outcome="reverted")["height"],
        "wasm_insufficient_fuel": wasm(2, 4, 1, fuel=75, outcome="reverted")["height"],
        "prague_insufficient_gas": prague(address, machine, "advance(uint64)", 1, gas=200, outcome="reverted")["height"],
        "wasm_reconfiguration_after_start": wasm(2, 2, 0, 2, outcome="reverted")["height"],
        "prague_reconfiguration_after_start": prague(address, machine, "seed(int64,uint8)", 0, 2,
                                                      outcome="reverted")["height"],
    })
    from eth_hash.auto import keccak

    factory = abi["UniversalTapeFactory"]
    row = action("evm_create", {"value": 0, "data": factory["create"], "gas": 1_200_000})
    factory_address = row["evm"]["address"]
    salt = 895
    created = prague(factory_address, factory, "create(bytes32)", salt, gas=1_150_000)
    child = bytes.fromhex(created["evm"]["output"])[-20:].hex()
    expected = keccak(b"\xff" + bytes.fromhex(factory_address) + salt.to_bytes(32, "big")
                      + keccak(bytes.fromhex(machine["create"])))[-20:].hex()
    if child != expected or not network.ledger._state["compute"]["evm"][child]["code"]:
        raise ValueError("nested CREATE2 did not use the upstream address formula")
    guards["duplicate_create2"] = prague(factory_address, factory, "create(bytes32)", salt, gas=1_150_000,
                                         outcome="reverted")["height"]

    splitter = payment_splitter()
    recipients = [int(alias(network.ledger, account), 16) for account, _ in SPLIT]
    # ABI head offsets, then two dynamic arrays: the authorized payout addresses and their shares.
    constructor = "".join(f"{word:064x}" for word in (64, 160, 2, *recipients, 2, 1, 2))
    opening = action("evm_create", {"value": 30, "data": splitter["create"] + constructor, "gas": 1_400_000})
    splitter_address = opening["evm"]["address"]
    code = evm.code_commitment(splitter["runtime"])
    deposit = action("evm_call", {"to": splitter_address, "code": code, "value": 9, "data": "", "gas": 100_000})
    guards["splitter_unlisted_recipient"] = prague(splitter_address, splitter, "release(address)",
        int(alias(network.ledger, AUTHOR), 16), outcome="reverted")["height"]
    payments = []
    for recipient, (account, amount) in zip(recipients, SPLIT, strict=True):
        balance = network.ledger._state["accounts"][account]["balance"]
        paid = prague(splitter_address, splitter, "release(address)", recipient)
        if network.ledger._state["accounts"][account]["balance"] != balance + amount or not paid["evm"]["logs"]:
            raise ValueError("unmodified payment splitter did not credit the intended native owner")
        payments.append(paid["height"])
    guards["splitter_duplicate_payment"] = prague(splitter_address, splitter, "release(address)",
        recipients[-1], outcome="reverted")["height"]
    if network.ledger._state["compute"]["evm"][splitter_address]["balance"] != 0:
        raise ValueError("unmodified payment splitter retained paid obligations")

    head = state_head(network.ledger)
    wallet.write_json(output / "head.json", head)
    report = {"schema": "sovereign.universal-compute.v1", "source": revision, "files": checks,
              "head": head, "validated_supply": initial_supply, "runs": runs, "guard_refusals": guards,
              "create2": {"address": child, "factory": factory_address, "salt": salt},
              "programmable_settlement": {"vault": vault, "native_units": 29, "height": released["height"]},
              "independent_application": {"upstream": "@openzeppelin/contracts@4.9.6", "address": splitter_address,
                                          "deploy": opening["height"], "deposit": deposit["height"], "payments": payments},
              "scope": "Certified valueless native WASM and Prague message execution"}
    wallet.write_json(output / "report.json", report)
    return report


def verify(directory, head, backend=None):
    abi, _ = artifacts()
    report = wallet.read_json(directory / "report.json")
    revision, checks = source()
    if (report["head"] != head or report["schema"] != "sovereign.universal-compute.v1"
            or report["source"] != revision or report["files"] != checks):
        raise ValueError("qualification receipt differs from the selected source or separately retained head")
    chain = StandardNativeLedger(wallet.read_json(directory / "genesis.json"), backend or StandardCrypto())
    if chain.chain_id != head["chain_id"] or "financial_authority" in chain.genesis:
        raise ValueError("qualified sample uses a different valueless chain")
    read = seal_reader(directory / "seals")
    opening = sdk.native_supply(chain)["total"]
    checkpoints = {}
    for run, program in zip(report["runs"], programs(), strict=True):
        for observation, values in zip(run["slices"], reference(program), strict=True):
            expected = {key: val for key, val in values.items() if key != "completed"}
            if observation["state"] != expected or observation["height"] in checkpoints:
                raise ValueError("source receipt differs from the independent program specification")
            checkpoints[observation["height"]] = (run, program["cells"], expected)
    guards = report["guard_refusals"]
    refusals = set(guards.values())
    if set(guards) != REFUSALS or len(refusals) != len(REFUSALS):
        raise ValueError("producer receipt omitted required guard checks")
    settlement = report["programmable_settlement"]
    splitter = report["independent_application"]
    splitter_address = splitter["address"]
    splitter_code = payment_splitter()["runtime"]
    split_first, split_second = splitter["payments"]
    splitter_points = {splitter["deploy"]: (None, 30), splitter["deposit"]: (30, 39),
                       split_first: (39, 26), split_second: (26, 0)}
    split_recipients = dict(zip(splitter["payments"], SPLIT, strict=True))
    if (splitter["upstream"] != "@openzeppelin/contracts@4.9.6"
            or not 1 <= splitter["deploy"] < splitter["deposit"] < split_first < split_second <= head["height"]
            or (refusals | {settlement["height"]}).intersection(splitter_points)):
        raise ValueError("independent application checkpoints differ from the admitted qualification")
    seen = 0
    for number in range(1, head["height"] + 1):
        before = chain
        seal = read(number)
        chain = verify_certified(chain, seal)
        if sdk.native_supply(chain)["total"] != opening:
            raise ValueError("replayed execution changed native supply")
        if number in refusals or number == settlement["height"] or number in splitter_points:
            payload, = seal["native_block"]["body"]["transactions"]
            row = chain._state["compute"]["receipts"][transaction_id(payload)]
            principal = payload["body"]["actor"]
            old, new = before._state["accounts"][principal], chain._state["accounts"][principal]
            if number in refusals:
                if (row["status"] != "reverted" or new["nonce"] != old["nonce"] + 1
                        or old["balance"] - new["balance"] != row["fee"]
                        or any(before._state["compute"][k] != chain._state["compute"][k] for k in ("contracts", "evm"))):
                    raise ValueError("replayed refusal did not preserve application state and account fee rules")
                refusals.remove(number)
            elif number in splitter_points:
                previous_balance, next_balance = splitter_points[number]
                previous_record = before._state["compute"]["evm"].get(splitter_address, {})
                record = chain._state["compute"]["evm"][splitter_address]
                if (row["status"] != "committed" or not row["evm"]["logs"] or principal != AUTHOR
                        or previous_record.get("balance") != previous_balance or record["balance"] != next_balance
                        or record["code"] != splitter_code or new["nonce"] != old["nonce"] + 1):
                    raise ValueError("replayed payment splitter code, funding or fee authority differed")
                if number in split_recipients:
                    recipient, amount = split_recipients[number]
                    previous = before._state["accounts"][recipient]["balance"]
                    if chain._state["accounts"][recipient]["balance"] != previous + amount:
                        raise ValueError("replayed payment splitter changed the credited rights")
            else:
                original = before._state["compute"]["evm"][settlement["vault"]]
                remaining = chain._state["compute"]["evm"][settlement["vault"]]
                if (principal != BENEFICIARY or row["status"] != "committed" or settlement["native_units"] != 29
                        or original["balance"] != 29 or remaining["balance"] != 0
                        or new["balance"] != old["balance"] + 29 - row["fee"]):
                    raise ValueError("replayed programmable settlement differed")
        if number in checkpoints:
            run, cells, expected = checkpoints[number]
            if observe(chain, run["contract"], run["address"], abi["UniversalTape"], cells) != expected:
                raise ValueError("fresh replay did not reconstruct the certified computation")
            seen += 1
    if (state_head(chain) != head or seen != len(checkpoints) or opening != report["validated_supply"]
            or refusals or not 1 <= settlement["height"] <= head["height"]):
        raise ValueError("cold replay differs from the retained terminal computation")
    view = prague_rpc.CheckpointView(chain)
    author = "0x" + evm.native_address(chain._state["accounts"][AUTHOR]["compute_id"])
    target = "0x" + report["runs"][0]["address"]

    def rpc(method, params):
        return view.dispatch(canonical({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}))

    code = rpc("eth_getCode", [target, "latest"]).get("result")
    answer = rpc("eth_call", [{"from": author, "to": target,
                              "data": "0x" + encode(abi["UniversalTape"], "inspect(uint64,int64)", 2, 0)}, "latest"])
    refused = rpc("eth_sendRawTransaction", ["0x"])["error"]["code"]
    if (not code or code == "0x" or answer.get("result") != "0x" + "6".zfill(64) or refused != -32601
            or state_head(view.chain) != head):
        raise ValueError("read-only Ethereum ABI view differs from the certified native state")
    return {"head": head, "slices_verified": seen, "supply": opening, "refusals_verified": len(guards),
            "programs": [run["program"] for run in report["runs"]],
            "payment_splitter_units": dict(SPLIT),
            "rpc": {"from": author, "to": target, "steps": 6, "height": chain.height}}


def storage_proof(directory, head):
    history = NativeHistory(wallet.read_json(directory / "genesis.json"), head["chain_id"],
                            seal_reader(directory / "seals"), retain_blocks=False)
    chain, _ = history.advance(head["height"], head["block_id"])
    if state_head(chain) != head:
        raise ValueError("application history differs from the retained storage head")
    return proof_bundle.create(chain, STORAGE_RECORDS)


def verify_storage(directory, head, revision):
    from qualification.storage_reservation_replay import verify as replay

    result = replay(directory, head, revision)
    proof = wallet.read_json(directory / "proof.json")
    records = proof_bundle.verify(proof, head["state_root"], STORAGE_RECORDS)
    if (result["contracts"] != STORAGE_CONTRACTS or records[-1]["value"]["status"] != "settled"
            or records[-1]["value"]["escrow"]):
        raise ValueError("portable proof differs from filled capacity and final settlement")
    return result | {"portable_records_verified": len(records)}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("certify", "verify"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--head", type=Path)
    parser.add_argument("--libcrypto", type=Path)
    args = parser.parse_args()
    backend = StandardCrypto(memory_library=str(args.libcrypto)) if args.libcrypto else None
    if args.action == "verify":
        if args.head is None:
            parser.error("verify requires a separately retained --head")
        result = verify(args.directory, wallet.read_json(args.head), backend)
    else:
        result = certify(args.directory, backend)
    print(canonical(result).decode())
