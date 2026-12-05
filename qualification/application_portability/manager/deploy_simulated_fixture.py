"""Deploy the approved-in-simulation constructor on the exact disposable h6 fixture."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import shutil
import time

from eth_abi import encode
from eth_utils import keccak

from cryptogenesis import ledger, sdk, wallet
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.wallet_journey import SealingFixture
from sovereign_compute import evm, native_sdk, prague_resources, prague_state_execution
from manager_constructor_audit import canonical, build_proposal, verify_approval

CHAIN = "4071bf60256d9e6253aeb36d43edc577715a4432020f497003a3e307859c8ce24992ec6677ef97fb2346be23999a865e:16f4cf66896b370b3ae84d2890c0ce290dcc939b9964d467ff2b073310393ef0dcef0dd1f6b1ab99b41572690d742e02"
OPENING_SHA = "3e7fe1e53985ac42e9eb1c56700aec7d2681287fea06866b071df1a08f477345"
PROPOSAL = "80f0c07aa849a81c72c432b78194572bb63a0f3be8fb025705225c0d3eda8442"
UNCHANGED_BUILD = "f90a00162aedd8f3f591fa19cea7726ff7f01a42d37f7ee433df78245399977c"
CONTRACT = ("contracts/AGIJobManager.sol", "AGIJobManager")
ZERO = "0x" + "0" * 40


def digest(raw):
    return sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def linked(template, references, libraries):
    result = list(template)
    for source, names in references.items():
        for name, positions in names.items():
            address = libraries[source, name]
            for item in positions:
                require(item["length"] == 20, "unexpected library relocation width")
                offset = 2 * item["start"]
                result[offset:offset + 40] = address
    return "".join(result)


def compare_builds(args, approved_source):
    old_input = json.loads((args.unchanged / "standard-input.json").read_bytes())
    new_input = json.loads((args.adapted / "standard-input.json").read_bytes())
    old_input["sources"][CONTRACT[0]]["content"] = approved_source.decode("utf-8")
    require(old_input == new_input, "adapted compiler input differs beyond the approved source bytes")
    ordinary_raw = (args.unchanged / "standard-output.json").read_bytes()
    require(digest(ordinary_raw) == UNCHANGED_BUILD, "frozen compiler output changed")
    adapted_raw = (args.adapted / "standard-output.json").read_bytes()
    adapted = json.loads(adapted_raw)
    require(not any(item["severity"] == "error" for item in adapted.get("errors", [])), "adapted build failed")
    a, b = adapted["contracts"], json.loads(ordinary_raw)["contracts"]
    require(a.keys() == b.keys(), "compiled source roster changed")
    for source, modules in b.items():
        require(a[source].keys() == modules.keys(), f"compiled contracts changed at {source}")
        for name, artifact in modules.items():
            actual = a[source][name]
            require(artifact["abi"] == actual["abi"] and
                    artifact["evm"]["deployedBytecode"] == actual["evm"]["deployedBytecode"],
                    f"ABI or deployed template differs for {name}")
            if (source, name) != CONTRACT:
                require(artifact["evm"]["bytecode"] == actual["evm"]["bytecode"],
                        f"related constructor differs for {name}")
    return a, digest(adapted_raw)


def approved(args):
    read = args.review_inputs
    review = args.simulated_review
    from manager_constructor_audit import RELEASE_SOURCE_SHA256

    proposal, candidate = build_proposal(
        args.source.read_bytes(), RELEASE_SOURCE_SHA256, (read / "pins.json").read_bytes(),
        (read / "governor.json").read_bytes(), (read / "comparison-freeze.json").read_bytes(),
        (read / "token-deployment.json").read_bytes(),
    )
    require(digest(canonical(proposal)) == PROPOSAL and proposal["scope"]["native_chain_id"] == CHAIN,
            "this simulation authorizes only the exact staged proposal")
    require((read / "proposal.json").read_bytes() == canonical(proposal) + b"\n", "proposal file changed")
    receipt = verify_approval(proposal, (review / "review-policy.json").read_bytes(),
                              (review / "review-policy.sha256.txt").read_text().strip(),
                              (review / "reviewer.der").read_bytes(), (review / "approval.sig").read_bytes())
    require(not receipt["native_governance_credit"] and not receipt["deployment_authorized"],
            "review record exceeds the isolated build scope")
    return proposal, candidate, receipt


def perform(args):
    start = time.monotonic()
    proposal, source, review = approved(args)
    contracts, build_sha = compare_builds(args, source)
    public = args.public
    head_raw = (public / "head.json").read_bytes()
    require(digest(head_raw) == OPENING_SHA, "fixture opening checkpoint changed")
    opening = json.loads(head_raw)
    roles = wallet.read_json(public / "roles.json")
    genesis = wallet.read_json(public / "genesis.json")
    require(opening["chain_id"] == CHAIN and opening["height"] == 6 and "financial_authority" not in genesis,
            "simulation requires the retained zero-value research fixture")
    if not args.output.exists():
        args.output.mkdir(mode=0o700)
        (args.output / "seals").mkdir(mode=0o700)
        shutil.copyfile(public / "genesis.json", args.output / "genesis.json")
        for height in range(1, opening["height"] + 1):
            name = f"{height:08d}.json"
            shutil.copyfile(public / "seals" / name, args.output / "seals" / name)
    require(not (args.output / "deployment.json").exists(), "the exact deployment already completed")
    require((args.output / "genesis.json").read_bytes() == (public / "genesis.json").read_bytes(),
            "retained genesis differs")
    for height in range(1, opening["height"] + 1):
        name = f"{height:08d}.json"
        require((args.output / "seals" / name).read_bytes() == (public / "seals" / name).read_bytes(),
                "retained opening seal differs")
    journal = args.output / "deployment-steps"
    journal.mkdir(exist_ok=True)
    read_seal = seal_reader(args.output / "seals")
    names = sorted(item.name for item in (args.output / "seals").iterdir())
    require(names == [f"{h:08d}.json" for h in range(1, len(names) + 1)] and 6 <= len(names) <= 15,
            "unexpected certificate roster for the disposable deployment")
    retained_height = len(names)

    with closing(NativeHistory(genesis, CHAIN, read_seal, retain_blocks=False)) as history:
        initial, _ = history.advance(opening["height"], opening["block_id"])
        require(state_head(initial) == opening, "restored opening state differs")
        token = proposal["scope"]["token"]["address"][2:]
        token_code = initial.state["compute"]["evm"][token]["code"]
        require(digest(bytes.fromhex(token_code)) == proposal["scope"]["token"]["runtime_sha256"],
                "authenticated deployed mock token differs")
        actor = roles["owner"]["native_account"]
        seats = tuple(sorted(initial.state["validators"]))
        material = {name: wallet.load_wallet(args.disposable_material / (name + ".wallet.json"), initial.crypto)
                    for name in (*seats, actor)}
        for name in (*seats, actor):
            expected = (initial.state["validators"][name] if name in seats
                        else initial.state["accounts"][name]["policy"])
            require(ledger.make_policy(material[name].values()) == expected, f"fixture policy mismatch for {name}")
        retained = read_seal(retained_height)["native_block"]["body"]
        restored, _ = history.advance(retained_height, ledger.block_id(retained))
        simulation = SealingFixture(restored, seats, material)
        libraries, rows = {}, []

        def certified_create(contract, data):
            height = opening["height"] + len(rows) + 1
            if height <= retained_height:
                (envelope,) = read_seal(height)["native_block"]["body"]["transactions"]
                body = envelope["body"]
                inputs = body["payload"]["input"]
                require(body["actor"] == actor and body["payload"]["action"] == "evm_create"
                        and inputs["data"] == data and inputs["gas"] == prague_resources.MAX_CREATE_GAS
                        and inputs["value"] == 0, "retained deployment differs from the exact next CREATE")
                chain = restored
            else:
                prior = simulation.ledger
                require(prior.height + 1 == height, "attempt to rewrite existing settlement history")
                prepared = native_sdk.proposal(prior, actor, "evm_create",
                                               {"gas": prague_resources.MAX_CREATE_GAS, "data": data, "value": 0})["payload"]
                body = prior.transaction("compute", actor, prepared, valid_for=1)
                envelope = ledger.envelope(body, wallet.sign_message(prior.crypto, material[actor], ledger.tx_message(body)))
                timestamp = prior.state["certified_time"]["timestamp"] + 1
                simulation.include(envelope, timestamp=timestamp)
                chain = simulation.ledger
                wallet.write_json(args.output / "seals" / f"{height:08d}.json", simulation.seals[-1])
            txid = transaction_id(envelope)
            receipt = chain.state["compute"]["receipts"][txid]
            row = {"contract": contract, "height": height, "transaction": txid, "receipt": receipt,
                   "initcode_sha256": digest(bytes.fromhex(data))}
            rows.append(row)
            step = journal / f"{height:08d}.json"
            if step.exists():
                require(wallet.read_json(step) == row, "retained journal entry differs")
            else:
                wallet.write_json(step, row)
            require(receipt["status"] == "committed", f"certified CREATE refused: {contract}")
            return receipt["evm"]["address"]

        def deploy_library(source_path, name):
            pair = (source_path, name)
            if pair not in libraries:
                artifact = contracts[source_path][name]["evm"]["bytecode"]
                for subpath, references in sorted(artifact["linkReferences"].items()):
                    for child in sorted(references):
                        deploy_library(subpath, child)
                data = linked(artifact["object"], artifact["linkReferences"], libraries)
                libraries[pair] = certified_create(name, data)

        manager = contracts[CONTRACT[0]][CONTRACT[1]]["evm"]
        for path, refs in sorted(manager["bytecode"]["linkReferences"].items()):
            for name in sorted(refs):
                deploy_library(path, name)
        expected_governor = proposal["scope"]["governor_address"]
        require(expected_governor == "0x" + roles["governor"]["address"], "application governor identity differs")
        parameters = encode(
            ["address", "string", "address[2]", "bytes32[4]", "bytes32[2]", "address[2]", "address"],
            ["0x" + token, "ipfs://", [ZERO, ZERO], [bytes(32)] * 4, [bytes(32)] * 2,
             ["0x" + roles["recipient30"]["address"], "0x" + roles["recipient10"]["address"]], expected_governor],
        )
        creation = linked(manager["bytecode"]["object"], manager["bytecode"]["linkReferences"], libraries)
        address = certified_create(CONTRACT[1], creation + parameters.hex())
        chain = simulation.ledger
        runtime_record = manager["deployedBytecode"]
        expected_code = list(linked(runtime_record["object"], runtime_record["linkReferences"], libraries))
        for positions in runtime_record["immutableReferences"].values():
            for relocation in positions:
                width = 2 * relocation["length"]
                offset = 2 * relocation["start"]
                expected_code[offset:offset + width] = token.rjust(width, "0")
        actual = chain.state["compute"]["evm"][address]["code"]
        require(actual == "".join(expected_code), "deployed Manager runtime differs from the verified template")
        for method, wanted in (("owner()", expected_governor), ("usdcToken()", "0x" + token)):
            outcome = prague_state_execution.query(chain, actor, address, evm.code_commitment(actual),
                                                  keccak(text=method)[:4].hex())
            require(outcome["outcome"] == "success" and "0x" + outcome["output"][-40:] == wanted,
                    f"deployed Manager has wrong {method}")
        require(sdk.native_supply(chain)["total"] == sdk.native_supply(initial)["total"], "native supply changed")
        pin = state_head(chain)
        binding = {
            "manager": address, "token": token,
            "roles": {role: row["native_account"] for role, row in roles.items() if role != "owner"},
            "code_sha256": {"manager": digest(bytes.fromhex(actual)), "token": digest(bytes.fromhex(token_code))},
        }
        wallet.write_json(args.output / "deployment-steps.json", rows)
        wallet.write_json(args.output / "opening.json", pin)
        wallet.write_json(args.output / "binding.json", binding)
        result = {"status": "PASS_DISPOSABLE_ADAPTED_MANAGER_DEPLOYMENT",
                  "scope": "valueless fixture, simulated separate review role, common administration",
                  "independent_review": False, "proposal_sha256": PROPOSAL, "build_output_sha256": build_sha,
                  "adapted_source_sha256": digest(source), "identical_runtime_template_and_abi": True,
                  "first_checkpoint": opening, "post_deployment_checkpoint": pin,
                  "contract_creation_count": len(rows), "retained_prefix_height": retained_height, "deployment_wall_ns": int((time.monotonic() - start) * 1e9)}
        wallet.write_json(args.output / "deployment.json", result)
        print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for option in ("source", "review-inputs", "simulated-review", "public", "unchanged", "adapted",
                   "disposable-material", "output"):
        parser.add_argument("--" + option, type=Path, required=True)
    perform(parser.parse_args())
