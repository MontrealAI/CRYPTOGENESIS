"""Check released bytecode and isolated constructor review at a verified opening head."""

from hashlib import sha256

from eth_abi import encode

from cryptogenesis import wallet
from cryptogenesis.codec import canonical
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS, block_id
from cryptogenesis.submission import transaction_id
from qualification.agijobmanager_head_to_head import native_lifecycle as workload, native_unchanged as contracts
from qualification.application_portability.manager import manager_constructor_audit as constructor
from sovereign_compute import evm


RELEASE_INPUT_SHA256 = "39cb338237716ab47f998b199abe26623f2f787049976dbffb94de4729dc0e9a"
RELEASE_OUTPUT_SHA256 = "f90a00162aedd8f3f591fa19cea7726ff7f01a42d37f7ee433df78245399977c"
REVIEW_DOMAIN = b"SOVEREIGN/producer-acceleration/isolated-constructor/v1\0"


def check_deployment(history, binding, public, release_input, release_output):
    """Reconstruct the released runtime from the exact certified deployment sequence."""
    chain = history.ledger
    linked = {}
    artifacts = release_output["contracts"]
    positions = iter(range(6, chain.height + 1))
    receipts = chain.state["compute"]["receipts"]

    def certified_create():
        height = next(positions)
        block = history.read_seal(height)["native_block"]["body"]
        packet, = block["transactions"]
        body = packet["body"]
        receipt = receipts[transaction_id(packet)]
        if (body["actor"] != contracts.OWNER or body["kind"] != "compute"
                or body["payload"]["action"] != "evm_create" or body["payload"]["input"]["value"] != 0
                or set(packet["signatures"]) != set(PQ_ONLY_ALGORITHMS)
                or receipt["status"] != "committed"):
            raise ValueError(f"certified deployed contract differs at h{height}")
        return block, body["payload"]["input"]["data"], receipt["evm"]["address"]

    def artifact(pair):
        return artifacts[pair[0]][pair[1]]["evm"]

    def runtime(address):
        return chain.state["compute"]["evm"][address]["code"]

    def certify_library(path, name):
        pair = path, name
        if pair in linked:
            return
        definition = artifact(pair)["bytecode"]
        references = definition["linkReferences"]
        for dep_path, names in sorted(references.items()):
            for dep_name in sorted(names):
                certify_library(dep_path, dep_name)
        _, bytecode, address = certified_create()
        if bytecode != contracts.link(definition["object"], references, linked):
            raise ValueError(f"certified library creation differs from released {name}")
        linked[pair] = address

    token_block, mock_input, token = certified_create()
    mock = artifact(contracts.MOCK)
    if (token != binding["token"] or mock_input != mock["bytecode"]["object"]
            or runtime(token) != mock["deployedBytecode"]["object"]):
        raise ValueError("certified mock creation differs from the frozen compiler output")

    manager = artifact(contracts.CONTRACT)
    for path, names in sorted(manager["bytecode"]["linkReferences"].items()):
        for name in sorted(names):
            certify_library(path, name)
    _, initializer, manager_address = certified_create()
    zero = "0x" + "00" * 20
    args = ["0x" + token, "ipfs://", [zero, zero], [bytes(32)] * 4, [bytes(32)] * 2]
    accounts = chain.state["accounts"]
    points = {role: "0x" + evm.native_address(accounts[binding["roles"][role]]["compute_id"])
              for role in ("recipient30", "recipient10", "governor")}
    args.extend([[points["recipient30"], points["recipient10"]], points["governor"]])
    encoded = encode(["address", "string", "address[2]", "bytes32[4]", "bytes32[2]", "address[2]", "address"], args)
    deployed = manager["deployedBytecode"]
    expected = list(contracts.link(deployed["object"], deployed["linkReferences"], linked))
    for locations in deployed["immutableReferences"].values():
        for location in locations:
            start, length = location["start"] * 2, location["length"] * 2
            expected[start:start + length] = token.rjust(length, "0")
    manager_runtime = runtime(manager_address)
    if (next(positions, None) is not None or manager_address != binding["manager"]
            or not initializer.endswith(encoded.hex()) or manager_runtime != "".join(expected)):
        raise ValueError("certified Manager runtime or constructor arguments differ from the frozen release")

    proposal = wallet.read_json(public / "constructor-proposal.json")
    review = wallet.read_json(public / "constructor-review.json")
    token_document = {"native_chain_id": chain.chain_id, "address": "0x" + token, "decimals": 6,
                      "checkpoint": {"height": token_block["height"], "block_id": block_id(token_block),
                                     "state_root": token_block["state_root"]}, "runtime_hex": runtime(token)}
    governor = accounts[binding["roles"]["governor"]]
    genesis_root = chain.__class__(chain.genesis, chain.crypto).state_commitment()
    policy = {"native_chain_id": chain.chain_id, "genesis_state_root": genesis_root,
              "compute_id": governor["compute_id"], "policy": governor["policy"]}
    original = release_input["sources"][contracts.CONTRACT[0]]["content"].encode()
    rebuilt, adapted = constructor.build_proposal(original, constructor.RELEASE_SOURCE_SHA256,
        canonical(proposal["scope"]), canonical(policy), (workload.DIRECTORY / "freeze.json").read_bytes(),
        canonical(token_document))
    expected_review = {"decision": "APPROVE_ISOLATED_TEST_ONLY", "proposal_sha256": sha256(canonical(rebuilt)).hexdigest(),
                       "approved_source_sha256": sha256(adapted).hexdigest(), "chain_id": chain.chain_id,
                       "independent_review": False, "financial_authority": False}
    enrolled = chain.genesis["evolution_registry"]["reviewers"]["evm"]
    signatures = review["signatures"]
    message = REVIEW_DOMAIN + canonical(expected_review)
    if (proposal != rebuilt or any(review[key] != value for key, value in expected_review.items())
            or review["reviewer_policy"] != enrolled or set(signatures) != set(PQ_ONLY_ALGORITHMS)
            or not all(chain.crypto.verify(family, enrolled["keys"][family], signature, message)
                       for family, signature in signatures.items())):
        raise ValueError("fresh isolated constructor review does not match its exact deployment binding")
    return {"status": "PASS_EXACT_RELEASE_RUNTIME_AND_LOCAL_REVIEW", "linked_libraries": len(linked),
            "manager_code_bytes": len(manager_runtime) // 2, "manager_runtime_sha256": sha256(bytes.fromhex(manager_runtime)).hexdigest(),
            "exact_local_review_sha256": expected_review["proposal_sha256"]}
