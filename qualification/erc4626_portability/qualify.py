"""Compare actual valueless ERC-4626 journeys and replay both public histories."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import file_digest, sha256
from importlib.util import find_spec
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from zipfile import ZipFile

from eth_hash.auto import keccak

from cryptogenesis import evolution_constitution, evolution_registry as registry, ledger, sdk, wallet
from cryptogenesis.codec import digest
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import batch_campaign, evm, native_sdk, omega_campaign, prague
from sovereign_compute import prague_resource_execution, prague_resources
from sovereign_compute import prague_state_execution, prague_temporal_execution, prague_temporal_intent
from sovereign_compute.native_campaign import AS_OF

from .geth_reference import RPCError, bounded, fixture_genesis, rpc_node, run_cli, submit
from .oracle import expectations


ROOT = Path(__file__).resolve().parent
PLAN_PATH = ROOT / "protocol.json"
ARTIFACTS = {"asset": "QualificationAsset", "vault": "QualificationVault"}
EVENTS = {keccak(signature.encode()).hex(): (signature.split("(")[0], count) for signature, count in (
    ("Transfer(address,address,uint256)", 2), ("Approval(address,address,uint256)", 2),
    ("Deposit(address,address,uint256,uint256)", 2), ("Withdraw(address,address,address,uint256,uint256)", 3),
)}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def hash_file(path):
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def record(path, value):
    with path.open("x", encoding="utf-8") as file:
        json.dump(value, file, sort_keys=True, indent=2)
        file.write("\n")


def words(arguments, addresses):
    return "".join(format(int(addresses[value], 16) if isinstance(value, str) else value, "064x")
                   for value in arguments)


def normalized_logs(logs, addresses):
    roles = {address[2:]: role for role, address in addresses.items()}
    roles["0" * 40] = "zero"
    observations = []
    for log in logs:
        topics = [topic.removeprefix("0x") for topic in log["topics"]]
        name, count = EVENTS[topics[0]]
        data = log["data"].removeprefix("0x")
        require(len(topics) == count + 1 and len(data) % 64 == 0, "unexpected fixture event encoding")
        observations.append([roles[log["address"].removeprefix("0x").lower()], name,
            *(roles[topic[-40:].lower()] for topic in topics[1:]),
            *(int(data[index:index+64], 16) for index in range(0, len(data), 64))])
    return observations


class Audit:
    def __init__(self, compilation, root=ROOT):
        self.root = root
        self.plan_path = root / "protocol.json"
        self.plan = json.loads(self.plan_path.read_bytes())
        require(compilation["protocol_sha256"] == hash_file(self.plan_path)
                and compilation["source_sha256"] == hash_file(root / "QualificationVault.sol")
                and compilation["upstream_commit"] == self.plan["openzeppelin_commit"]
                and compilation["compiler"] == self.plan["compiler"]
                and compilation["settings"]["evmVersion"] == self.plan["evm"], "compiled input identity differs")
        self.artifacts = {name: compilation["artifacts"][value] for name, value in ARTIFACTS.items()}
        self.expected = expectations(self.plan)

    def calldata(self, target, signature, args, addresses):
        artifact = self.artifacts[target]
        selector = artifact["creation"] if signature == "deploy" else artifact["selectors"][signature]
        return selector + words(args, addresses)

    def validate_runtime(self, target, runtime, addresses):
        artifact = self.artifacts[target]
        expected = bytearray.fromhex(artifact["runtime"])
        immutables = {"_asset": int(addresses["asset"], 16), "_underlyingDecimals": self.plan["asset_decimals"]}
        for slot in artifact["immutables"]:
            start, size = slot["start"], slot["length"]
            require(size == 32 and expected[start:start+size] == bytes(size), "invalid immutable template")
            expected[start:start+size] = immutables[slot["variable"]].to_bytes(size, "big")
        require(runtime.removeprefix("0x").lower() == expected.hex(), f"{target} runtime or immutable wiring differs")

    def response(self, case, addresses):
        expected = self.expected[case]
        if expected["error"] is not None:
            signature, *fields = expected["error"]
            return keccak(signature.encode()).hex()[:8] + words(fields, addresses)
        if expected["return"] is not None:
            return words([expected["return"]], addresses)
        return None

    def read_state(self, query, case, addresses):
        observed = {}
        expected = self.expected[case]

        def read(target, signature, args, known):
            response = query(target, self.calldata(target, signature, args, addresses)).removeprefix("0x")
            require(len(response) == 64 and int(response, 16) == known,
                    f"{case}: state read differs at {target}.{signature}")
            observed["/".join((target, signature, *args))] = known

        for owner, amount in expected["asset"].items():
            read("asset", "balanceOf(address)", [owner], amount)
        for owner, amount in expected["shares"].items():
            read("vault", "balanceOf(address)", [owner], amount)
        for owner, amount in expected["asset_allowance"].items():
            read("asset", "allowance(address,address)", [owner, "vault"], amount)
        read("vault", "allowance(address,address)", ["alice", "delegate"], expected["delegated_shares"])
        read("asset", "totalSupply()", [], self.plan["initial_asset_supply"])
        read("vault", "totalSupply()", [], expected["share_supply"])
        read("vault", "totalAssets()", [], expected["asset"]["vault"])
        return observed

    def quote(self, query, case, addresses):
        quote = self.expected[case]["quote"]
        if quote is None:
            return None
        sig, amount, expected = quote
        answer = query("vault", self.calldata("vault", sig, [amount], addresses)).removeprefix("0x")
        require(len(answer) == 64 and int(answer, 16) == expected, f"{case} preview differs")
        return list(quote)

    def effect(self, case, status, logs, response, addresses):
        expected = self.expected[case]
        require(status == expected["status"], f"{case} status differs")
        decoded = normalized_logs(logs, addresses)
        require(decoded == expected["logs"], f"{case} ordered logs differ")
        wanted = self.response(case, addresses)
        if wanted is not None:
            require(response.removeprefix("0x") == wanted, f"{case} return or refusal bytes differ")
        return decoded


def material(audit, backend=None):
    source = audit.plan["native_source"]
    evidence = digest("erc4626-portability-laboratory-v1", hash_file(audit.plan_path))
    return certified_prague_fixture(source, audit.plan["roles"].values(), evidence, backend=backend)


def certified_prague_fixture(source, actors, evidence, *, backend=None, balance_headroom=50_000_000):
    crypto, seats, keys, genesis = batch_campaign.material(StandardCrypto() if backend is None else backend)
    omega_campaign.policies(genesis)
    for actor in actors:
        genesis["accounts"][actor]["balance"] += balance_headroom
    genesis["certified_time"] = {"anchor": AS_OF, "max_clock_error": 2, "max_staleness": 20}
    reviewers = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in registry.BASE}
    genesis[registry.FIELD] = {
        "constitution": evolution_constitution.pin(),
        "active": {name: registry.descriptor(profile, source, evidence, evidence, evidence)
                   for name, profile in registry.BASE.items()},
        "reviewers": {name: ledger.make_policy(pair.values()) for name, pair in reviewers.items()},
    }
    fixture = SealingFixture(StandardNativeLedger(genesis, crypto), seats, keys)
    for profile, specification in ((evm.PROFILE, evm.specification()), (prague.PROFILE, prague.specification()),
                  (prague_resources.PROFILE, prague_resource_execution.specification()),
                  (prague_temporal_intent.PROFILE, prague_temporal_execution.specification()),
                  (prague_state_execution.PROFILE, prague_state_execution.specification())):
        chain = fixture.ledger
        prior = registry.active(chain.state, "evm")
        body = chain.transaction(registry.KIND, "governance", {
            "component": "evm",
            "successor": registry.descriptor(profile, source, prague.dependencies(), specification, evidence),
            "previous": digest("evolution-capability-v1", prior), "constitution": evolution_constitution.pin(),
            "parent": chain.tip, "state_root": chain.state_commitment(), "height": chain.height + 1,
        }, valid_for=1)
        approvals = {name: wallet.sign_message(crypto, keys[name], ledger.tx_message(body))
                     for name in sorted(genesis["governors"])[:chain.quorum]}
        review = wallet.sign_message(crypto, reviewers["evm"], ledger.proof_message(body))
        envelope = ledger.envelope(body, approvals=approvals, proof=review)
        if profile == prague_state_execution.PROFILE:
            fixture.include(envelope, timestamp=AS_OF + 1)
        else:
            fixture.include(envelope)
    require(fixture.ledger.compute_config()["evm"] == prague_state_execution.PROFILE, "V5 admission did not certify")
    return genesis, fixture


def native_query(chain, roles, addresses, target, calldata):
    address = addresses[target][2:]
    commitment = evm.code_commitment(chain._state["compute"]["evm"][address]["code"])
    result = prague_state_execution.query(chain, roles["alice"], address, commitment, calldata)
    require(result["outcome"] == "success", "native view failed")
    return result["output"]


def execute_native(audit, output, *, backend=None):
    genesis, fixture = material(audit, backend)
    public = output / "native-public"
    seals = public / "seals"
    seals.mkdir(parents=True, mode=0o700)
    record(public / "genesis.json", genesis)
    for number, seal in enumerate(fixture.seals, 1):
        record(seals / f"{number:08}.json", seal)
    fixture.seals.clear()
    roles = audit.plan["roles"]
    opening = fixture.ledger
    supply = sdk.native_supply(opening)["total"]
    addresses = {role: "0x" + evm.native_address(opening._state["accounts"][account]["compute_id"])
                 for role, account in roles.items()}
    rows = []
    phases = {label: 0 for label in ("preflight", "native_signing", "signed_certification", "seal_write", "application_readback")}
    started = perf_counter_ns()
    for case, role, target, signature, args, _status in audit.plan["operations"]:
        tick = perf_counter_ns()
        before = fixture.ledger
        quote = audit.quote(lambda t,d: native_query(before, roles, addresses, t,d), case, addresses)
        data = audit.calldata(target, signature, args, addresses)
        create = signature == "deploy"
        action = "evm_create" if create else "evm_call"
        fields = {"data": data, "value": 0, "gas": audit.plan["transaction_gas_limit"]}
        if not create:
            address = addresses[target][2:]
            fields.update(to=address, code=evm.code_commitment(before._state["compute"]["evm"][address]["code"]))
        sender = roles[role]
        payload = native_sdk.proposal(before, sender, action, fields)["payload"]
        body = before.transaction("compute", sender, payload, valid_for=1)
        phases["preflight"] += perf_counter_ns() - tick
        tick = perf_counter_ns()
        signatures = wallet.sign_message(before.crypto, fixture.keys[sender], ledger.tx_message(body))
        require(set(signatures) == set(ledger.PQ_ONLY_ALGORITHMS), "both native signing families are required")
        packet = ledger.envelope(body, signatures)
        phases["native_signing"] += perf_counter_ns() - tick
        tick = perf_counter_ns()
        fixture.include(packet, timestamp=AS_OF + len(rows) + 2)
        phases["signed_certification"] += perf_counter_ns() - tick
        chain = fixture.ledger
        tick = perf_counter_ns()
        record(seals / f"{chain.height:08}.json", fixture.seals.pop())
        phases["seal_write"] += perf_counter_ns() - tick
        tick = perf_counter_ns()
        txid = transaction_id(packet)
        receipt = chain._state["compute"]["receipts"][txid]
        result = receipt["evm"]
        status = int(result["outcome"] == "success")
        if create:
            address = result["address"]
            addresses[target] = "0x" + address
            audit.validate_runtime(target, chain._state["compute"]["evm"][address]["code"], addresses)
        logs = audit.effect(case, status, result["logs"], result["output"], addresses)
        if not status:
            require(before._state["compute"]["evm"] == chain._state["compute"]["evm"], f"{case} changed EVM state")
        account = chain._state["accounts"][sender]
        prior = before._state["accounts"][sender]
        require(account["nonce"] == prior["nonce"] + 1 and prior["balance"] - account["balance"] == receipt["fee"]
                and sdk.native_supply(chain)["total"] == supply, "native authorization fee or conservation differs")
        state = None
        if case in audit.plan["observed_state_at"]:
            state = audit.read_state(lambda t,d: native_query(chain, roles, addresses, t,d), case, addresses)
        if case == "deploy-vault":
            asset = native_query(chain, roles, addresses, "vault", audit.calldata("vault","asset()",[],addresses))
            require(int(asset, 16) == int(addresses["asset"],16), "native vault points at a different asset")
        rows.append({"case": case, "status": status, "quote": quote, "logs": logs, "state": state,
                     "receipt": receipt, "transaction": txid, "checkpoint": state_head(chain)})
        phases["application_readback"] += perf_counter_ns() - tick
    report = {"head": state_head(fixture.ledger), "addresses": addresses, "roles": roles, "rows": rows,
              "supply": supply, "elapsed_ns": perf_counter_ns() - started, "phase_ns": phases,
              "native_profile": prague_state_execution.PROFILE}
    record(public / "report.json", report)
    record(output / "native-recipient-pin.json", report["head"])
    return report


class VerifyOnlyCrypto(StandardCrypto):
    def sign(self, key, message):
        raise PermissionError("keyless archive verification cannot sign")

    def generate(self, algorithm):
        raise PermissionError("keyless archive verification cannot create keys")


def replay_native(audit, output, public, pins, *, libcrypto=None):
    report = json.loads((public / "report.json").read_bytes())
    pin = json.loads(pins.read_bytes())
    require(report["head"] == pin, "retained independent head differs")
    started = perf_counter_ns()
    with closing(NativeHistory(wallet.read_json(public / "genesis.json"), pin["chain_id"],
                               seal_reader(public / "seals"), retain_blocks=False,
                               backend=VerifyOnlyCrypto(memory_library=libcrypto))) as history:
        for entry in report["rows"]:
            checkpoint = entry["checkpoint"]
            history.advance(checkpoint["height"], checkpoint["block_id"])
            chain = history.ledger
            require(state_head(chain) == checkpoint and sdk.native_supply(chain)["total"] == report["supply"],
                    "replayed native checkpoint or supply differs")
            require(chain._state["compute"]["receipts"][entry["transaction"]] == entry["receipt"],
                    "replayed native application receipt differs")
        reads = audit.read_state(lambda t,d: native_query(history.ledger, report["roles"], report["addresses"], t,d),
                                 "redeem-alice", report["addresses"])
        require(state_head(history.ledger) == pin and reads == report["rows"][-1]["state"], "terminal archive differs")
    record(output / "native-keyless.json", {"head": pin, "certificates": pin["height"], "receipts": len(report["rows"]),
                                           "terminal": reads, "elapsed_ns": perf_counter_ns()-started,
                                           "keyless": True})


def geth_query(rpc, sender, addresses, target, data):
    return rpc("eth_call", {"from": sender, "to": addresses[target], "data": "0x" + data}, "latest")


def execute_geth(audit, binary, output):
    with TemporaryDirectory(prefix="geth-producer-", dir=output) as directory:
        temporary = Path(directory)
        data = temporary / "data"
        systems = audit.root / "geth-prague-system-alloc.json"
        require(hash_file(systems) == audit.plan["geth_prague_system_alloc_sha256"], "Geth Prague system allocations differ")
        keys, addresses, genesis = fixture_genesis(binary, data, output, audit.plan["roles"],
                                                  json.loads(systems.read_bytes())["alloc"])
        log = output / "geth-producer.log"
        run_cli(binary, data, log, "init", genesis)
        rows = []
        with rpc_node(binary, data, log, developer=True) as rpc:
            miner, = rpc("eth_accounts")
            require(miner.lower() not in addresses.values(), "developer miner and fixture signers must differ")
            started = perf_counter_ns()
            for case, role, target, signature, args, _status in audit.plan["operations"]:
                query = lambda to, data: geth_query(rpc, addresses[role], addresses, to, data)
                quote = audit.quote(query, case, addresses)
                calldata = audit.calldata(target, signature, args, addresses)
                create = signature == "deploy"
                response = ""
                if not create:
                    try:
                        response = query(target, calldata)
                        require(audit.expected[case]["status"], f"{case} call unexpectedly succeeded")
                    except RPCError as error:
                        require(not audit.expected[case]["status"], str(error))
                        response = error.error["data"]
                sender = addresses[role]
                before = int(rpc("eth_getBalance", sender, "latest"), 16)
                receipt = submit(rpc, sender, keys[role], None if create else addresses[target], calldata,
                                 audit.plan["transaction_gas_limit"])
                status = int(receipt["status"], 16)
                if create:
                    require(status == 1, f"{case} Solidity creation failed on Geth")
                    addresses[target] = receipt["contractAddress"]
                    audit.validate_runtime(target, rpc("eth_getCode", addresses[target], "latest"), addresses)
                logs = audit.effect(case, status, receipt["logs"], response, addresses)
                fee = int(receipt["gasUsed"], 16) * int(receipt["effectiveGasPrice"], 16)
                require(before - int(rpc("eth_getBalance", sender, "latest"), 16) == fee, "Geth gas payment differs")
                state = audit.read_state(query, case, addresses) if case in audit.plan["observed_state_at"] else None
                if case == "deploy-vault":
                    asset = query("vault", audit.calldata("vault", "asset()", [], addresses))
                    require(int(asset, 16) == int(addresses["asset"], 16), "Geth vault points at a different asset")
                rows.append({"case": case, "status": status, "logs": logs, "quote": quote, "state": state,
                             "fee_wei": fee, "receipt": receipt, "return_or_error": response})
                bounded(temporary)
            elapsed = perf_counter_ns() - started
            head = rpc("eth_getBlockByNumber", "latest", False)
            software = rpc("web3_clientVersion")
            require("requestsHash" in head, "missing Prague execution-request commitment")
        archive = output / "geth-history.rlp"
        run_cli(binary, data, log, "export", archive)
        report = {"head": head, "rows": rows, "addresses": addresses, "elapsed_ns": elapsed,
                  "reference": software, "block_archive_sha256": hash_file(archive),
                  "allocated_bytes": bounded(temporary)}
        record(output / "geth-execution.json", report)
    return report


def replay_geth(audit, binary, output):
    report = json.loads((output / "geth-execution.json").read_bytes())
    addresses = report["addresses"]
    archive = output / "geth-history.rlp"
    require(hash_file(archive) == report["block_archive_sha256"], "Geth producer archive differs")
    started = perf_counter_ns()
    with TemporaryDirectory(prefix="geth-receiver-", dir=output) as directory:
        temporary = Path(directory)
        data = temporary / "data"
        log = output / "geth-receiver.log"
        run_cli(binary, data, log, "init", output / "geth-genesis.json")
        run_cli(binary, data, log, "import", archive)
        with rpc_node(binary, data, log, developer=False) as rpc:
            require(rpc("eth_accounts") == [], "Geth receiver contains signing accounts")
            head = rpc("eth_getBlockByNumber", "latest", False)
            for key in ("hash", "stateRoot", "receiptsRoot"):
                require(head[key] == report["head"][key], f"restored Geth {key} differs")
            for entry in report["rows"]:
                receipt = entry["receipt"]
                require(rpc("eth_getTransactionReceipt", receipt["transactionHash"]) == receipt,
                        "restored Geth transaction receipt differs")
            reads = audit.read_state(
                lambda t,d: geth_query(rpc, addresses["alice"], addresses, t,d), "redeem-alice", addresses)
            require(reads == report["rows"][-1]["state"], "restored Geth terminal application differs")
            record(output / "geth-keyless.json", {"head": head, "receipts": len(report["rows"]), "terminal": reads,
                    "elapsed_ns": perf_counter_ns()-started, "allocated_bytes": bounded(temporary), "keyless": True})


def verify_installed_module(wheel, name):
    origin = Path(find_spec(name).origin).resolve()
    require(origin.is_relative_to(Path(sys.prefix).resolve()), f"{name} did not load from the selected environment")
    with ZipFile(wheel) as archive:
        expected = archive.read(name.replace(".", "/") + ".py")
    require(origin.read_bytes() == expected, f"installed {name} differs from the authenticated wheel")


def verify_installation(wheel):
    for name in ("cryptogenesis.ledger", "qualification.native_history", "sovereign_compute.prague_state_execution"):
        verify_installed_module(wheel, name)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("native", "geth", "replay-native", "replay-geth", "compare"))
    for name in ("compiled", "wheel", "geth", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    audit = Audit(json.loads(args.compiled.read_bytes()))
    require(hash_file(args.wheel) == audit.plan["native_wheel_sha256"], "RC.9 wheel digest differs")
    require(hash_file(args.geth) == audit.plan["geth_sha256"], "Geth binary digest differs")
    verify_installation(args.wheel)
    output = args.output.resolve(strict=True)
    if args.mode == "native":
        execute_native(audit, output)
    elif args.mode == "geth":
        execute_geth(audit, args.geth, output)
    elif args.mode == "replay-native":
        replay_native(audit, output, output / "native-public", output / "native-recipient-pin.json")
    elif args.mode == "replay-geth":
        replay_geth(audit, args.geth, output)
    else:
        native = json.loads((output / "native-public/report.json").read_bytes())
        geth = json.loads((output / "geth-execution.json").read_bytes())
        cold_native = json.loads((output / "native-keyless.json").read_bytes())
        cold_geth = json.loads((output / "geth-keyless.json").read_bytes())
        gas = []
        for left, right in zip(native["rows"], geth["rows"], strict=True):
            for key in ("case", "status", "logs", "quote", "state"):
                require(left[key] == right[key], f"{left['case']} differs across engines in {key}")
            gas.append({"case": left["case"], "native_evm_gas": left["receipt"]["evm"]["gas_used"],
                        "geth_transaction_gas": int(right["receipt"]["gasUsed"], 16)})
        require(cold_native["terminal"] == cold_geth["terminal"], "two keyless restorations disagree")
        require(cold_native["receipts"] == cold_geth["receipts"] == len(gas), "cold replay omitted transactions")
        fields = ("case", "status", "logs", "quote", "state")
        record(output / "matched-result.json", {
            "schema": "sovereign.erc4626-composability/v1", "decision": "PASS_REGISTERED_VALUELESS_CASES",
            "protocol_sha256": hash_file(PLAN_PATH), "compile_sha256": hash_file(args.compiled),
            "harness_files": {name: hash_file(ROOT / name) for name in (
                "QualificationVault.sol", "protocol.json", "compile.cjs", "oracle.py", "geth_reference.py", "qualify.py",
                "geth-prague-system-alloc.json")},
            "source": subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
            "rc9_source": audit.plan["native_source"], "wheel_sha256": audit.plan["native_wheel_sha256"],
            "geth_commit": audit.plan["geth_commit"], "geth_sha256": audit.plan["geth_sha256"],
            "matched_effects": [{key: row[key] for key in fields} for row in native["rows"]],
            "native_certificates": cold_native["certificates"], "geth_restored_receipts": cold_geth["receipts"],
            "gas_observations": gas, "native_wall_ns": native["elapsed_ns"], "geth_wall_ns": geth["elapsed_ns"],
            "geth_max_allocated_bytes": max(geth["allocated_bytes"], cold_geth["allocated_bytes"]),
            "scope": "Equivalent registered ERC-4626 effects, address relocation and separate signing. "
                     "Native gas and full Geth receipt gas use different boundaries. Local single-administration "
                     "fixtures and no real assets, distributed superiority, or production acceptance.",
        })
        print(f"Matched {len(gas)} signed operations with keyless restoration on both engines.")


if __name__ == "__main__":
    main()
