"""Rebuild the fresh Manager constructor proof using public certificates and stock verification."""

from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from eth_abi import encode

from cryptogenesis import evolution_registry, ledger, sdk, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from qualification.agijobmanager_head_to_head import native_lifecycle as lifecycle
from qualification.agijobmanager_head_to_head import native_unchanged as native
from qualification.application_portability.manager import manager_constructor_audit as audit
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from sovereign_compute import evm, native_sdk, prague_resources, prague_state_execution

from fresh_fixture import (APP_REVISION, MANAGER, MOCK, OWNER, REVIEW_DOMAIN, ROLES, ZERO,
                           compile_adapted, sha, verify_inputs)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def document(root, name):
    return wallet.read_json(root / (name + ".json"))


def contract_code(history, address):
    return history.ledger.state["compute"]["evm"][address]["code"]


def creation(history, height, gas, data):
    (packet,) = history.read_seal(height)["native_block"]["body"]["transactions"]
    body = packet["body"]
    require(body["actor"] == OWNER and body["kind"] == "compute" and
            body["payload"]["action"] == "evm_create" and
            body["payload"]["input"] == {"gas": gas, "value": 0, "data": data,
                                        "runtime": prague_state_execution.PROFILE} and
            set(packet["signatures"]) == set(ledger.PQ_ONLY_ALGORITHMS),
            f"certified CREATE differs from the exact compiled input at height {height}")
    txid = transaction_id(packet)
    receipt = history.ledger.state["compute"]["receipts"][txid]
    require(receipt["status"] == "committed" and receipt["evm_profile"] == prague_state_execution.PROFILE,
            f"receipt at height {height} does not commit under the frozen V5 profile")
    address = receipt["evm"]["address"]
    runtime = contract_code(history, address)
    require(receipt["evm"]["creation"]["code_commitment"] == evm.code_commitment(runtime), "runtime receipt mismatch")
    return txid, receipt, address, runtime


def certify_scope(root, history, genesis_root, supply, mock):
    chain = history.ledger
    require(chain.height == 6, "constructor approval must precede every Manager library")
    token_id, token_receipt, token, token_runtime = creation(history, 6, 1_500_000, mock["bytecode"]["object"])
    require(token_runtime == mock["deployedBytecode"]["object"] and
            set(chain.state["compute"]["evm"]) == {token} and sdk.native_supply(chain)["total"] == supply,
            "certified predecessor does not contain only the frozen mock runtime")
    proof = document(root, "constructor-mock-proof")
    require(native_sdk.verify_record_proof(proof, chain.state_commitment(), "receipts", token_id) == token_receipt,
            "mock-token proof disagrees with the independently verified h6 record")
    token_record = document(root, "constructor-token")
    require(token_record == {"native_chain_id": chain.chain_id, "checkpoint": {
            "height": 6, "block_id": chain.tip, "state_root": chain.state_commitment()},
            "address": "0x" + token, "decimals": 6, "runtime_hex": token_runtime},
            "constructor-token attestation differs from certified state")
    account = chain.state["accounts"][ROLES["governor"]]
    governor_record = document(root, "constructor-governor")
    require(governor_record == {"native_chain_id": chain.chain_id, "genesis_state_root": genesis_root,
            "compute_id": account["compute_id"], "policy": account["policy"]},
            "application governor proof differs from certified authorization")
    return token, token_runtime, token_record, governor_record


def rebuild_approval(root, history, proposal, original, token_record, governor_record):
    chain = history.ledger
    scope = proposal["scope"]
    token_scope = scope["token"]
    require(scope["native_chain_id"] == chain.chain_id and scope["sovereign_revision"] == native.SOURCE and
            scope["comparison_freeze_sha256"] == lifecycle.FREEZE_SHA and
            token_scope["runtime_sha256"] == sha(bytes.fromhex(token_record["runtime_hex"])),
            "approval scope differs from the exact freeze or certified token")
    expected, adapted = audit.build_proposal(original, audit.RELEASE_SOURCE_SHA256, canonical(scope),
        canonical(governor_record), (lifecycle.DIRECTORY / "freeze.json").read_bytes(), canonical(token_record))
    require(expected == proposal, "constructor proposal cannot be rebuilt byte for byte")
    review = document(root, "constructor-review")
    approval = {"decision": "APPROVE_ISOLATED_TEST_ONLY", "proposal_sha256": sha(canonical(proposal)),
                "approved_source_sha256": sha(adapted), "chain_id": chain.chain_id,
                "independent_review": False, "financial_authority": False}
    require(all(review.get(k) == v for k, v in approval.items()), "fresh review does not bind the exact constructor")
    policy = chain.genesis[evolution_registry.FIELD]["reviewers"]["evm"]
    keys, signatures = policy["keys"], review["signatures"]
    message = REVIEW_DOMAIN + canonical(approval)
    require(policy == review["reviewer_policy"] and policy["threshold"] == 2 and
            set(keys) == set(signatures) == set(ledger.PQ_ONLY_ALGORITHMS) and
            all(chain.crypto.verify(kind, keys[kind], sig, message) for kind, sig in signatures.items()),
            "fresh approval lacks both signatures from the certified local research role")
    return adapted


