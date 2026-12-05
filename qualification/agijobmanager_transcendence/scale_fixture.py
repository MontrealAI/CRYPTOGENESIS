"""Create the exact V5 Manager in a distinct valueless fee-envelope fixture.

Based on the authenticated R21 fresh fixture at d06f4da7. Only the
explicit native lab endowments and their public receipt are added.
"""

import json
from hashlib import sha256
from pathlib import Path
from subprocess import run

from eth_abi import encode

from cryptogenesis import evolution_constitution, evolution_registry as registry, ledger, sdk, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.submission import transaction_id
from qualification.agijobmanager_head_to_head import native_unchanged as native
from qualification.agijobmanager_head_to_head import native_lifecycle as lifecycle
from qualification.application_portability.manager import manager_constructor_audit as audit
from qualification.checkpoint_sync import state_head
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import batch_campaign, evm, native_sdk, omega_campaign, prague_resources, prague_state_execution
from sovereign_compute.native_campaign import AS_OF
from .native_adapter import enrolled_batch_material

APP_REVISION = audit.RELEASE_COMMIT
UNADAPTED_INPUT = "39cb338237716ab47f998b199abe26623f2f787049976dbffb94de4729dc0e9a"
UNADAPTED_OUTPUT = "f90a00162aedd8f3f591fa19cea7726ff7f01a42d37f7ee433df78245399977c"
MOCK = native.MOCK
MANAGER = native.CONTRACT
OWNER = native.OWNER
ROLES = {"governor": "sponsor-1", "recipient30": "sponsor-2", "recipient10": "sponsor-3",
         "employer": "worker-0", "agent": "worker-1", "reviewer1": "reviewer-0",
         "reviewer2": "reviewer-1", "reviewer3": "reviewer-2"}
REVIEW_DOMAIN = b"SOVEREIGN/producer-acceleration/isolated-constructor/v1\0"
ZERO = "0x" + "0" * 40


def sha(raw):
    return sha256(raw).hexdigest()


def verify_inputs(app, baseline, compiler):
    frozen, _ = lifecycle.references()
    old = lifecycle.checked_json(baseline / "standard-input.json", UNADAPTED_INPUT)
    reference = lifecycle.checked_json(baseline / "standard-output.json", UNADAPTED_OUTPUT)
    if sha(compiler.read_bytes()) != frozen["app"]["compiler"]["linux_amd64_sha256"]:
        raise ValueError("compiler differs from the frozen release")
    original = (app / MANAGER[0]).read_bytes()
    if (sha(original) != audit.RELEASE_SOURCE_SHA256
            or old["sources"][MANAGER[0]]["content"].encode() != original
            or sha(old["sources"][MOCK[0]]["content"].encode()) != frozen["app"]["mock_source_sha256"]):
        raise ValueError("application or mock source differs from the frozen release")
    return old, reference, original


def compile_adapted(request, reference, source, app, compiler, modules, output):
    request["sources"][MANAGER[0]]["content"] = source.decode("utf-8")
    raw_input = canonical(request)
    compiled = run([str(compiler), "--standard-json", "--base-path", str(app),
                    "--include-path", str(modules)], input=raw_input, capture_output=True,
                   check=True, timeout=240)
    result = json.loads(compiled.stdout)
    if any(item["severity"] == "error" for item in result.get("errors", [])):
        raise ValueError("minimal constructor adaptation did not compile")
    actual, expected = result["contracts"], reference["contracts"]
    if actual.keys() != expected.keys():
        raise ValueError("compiled source roster differs")
    for path, contracts in expected.items():
        if actual[path].keys() != contracts.keys():
            raise ValueError("compiled contract roster differs")
        for name, stock in contracts.items():
            proposed = actual[path][name]
            if (proposed["abi"] != stock["abi"]
                    or proposed["evm"]["deployedBytecode"] != stock["evm"]["deployedBytecode"]):
                raise ValueError(f"ABI or deployed template differs for {name}")
            if (path, name) != MANAGER and proposed["evm"]["bytecode"] != stock["evm"]["bytecode"]:
                raise ValueError(f"dependency construction differs for {name}")
    proof = {"adapted_compiler_input_sha256": sha(raw_input),
             "adapted_compiler_output_sha256": sha(compiled.stdout),
             "unadapted_compiler_input_sha256": UNADAPTED_INPUT,
             "unadapted_compiler_output_sha256": UNADAPTED_OUTPUT,
             "runtime_template_abi_and_dependencies_equal": True,
             "compiler_sha256": sha(compiler.read_bytes())}
    wallet.write_json(output / "compiler-proof.json", proof)
    return actual, proof


