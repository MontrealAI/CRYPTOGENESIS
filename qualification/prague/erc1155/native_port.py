"""Produce and independently replay the native half of registered token journeys."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output
import sys
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "source"
sys.path.insert(0, str(SOURCE))

from cryptogenesis import evolution_archive, evolution_constitution, evolution_registry as registry
from cryptogenesis import ledger, sdk, wallet
from cryptogenesis.codec import digest
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import batch_campaign, evm, native_sdk, omega_campaign, prague


PLAN = ROOT / "protocol.json"
SCENARIO = json.loads(PLAN.read_bytes())
ASSETS = SCENARIO["schema"] == "sovereign.launch-assets.v1"
CONTRACTS = SCENARIO["contracts"] if ASSETS else {"token": "QualificationMultiToken", "receiver": "QualificationBatchHolder"}
GAS = evm.MAX_GAS
READS = SCENARIO["reads"] if ASSETS else {
    "alice-11": ("token", "balanceOf(address,uint256)", ["alice", 11]),
    "alice-22": ("token", "balanceOf(address,uint256)", ["alice", 22]),
    "bob-11": ("token", "balanceOf(address,uint256)", ["bob", 11]),
    "bob-22": ("token", "balanceOf(address,uint256)", ["bob", 22]),
    "holder-11": ("token", "balanceOf(address,uint256)", ["receiver", 11]),
    "holder-22": ("token", "balanceOf(address,uint256)", ["receiver", 22]),
    "alice-batch": ("token", "balanceOfBatch(address[],uint256[])", [["alice", "alice"], [11, 22]]),
    "holder-batch": ("token", "balanceOfBatch(address[],uint256[])", [["receiver", "receiver"], [11, 22]]),
    "combined-batch": ("token", "balanceOfBatch(address[],uint256[])",
                       [["alice", "alice", "bob", "bob", "receiver", "receiver"], [11, 22, 11, 22, 11, 22]]),
    "operator-alice-bob": ("token", "isApprovedForAll(address,address)", ["alice", "bob"]),
    "token-interface-erc165": ("token", "supportsInterface(bytes4)", ["0x01ffc9a7"]),
    "token-interface-erc1155": ("token", "supportsInterface(bytes4)", ["0xd9b67a26"]),
    "token-interface-metadata": ("token", "supportsInterface(bytes4)", ["0x0e89341c"]),
    "token-interface-unknown": ("token", "supportsInterface(bytes4)", ["0xffffffff"]),
    "holder-interface-batch": ("receiver", "supportsInterface(bytes4)", ["0x4e2312e0"]),
    "token-uri-11": ("token", "uri(uint256)", [11]),
}


def need(condition, description):
    if not condition:
        raise ValueError(description)


def out(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def read(path):
    return json.loads(path.read_bytes())


def word(value):
    return f"{int(value):064x}"


def static_word(kind, value, addresses):
    if kind == "address":
        return ("0" * 40 if value == "zero" else addresses[value]).rjust(64, "0")
    if kind == "bytes4":
        payload = bytes.fromhex(value.removeprefix("0x"))
        need(len(payload) == 4, "bytes4 fixture value has the wrong length")
        return payload.hex().ljust(64, "0")
    need(kind in {"bool", "uint8", "uint256"}, f"unsupported scalar fixture type {kind}")
    return word(value)


def abi_encode(kinds, arguments, addresses):
    head = []
    tail = ""
    for kind, argument in zip(kinds, arguments, strict=True):
        if kind.endswith("[]"):
            encoded = word(len(argument)) + "".join(static_word(kind[:-2], item, addresses) for item in argument)
        elif kind in {"bytes", "string"}:
            payload = argument.encode() if kind == "string" else bytes.fromhex(argument.removeprefix("0x"))
            padded_length = (len(payload) + 31) // 32 * 64
            encoded = word(len(payload)) + payload.hex().ljust(padded_length, "0")
        else:
            head.append(static_word(kind, argument, addresses))
            continue
        head.append(word(32 * len(kinds) + len(tail) // 2))
        tail += encoded
    return "".join(head) + tail


def function_abi(artifact, method):
    for item in artifact["abi"]:
        if item["type"] == "function":
            inputs = ",".join(parameter["type"] for parameter in item["inputs"])
            if f"{item['name']}({inputs})" == method:
                return item
    raise ValueError(f"unregistered fixture method {method}")


def calldata(artifact, method, arguments, addresses):
    kinds = [item["type"] for item in function_abi(artifact, method)["inputs"]]
    return artifact["selectors"][method] + abi_encode(kinds, arguments, addresses)


def compiler_material(compiled_path):
    plan = read(PLAN)
    artifact = read(compiled_path)
    need(check_output(["git", "rev-parse", "HEAD"], cwd=SOURCE, text=True).strip() == plan["base"],
         "native checkout is outside the registered source")
    need(not check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=SOURCE),
         "native checkout contains unreviewed tracked changes")
    for key, path in (("registration_sha256", PLAN), ("source_sha256", ROOT / ("LaunchAssets.sol" if ASSETS else "QualificationMultiToken.sol")),
                      ("lock_sha256", ROOT / "toolchain/package-lock.json")):
        need(artifact[key] == sha256(path.read_bytes()).hexdigest(), "compiled artifact source pin differs")
    need(artifact["compiler"] == plan["compiler"] and artifact["package"] == "@openzeppelin/contracts@" + plan["openzeppelin"],
         "compiled application toolchain differs from the registration")
    if ASSETS:
        vyper = read(SOURCE / "qualification/prague/variance-vyper.json")
        need(artifact["compiled"]["Variance"] == {**vyper, "creation": vyper["create"]},
             "Vyper bytes differ from the registered source")
    return plan, artifact["compiled"], artifact["registration_sha256"]


def sealed_accounts(chain, roles):
    return {role: evm.native_address(chain._state["accounts"][actor]["compute_id"]) for role, actor in roles.items()}


def verify_reads(chain, compiled, addresses, actor, expected):
    checked = {}
    for name, wanted in expected.items():
        target, method, args = READS[name]
        contract = compiled[CONTRACTS[target]]
        call = calldata(contract, method, args, addresses)
        (item,) = function_abi(contract, method)["outputs"]
        kind = item["type"]
        result = prague.query(chain, actor, addresses[target], evm.code_commitment(contract["runtime"]), call, gas=GAS)
        need(result["outcome"] == "success" and result["output"] == abi_encode([kind], [wanted], addresses),
             f"native raw ABI result differs at {name}")
        checked[name] = {"contract": target, "data": call, "raw": result["output"], "value": wanted, "type": kind}
    return checked


def confirm_step(previous, current, packet, compiled, label, target, status, addresses, supply):
    txid = transaction_id(packet)
    receipt = current.state["compute"]["receipts"][txid]
    result = receipt["evm"]
    need(int(result["outcome"] == "success") == status, f"unexpected native status for {label}")
    body = packet["body"]
    owner_before, owner_now = [item.state["accounts"][body["actor"]] for item in (previous, current)]
    need(set(packet["signatures"]) == set(ledger.PQ_ONLY_ALGORITHMS) and body["nonce"] == owner_before["nonce"]
         and owner_now["nonce"] == body["nonce"] + 1, "no exact native owner authority or nonce progression")
    need(receipt["fee"] == body["payload"]["fee"] and owner_before["balance"] - owner_now["balance"] == receipt["fee"]
         and sdk.native_supply(current)["total"] == supply, "native fee or currency conservation differs")
    if status == 0:
        need(not result["logs"] and current.state["compute"]["evm"] == previous.state["compute"]["evm"],
             "a reverted call changed EVM state")
    deployment = body["payload"]["action"] == "evm_create"
    if deployment:
        contract = result["address"]
        need(current.state["compute"]["evm"][contract]["code"] == compiled[CONTRACTS[target]]["runtime"],
             "deployed runtime differs from the compiler output")
        addresses[target] = contract
    return {"label": label, "height": current.height, "id": txid, "block": current.tip,
            "actor": body["actor"], "nonce": body["nonce"], "fee": receipt["fee"], "status": status,
            "data": body["payload"]["input"]["data"], "target": addresses[target], "gas": result["gas_used"],
            "logs": result["logs"], "output": result["output"]}


class NativeCampaign:
    def __init__(self, root, plan, authorization, backend):
        self.root, self.plan = root, plan
        self.authorization = authorization
        crypto, seats, self.keys, self.genesis = batch_campaign.material(backend)
        for actor in plan["native_actor_roles"].values():
            self.genesis["accounts"][actor]["balance"] += 100_000_000
        omega_campaign.policies(self.genesis)
        self.reviewers = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in registry.BASE}
        self.genesis[registry.FIELD] = {"constitution": evolution_constitution.pin(), "history": evolution_archive.PROFILE,
            "active": {component: registry.descriptor(profile, plan["base"], authorization, authorization, authorization)
                       for component, profile in registry.BASE.items()},
            "reviewers": {name: ledger.make_policy(pair.values()) for name, pair in self.reviewers.items()}}
        self.fixture = SealingFixture(StandardNativeLedger(self.genesis, crypto), seats, self.keys)
        self.supply = sdk.native_supply(self.chain)["total"]
        (root / "seals").mkdir(parents=True, exist_ok=False)
        out(root / "genesis.json", self.genesis)

    @property
    def chain(self):
        return self.fixture.ledger

    def include(self, packet):
        self.fixture.include(packet)
        out(self.root / f"seals/{self.chain.height:08d}.json", self.fixture.seals.pop())

    def activate(self, implementation, specification):
        chain = self.chain
        prior = registry.predecessor(chain._state[registry.FIELD]["active"], "evm")
        descriptor = registry.descriptor(implementation, self.plan["base"], prague.dependencies(), specification, self.authorization)
        body = chain.transaction(registry.KIND, "governance", {"component": "evm", "successor": descriptor,
            "previous": digest("evolution-capability-v1", prior), "constitution": evolution_constitution.pin(),
            "parent": chain.tip, "state_root": chain.state_commitment(), "height": chain.height + 1}, valid_for=1)
        approvals = {name: wallet.sign_message(chain.crypto, self.keys[name], ledger.tx_message(body))
                     for name in sorted(self.genesis["governors"])[:chain.quorum]}
        proof = wallet.sign_message(chain.crypto, self.reviewers["evm"], ledger.proof_message(body))
        self.include(ledger.envelope(body, approvals=approvals, proof=proof))

    def sign(self, owner, action, message):
        chain = self.chain
        payload = native_sdk.proposal(chain, owner, action, message)["payload"]
        body = chain.transaction("compute", owner, payload, valid_for=1)
        return ledger.envelope(body, wallet.sign_message(chain.crypto, self.keys[owner], ledger.tx_message(body)))


def input_for(step, compiled, addresses):
    _, _, target, method, args, _ = step
    artifact = compiled[CONTRACTS[target]]
    if method == "deploy":
        return "evm_create", {"data": artifact["creation"], "value": 0, "gas": GAS}
    return "evm_call", {"data": calldata(artifact, method, args, addresses), "to": addresses[target],
                        "code": evm.code_commitment(artifact["runtime"]), "value": 0, "gas": GAS}


def inspect_checkpoint(chain, compiled, addresses, plan, label, checkpoints):
    expected = plan["checkpoint_reads"].get(label)
    if expected:
        checkpoints[label] = verify_reads(chain, compiled, addresses,
                                         plan["native_actor_roles"]["alice"], expected)


def certify(root, compiled_path, library):
    begin = perf_counter_ns()
    plan, compiled, registration = compiler_material(compiled_path)
    campaign = NativeCampaign(root, plan, digest("launch-assets-v1" if ASSETS else "erc1155-portability-registration-v1", registration),
                              StandardCrypto(memory_library=library))
    campaign.activate(evm.PROFILE, evm.specification())
    campaign.activate(prague.PROFILE, prague.specification())
    roles = plan["native_actor_roles"]
    starting = {role: campaign.chain.state["accounts"][actor]["nonce"] for role, actor in roles.items()}
    addresses = sealed_accounts(campaign.chain, roles)
    checkpoints, steps = {}, []
    for step in plan["steps"]:
        label, role, target, _, _, status = step
        prior = campaign.chain
        action, message = input_for(step, compiled, addresses)
        packet = campaign.sign(roles[role], action, message)
        campaign.include(packet)
        steps.append(confirm_step(prior, campaign.chain, packet, compiled, label, target, status, addresses, campaign.supply))
        inspect_checkpoint(campaign.chain, compiled, addresses, plan, label, checkpoints)
    final = campaign.chain
    checks = verify_reads(final, compiled, addresses, roles["alice"], plan["terminal_reads"])
    pins = state_head(final)
    out(root / "pins.json", pins)
    for target in CONTRACTS:
        out(root / f"proof-{target}.json", native_sdk.record_proof(final, "evm", addresses[target]))
    evidence = {"schema": "sov.launch-assets-native.v1" if ASSETS else "sov.erc1155-native-portability.v1", "status": "PASS_NATIVE_VALUELESS", "source": plan["base"],
                "registration_sha256": registration, "head": pins, "starting_nonces": starting, "addresses": addresses,
                "supply": campaign.supply, "steps": steps, "checkpoints": checkpoints, "final": checks,
                "wall_ms": (perf_counter_ns() - begin) // 1_000_000}
    out(root / "report.json", evidence)
    return evidence


def cold(root, pinned, compiled_path):
    plan, compiled, registration = compiler_material(compiled_path)
    expected = read(root / "report.json")
    genesis = read(root / "genesis.json")
    pins = read(pinned)
    need(expected["head"] == pins and expected["source"] == plan["base"]
         and expected["registration_sha256"] == registration and "financial_authority" not in genesis,
         "retained history, source or registration differs")
    read_seal = seal_reader(root / "seals")
    history = NativeHistory(genesis, pins["chain_id"], read_seal)
    roles = plan["native_actor_roles"]
    checkpoints, observations = {}, []
    supply = sdk.native_supply(history.ledger)["total"]
    for height, profile in enumerate((evm.PROFILE, prague.PROFILE), 1):
        block = read_seal(height)["native_block"]
        history.advance(height, ledger.block_id(block["body"]))
        need(history.ledger.compute_config()["evm"] == profile, "native runtime admission differs")
    addresses = sealed_accounts(history.ledger, roles)
    for height, step in enumerate(plan["steps"], start=3):
        label, role, target, _, _, status = step
        prior = history.ledger
        block = read_seal(height)["native_block"]
        (packet,) = block["body"]["transactions"]
        action, message = input_for(step, compiled, addresses)
        intended = native_sdk.proposal(prior, roles[role], action, message)["payload"]
        need(packet["body"] == prior.transaction("compute", roles[role], intended, valid_for=1), "certified call differs from the registered scenario")
        history.advance(height, ledger.block_id(block["body"]))
        observations.append(confirm_step(prior, history.ledger, packet, compiled, label, target, status, addresses, supply))
        inspect_checkpoint(history.ledger, compiled, addresses, plan, label, checkpoints)
    chain = history.ledger
    final = verify_reads(chain, compiled, addresses, roles["alice"], plan["terminal_reads"])
    need(pins == state_head(chain) and addresses == expected["addresses"] and observations == expected["steps"]
         and expected["checkpoints"] == checkpoints and expected["final"] == final and expected["supply"] == supply,
         "signed native cold replay differs from the reported journey")
    proofs = {}
    for target in CONTRACTS:
        address = addresses[target]
        record = native_sdk.verify_record_proof(read(root / f"proof-{target}.json"), pins["state_root"], "evm", address)
        need(chain.state["compute"]["evm"][address] == record, "portable EVM state proof differs from the certified state")
        proofs[target] = {"address": address, "storage": record["storage"], "runtime_sha256": sha256(bytes.fromhex(record["code"])).hexdigest()}
    return {"status": "PASS_COLD_NATIVE_REPLAY", "source": plan["base"], "head": pins, "steps": len(observations),
            "registration_sha256": registration, "final_reads": len(final), "native_supply": supply, "proofs": proofs}


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("certify", "verify"))
    cli.add_argument("directory", type=Path)
    cli.add_argument("--compiled", type=Path, required=True)
    cli.add_argument("--libcrypto")
    cli.add_argument("--pins", type=Path)
    args = cli.parse_args()
    if args.action == "certify":
        evidence = certify(args.directory, args.compiled, args.libcrypto)
    else:
        need(args.pins is not None, "verify requires separately retained exact head commitments")
        evidence = cold(args.directory, args.pins, args.compiled)
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