def verify_deployment(history, contracts, token, binding):
    addresses = {}
    constructors = [6]

    def library(path, name):
        pair = path, name
        if pair in addresses:
            return
        bc = contracts[path][name]["evm"]["bytecode"]
        for source, refs in sorted(bc["linkReferences"].items()):
            for child in sorted(refs):
                library(source, child)
        height = constructors[-1] + 1
        data = native.link(bc["object"], bc["linkReferences"], addresses)
        _, _, addresses[pair], _ = creation(history, height, prague_resources.MAX_CREATE_GAS, data)
        constructors.append(height)

    artifact = contracts[MANAGER[0]][MANAGER[1]]["evm"]
    bc = artifact["bytecode"]
    for path, refs in sorted(bc["linkReferences"].items()):
        for name in sorted(refs):
            library(path, name)
    accounts = history.ledger.state["accounts"]
    addresses_by_role = {role: "0x" + evm.native_address(accounts[name]["compute_id"])
                         for role, name in ROLES.items()}
    args = encode(["address", "string", "address[2]", "bytes32[4]", "bytes32[2]", "address[2]", "address"],
        ["0x" + token, "ipfs://", [ZERO, ZERO], [bytes(32)] * 4, [bytes(32)] * 2,
         [addresses_by_role["recipient30"], addresses_by_role["recipient10"]], addresses_by_role["governor"]])
    initcode = native.link(bc["object"], bc["linkReferences"], addresses) + args.hex()
    require(constructors[-1] + 1 == history.ledger.height == 15, "compiled dependency order or count differs")
    _, _, manager, runtime = creation(history, 15, prague_resources.MAX_CREATE_GAS, initcode)
    deployed = artifact["deployedBytecode"]
    expected = list(native.link(deployed["object"], deployed["linkReferences"], addresses))
    for locations in deployed["immutableReferences"].values():
        for item in locations:
            offset, width = item["start"] * 2, item["length"] * 2
            expected[offset:offset + width] = token.rjust(width, "0")
    require(runtime == "".join(expected) and binding == {
        "manager": manager, "token": token, "roles": ROLES,
        "code_sha256": {"manager": sha(bytes.fromhex(runtime)), "token": sha(bytes.fromhex(contract_code(history, token)))}
    }, "deployed Manager runtime or independently pinned roles differ")


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("history", "app", "build", "compiler", "modules", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--opening-sha256", required=True)
    parser.add_argument("--binding-sha256", required=True)
    args = parser.parse_args()
    root = args.history
    opening = lifecycle.checked_json(root / "opening.json", args.opening_sha256)
    binding = lifecycle.checked_json(root / "binding.json", args.binding_sha256)
    request, reference, original = verify_inputs(args.app, args.build, args.compiler)
    genesis = document(root, "genesis")
    proposal = document(root, "constructor-proposal")
    require("financial_authority" not in genesis and opening["height"] == 15, "fixture must be valueless")
    with closing(NativeHistory(genesis, opening["chain_id"], seal_reader(root / "seals"),
                               retain_blocks=False)) as history:
        genesis_root = history.ledger.state_commitment()
        supply = sdk.native_supply(history.ledger)["total"]
        h6 = proposal["scope"]["token"]["deployment_checkpoint"]
        history.advance(6, h6["block_id"])
        token, _, token_record, governor_record = certify_scope(
            root, history, genesis_root, supply, reference["contracts"][MOCK[0]][MOCK[1]]["evm"])
        adapted = rebuild_approval(root, history, proposal, original, token_record, governor_record)
        with TemporaryDirectory(prefix="r21-constructor-verify-") as temporary:
            contracts, compiler_proof = compile_adapted(request, reference, adapted, args.app.resolve(),
                args.compiler.resolve(), args.modules.resolve(), Path(temporary))
        require(compiler_proof == document(root, "compiler-proof"), "isolated compiler rebuild differs")
        history.advance(15, opening["block_id"])
        require(state_head(history.ledger) == opening and sdk.native_supply(history.ledger)["total"] == supply,
                "checkpoint or native supply differs after deployment")
        verify_deployment(history, contracts, token, binding)
    report = {"status": "PASS_FRESH_PUBLIC_CONSTRUCTOR_REBUILD", "source_release": APP_REVISION,
              "scope": "stock keyless verifier, fresh isolated valueless test, common administration",
              "independent_external_review": False, "opening": opening,
              "constructor_proposal_sha256": sha(canonical(proposal)), "binding": binding,
              "compiler_proof": compiler_proof, "verified_certificates": 15, "verified_creations": 10}
    wallet.write_json(args.output, report)
    print(report["status"])


if __name__ == "__main__":
    main()