def create(fixture, code, public, gas):
    chain = fixture.ledger
    terms = native_sdk.proposal(chain, OWNER, "evm_create", {"gas": gas, "value": 0, "data": code})["payload"]
    body = chain.transaction("compute", OWNER, terms, valid_for=1)
    auth = wallet.sign_message(chain.crypto, fixture.keys[OWNER], ledger.tx_message(body))
    if set(auth) != set(ledger.PQ_ONLY_ALGORITHMS):
        raise ValueError("expected dual-PQ deployment authorization")
    packet = ledger.envelope(body, auth)
    fixture.include(packet, timestamp=chain.state["certified_time"]["timestamp"] + 1)
    advanced = fixture.ledger
    wallet.write_json(public / "seals" / f"{advanced.height:08d}.json", fixture.seals.pop())
    identity = transaction_id(packet)
    receipt = advanced.state["compute"]["receipts"][identity]
    if (receipt["status"] != "committed"
            or chain.state["accounts"][OWNER]["balance"] - advanced.state["accounts"][OWNER]["balance"] != receipt["fee"]):
        raise ValueError(f"constructor or native fee reconciliation failed at {advanced.height}")
    address = receipt["evm"]["address"]
    runtime = advanced.state["compute"]["evm"][address]["code"]
    if receipt["evm"]["creation"]["code_commitment"] != evm.code_commitment(runtime):
        raise ValueError("creation receipt does not bind the authenticated runtime")
    return {"height": advanced.height, "transaction": identity, "receipt": receipt,
            "initcode_sha256": sha(bytes.fromhex(code))}, address, runtime


def authorize(fixture, initial, original, freeze_file, token, runtime, public):
    chain = fixture.ledger
    pin = state_head(chain)
    genesis_root = initial.state_commitment()
    governor = chain.state["accounts"][ROLES["governor"]]
    governor_address = "0x" + evm.native_address(governor["compute_id"])
    policy = {"native_chain_id": chain.chain_id, "genesis_state_root": genesis_root,
              "compute_id": governor["compute_id"], "policy": governor["policy"]}
    query = prague_state_execution.query(chain, OWNER, token, evm.code_commitment(runtime),
                                          lifecycle.selector("decimals()"))
    if query["outcome"] != "success" or int(query["output"], 16) != 6:
        raise ValueError("certified mock does not carry the released six decimal units")
    deployment = {"native_chain_id": chain.chain_id, "checkpoint": {k: pin[k] for k in
                  ("height", "block_id", "state_root")}, "address": "0x" + token,
                  "decimals": 6, "runtime_hex": runtime}
    scopes = {"schema": audit.SCOPE_SCHEMA, "environment": "isolated-valueless",
              "native_chain_id": chain.chain_id, "numeric_chain_id": str(int(chain.chain_id[:16], 16)),
              "genesis_state_root": genesis_root, "proposer_controller": "r21-local-valueless-operator",
              "token": {"address": deployment["address"], "decimals": 6, "runtime_sha256": sha(bytes.fromhex(runtime)),
                        "deployment_checkpoint": deployment["checkpoint"],
                        "deployment_evidence_sha256": sha(canonical(deployment))},
              "governor_address": governor_address, "governor_policy_sha256": sha(canonical(policy["policy"])),
              "comparison_freeze_sha256": lifecycle.FREEZE_SHA, "sovereign_revision": native.SOURCE}
    proposal, adapted = audit.build_proposal(original, audit.RELEASE_SOURCE_SHA256, canonical(scopes),
                                             canonical(policy), freeze_file, canonical(deployment))
    review = {"decision": "APPROVE_ISOLATED_TEST_ONLY", "proposal_sha256": sha(canonical(proposal)),
              "approved_source_sha256": sha(adapted), "chain_id": chain.chain_id,
              "independent_review": False, "financial_authority": False}
    reviewer = fixture.keys["constructor-review"]
    message = REVIEW_DOMAIN + canonical(review)
    signatures = wallet.sign_message(chain.crypto, reviewer, message)
    if (set(signatures) != set(ledger.PQ_ONLY_ALGORITHMS)
            or not all(chain.crypto.verify(algorithm, reviewer[algorithm].public_key, signature, message)
                       for algorithm, signature in signatures.items())):
        raise ValueError("fresh constructor approval signatures failed")
    wallet.write_json(public / "constructor-proposal.json", proposal)
    wallet.write_json(public / "constructor-review.json", {**review, "signatures": signatures,
                      "reviewer_policy": ledger.make_policy(reviewer.values()),
                      "custody": "fresh local research keys under common administration"})
    wallet.write_json(public / "constructor-mock-proof.json", native_sdk.record_proof(
        chain, "receipts", wallet.read_json(public / "mock-creation.json")["transaction"]))
    wallet.write_json(public / "constructor-token.json", deployment)
    wallet.write_json(public / "constructor-governor.json", policy)
    return adapted


def scenario_material(crypto, arm, fee_envelope, *, key_for=None, reservation=None):
    """Assemble prospective policy material without signing or writing campaign state."""
    if not arm or not arm.isascii() or not arm.replace("-", "").isalnum():
        raise ValueError("choose an ASCII alphanumeric lab arm")
    if key_for is None:
        crypto, seats, keys, genesis = batch_campaign.material(crypto)
    else:
        crypto, seats, keys, genesis = enrolled_batch_material(crypto, key_for)
    omega_campaign.policies(genesis)
    if reservation is not None:
        genesis["native_compute"]["storage"] = reservation
    genesis["name"] = f"SOVEREIGN R21 fresh isolated producer {arm}"
    endowments = fee_envelope["native_genesis_endowments"]
    if set(endowments) != set(ROLES):
        raise ValueError("fee endowment role roster differs")
    genesis["accounts"][OWNER]["balance"] = 150_000_000
    for role, actor in ROLES.items():
        genesis["accounts"][actor]["balance"] = endowments[role]
    genesis["certified_time"] = {"anchor": AS_OF, "max_clock_error": 2, "max_staleness": 20}
    qualification = digest("r21-frozen-application-fixture-v1", {"freeze_sha256": lifecycle.FREEZE_SHA,
                            "native": native.SOURCE, "arm": arm})
    if key_for is None:
        def key_for(name):
            return wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
    reviewers = {name: key_for(f"evolution-{name}") for name in registry.BASE}
    keys["constructor-review"] = reviewers["evm"]
    genesis[registry.FIELD] = {"constitution": evolution_constitution.pin(),
        "active": {name: registry.descriptor(profile, native.SOURCE, qualification, qualification, qualification)
                   for name, profile in registry.BASE.items()},
        "reviewers": {name: ledger.make_policy(pair.values()) for name, pair in reviewers.items()}}
    return crypto, seats, keys, genesis, reviewers, qualification


def build(public: Path, crypto, arm: str, app: Path, build: Path, compiler: Path, modules: Path, *,
          fee_envelope, key_for=None, reservation=None, expected_genesis=None):
    """Return genesis, signing fixture and role bindings at fresh certified height 15."""
    public.mkdir(mode=0o700)
    (public / "seals").mkdir(mode=0o700)
    app, compiler, modules = (path.resolve(strict=True) for path in (app, compiler, modules))
    request, reference, original = verify_inputs(app, build, compiler)
    crypto, seats, keys, genesis, reviewers, qualification = scenario_material(
        crypto, arm, fee_envelope, key_for=key_for, reservation=reservation)
    if expected_genesis is not None and genesis != expected_genesis:
        raise ValueError("signing handles do not match the exact bound durable genesis")
    initial = StandardNativeLedger(genesis, crypto)
    if "financial_authority" in genesis or initial.quorum != 3 or len(seats) != 4:
        raise ValueError("fixture must use only valueless four-seat authority")
    wallet.write_json(public / "valueless-fee-envelope.json", fee_envelope)
    wallet.write_json(public / "genesis.json", genesis)
    fixture = SealingFixture(initial, seats, keys)
    native.admit(fixture, reviewers["evm"], qualification)
    for height, seal in enumerate(fixture.seals, 1):
        wallet.write_json(public / "seals" / f"{height:08d}.json", seal)
    fixture.seals.clear()
    if fixture.ledger.height != 5 or fixture.ledger.compute_config()["evm"] != prague_state_execution.PROFILE:
        raise ValueError("certified setup did not activate the exact V5 profile")
    mock = reference["contracts"][MOCK[0]][MOCK[1]]["evm"]
    mock_row, token, token_code = create(fixture, mock["bytecode"]["object"], public, 1_500_000)
    if mock["deployedBytecode"]["object"] != token_code:
        raise ValueError("mock runtime differs from frozen compiled artifact")
    wallet.write_json(public / "mock-creation.json", mock_row)
    source = authorize(fixture, initial, original, (lifecycle.DIRECTORY / "freeze.json").read_bytes(),
                       token, token_code, public)
    contracts, proof = compile_adapted(request, reference, source, app, compiler, modules, public)
    rows, libraries = [mock_row], {}

    def deploy(path, name):
        pair = path, name
        if pair not in libraries:
            bytecode = contracts[path][name]["evm"]["bytecode"]
            for child_path, names in sorted(bytecode["linkReferences"].items()):
                for child_name in sorted(names):
                    deploy(child_path, child_name)
            data = native.link(bytecode["object"], bytecode["linkReferences"], libraries)
            row, libraries[pair], _ = create(fixture, data, public, prague_resources.MAX_CREATE_GAS)
            rows.append({"contract": name, **row})

    artifact = contracts[MANAGER[0]][MANAGER[1]]["evm"]
    bytecode = artifact["bytecode"]
    for path, names in sorted(bytecode["linkReferences"].items()):
        for name in sorted(names):
            deploy(path, name)
    accounts = fixture.ledger.state["accounts"]
    address = {role: evm.native_address(accounts[actor]["compute_id"]) for role, actor in ROLES.items()}
    args = encode(["address", "string", "address[2]", "bytes32[4]", "bytes32[2]", "address[2]", "address"],
                  ["0x" + token, "ipfs://", [ZERO, ZERO], [bytes(32)] * 4, [bytes(32)] * 2,
                   ["0x" + address["recipient30"], "0x" + address["recipient10"]], "0x" + address["governor"]])
    initcode = native.link(bytecode["object"], bytecode["linkReferences"], libraries) + args.hex()
    row, manager, runtime = create(fixture, initcode, public, prague_resources.MAX_CREATE_GAS)
    rows.append({"contract": MANAGER[1], **row})
    template = artifact["deployedBytecode"]
    expected = list(native.link(template["object"], template["linkReferences"], libraries))
    for locations in template["immutableReferences"].values():
        for item in locations:
            start, length = item["start"] * 2, item["length"] * 2
            expected[start:start + length] = token.rjust(length, "0")
    terminal = fixture.ledger
    if (runtime != "".join(expected) or terminal.height != 15
            or sdk.native_supply(terminal)["total"] != sdk.native_supply(initial)["total"]):
        raise ValueError("deployed Manager runtime, frozen checkpoint, or native supply differs")
    binding = {"manager": manager, "token": token, "roles": dict(ROLES),
               "code_sha256": {"manager": sha(bytes.fromhex(runtime)), "token": sha(bytes.fromhex(token_code))}}
    wallet.write_json(public / "opening.json", state_head(terminal))
    wallet.write_json(public / "binding.json", binding)
    wallet.write_json(public / "deployment.json", {"arm": arm, "chain_id": terminal.chain_id,
        "scope": "fresh isolated valueless fixture under common administration", "compiler": proof,
        "source_release": APP_REVISION, "application_creation_count": len(rows),
        "genesis_sha256": sha((public / "genesis.json").read_bytes()), "certified_constructors": rows})
    return genesis, fixture, binding
