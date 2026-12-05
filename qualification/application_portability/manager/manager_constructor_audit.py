"""Prepare and independently approve an offline AGIJobManager constructor proposal."""

from argparse import ArgumentParser
from difflib import unified_diff
from hashlib import sha256
import json
from pathlib import Path
import re
from subprocess import run
from tempfile import TemporaryDirectory


RELEASE_COMMIT = "5d5670df9dbbc79da115e0a44b71989f34df58c1"
RELEASE_SOURCE_SHA256 = "3c0cfc462cc815bd8a432243c221eb6fd210880ec6178509a489265db18f7962"
RELEASE_CHAINS = frozenset((1, 1337, 31337, 11155111))
FALLBACK = (
    b"        } else if (block.chainid != 1337 && block.chainid != 31337) {\n"
    b"            revert InvalidParameters();\n"
    b"        }"
)
CONSTRUCTOR_START = b"\n    constructor("
CONSTRUCTOR_END = b"\n    modifier onlyModerator()"
KEY_PREFIX = bytes.fromhex("302a300506032b6570032100")
APPROVAL_DOMAIN = b"SOVEREIGN/AGIJobManager/v1.20.2/isolated-constructor-approval/v1\0"
SCOPE_SCHEMA = "sovereign.agijobmanager.isolated-constructor-scope.v1"
PROPOSAL_SCHEMA = "sovereign.agijobmanager.isolated-constructor-proposal.v1"
POLICY_SCHEMA = "sovereign.agijobmanager.isolated-constructor-review-policy.v1"
APPROVAL_SCHEMA = "sovereign.agijobmanager.isolated-constructor-approval.v1"
CONTROLLER = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}")
HASH = re.compile(r"[0-9a-f]{64}")
REVISION = re.compile(r"[0-9a-f]{40}")
COMMITMENT = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")
ADDRESS = re.compile(r"0x[0-9a-f]{40}")
NATIVE_ADDRESS_PREFIX = "0x" + "ff" * 11 + "01"
PQ_FAMILIES = frozenset(("ml-dsa-65", "slh-dsa-sha2-128f"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def canonical(document):
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def data_from(path, *, limit=1_048_576):
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    require(0 < len(raw) <= limit, f"empty or oversized input {path.name}")
    return raw


def fields(value, names, label):
    require(type(value) is dict and value.keys() == set(names), f"{label} fields differ")
    return value


def parse(raw):
    def pairs(items):
        decoded = {}
        for key, value in items:
            require(key not in decoded, "duplicate JSON field")
            decoded[key] = value
        return decoded

    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs)


def matching(pattern, value):
    return type(value) is str and pattern.fullmatch(value) is not None


def scope_from(raw):
    scope = fields(parse(raw), ("schema", "environment", "native_chain_id", "numeric_chain_id",
                               "genesis_state_root", "proposer_controller", "token", "governor_address",
                               "governor_policy_sha256", "comparison_freeze_sha256", "sovereign_revision"), "scope")
    token = fields(scope["token"], ("address", "decimals", "runtime_sha256", "deployment_checkpoint",
                                    "deployment_evidence_sha256"), "mock token")
    checkpoint = fields(token["deployment_checkpoint"], ("height", "block_id", "state_root"), "deployment checkpoint")
    require(scope["schema"] == SCOPE_SCHEMA and scope["environment"] == "isolated-valueless",
            "scope must name an isolated valueless environment")
    require(matching(COMMITMENT, scope["native_chain_id"]) and matching(COMMITMENT, scope["genesis_state_root"]),
            "exact native chain and genesis commitments are required")
    chain = int(scope["native_chain_id"][:16], 16)
    require(chain and chain not in RELEASE_CHAINS and scope["numeric_chain_id"] == str(chain),
            "numeric chain pin differs, is zero or already has an upstream rule")
    require(matching(CONTROLLER, scope["proposer_controller"]), "proposer controller is missing")
    governor = scope["governor_address"]
    require(matching(ADDRESS, governor) and governor.startswith(NATIVE_ADDRESS_PREFIX)
            and int(governor[len(NATIVE_ADDRESS_PREFIX):], 16) > 0 and governor != token["address"],
            "governor must be a nonzero native account address distinct from the mock token")
    require(matching(HASH, scope["governor_policy_sha256"]) and matching(HASH, scope["comparison_freeze_sha256"])
            and matching(REVISION, scope["sovereign_revision"]),
            "governor policy, comparison freeze and SOVEREIGN revision pins are required")
    require(matching(ADDRESS, token["address"]) and int(token["address"], 16) != 0
            and type(token["decimals"]) is int and token["decimals"] == 6
            and matching(HASH, token["runtime_sha256"]),
            "exact nonzero mock address, six decimals and runtime digest are required")
    require(type(checkpoint["height"]) is int and checkpoint["height"] > 0
            and matching(COMMITMENT, checkpoint["block_id"]) and matching(COMMITMENT, checkpoint["state_root"])
            and matching(HASH, token["deployment_evidence_sha256"]), "retained mock deployment evidence is required")
    return scope


def bound_evidence(scope, governor_raw, freeze_raw, deployment_raw):
    governor = fields(parse(governor_raw), ("native_chain_id", "genesis_state_root", "compute_id", "policy"),
                      "governor public account")
    policy = fields(governor["policy"], ("version", "threshold", "keys"), "governor public policy")
    keys = fields(policy["keys"], PQ_FAMILIES, "governor public keys")
    compute_id = int(scope["governor_address"][len(NATIVE_ADDRESS_PREFIX):], 16)
    require(governor["native_chain_id"] == scope["native_chain_id"]
            and governor["genesis_state_root"] == scope["genesis_state_root"]
            and type(governor["compute_id"]) is int and governor["compute_id"] == compute_id,
            "governor public account does not match the chain, genesis and native address")
    require(type(policy["version"]) is int and policy["version"] > 0
            and type(policy["threshold"]) is int and policy["threshold"] == 2
            and all(type(value) is str and value for value in keys.values())
            and digest(canonical(policy)) == scope["governor_policy_sha256"],
            "governor public policy does not match the pinned native dual-PQ policy")
    require(digest(freeze_raw) == scope["comparison_freeze_sha256"], "comparison freeze differs from the pin")
    token = scope["token"]
    require(digest(deployment_raw) == token["deployment_evidence_sha256"], "mock deployment evidence differs from the pin")
    deployment = fields(parse(deployment_raw), ("native_chain_id", "checkpoint", "address", "decimals", "runtime_hex"),
                        "mock deployment readback")
    runtime = deployment["runtime_hex"]
    require(type(runtime) is str and 2 <= len(runtime) <= 49_152 and len(runtime) % 2 == 0
            and re.fullmatch(r"[0-9a-f]+", runtime) is not None, "invalid mock runtime bytes")
    require(deployment["native_chain_id"] == scope["native_chain_id"]
            and canonical(deployment["checkpoint"]) == canonical(token["deployment_checkpoint"])
            and deployment["address"] == token["address"] and type(deployment["decimals"]) is int
            and deployment["decimals"] == token["decimals"] and digest(bytes.fromhex(runtime)) == token["runtime_sha256"],
            "mock deployment readback does not match its pinned chain, checkpoint, address, decimals and runtime")
    return {"governor_public_record_sha256": digest(governor_raw),
            "comparison_freeze_sha256": digest(freeze_raw), "mock_deployment_evidence_sha256": digest(deployment_raw)}


def build_proposal(original, source_pin, pins, governor, freeze, deployment):
    require(source_pin == RELEASE_SOURCE_SHA256 and digest(original) == source_pin,
            "Solidity bytes differ from the pinned AGIJobManager v1.20.2 release")
    scope = scope_from(pins)
    evidence = bound_evidence(scope, governor, freeze, deployment)
    require(original.count(CONSTRUCTOR_START) == original.count(CONSTRUCTOR_END) == original.count(FALLBACK) == 1,
            "released constructor landmarks differ")
    start = original.index(CONSTRUCTOR_START)
    end = original.index(CONSTRUCTOR_END)
    split = original.index(FALLBACK)
    require(start < split < end, "expected refusal branch is outside the released constructor")
    left, right = original[:split], original[split:]
    token = scope["token"]["address"][2:]
    chain = scope["numeric_chain_id"]
    branch = (
        f"        }} else if (block.chainid == {chain}) {{\n"
        "            // Explicit deployment policy for this isolated sovereign build only.\n"
        f'            if (usdcTokenAddress != address(bytes20(hex"{token}"))) revert InvalidParameters();\n'
    ).encode("ascii")
    adapted = left + branch + right
    require(adapted[:split] + adapted[split + len(branch):] == original and right.startswith(FALLBACK),
            "constructor edit is not exactly additive or loses the upstream refusal")
    diff = "".join(unified_diff(original.decode().splitlines(keepends=True), adapted.decode().splitlines(keepends=True),
                                fromfile="release/contracts/AGIJobManager.sol",
                                tofile="isolated/contracts/AGIJobManager.sol"))
    proposal = {
        "schema": PROPOSAL_SCHEMA,
        "status": "UNAPPROVED_DRAFT",
        "release": {"tag": "v1.20.2", "commit": RELEASE_COMMIT, "solidity_sha256": source_pin},
        "scope": scope,
        "scope_input_sha256": digest(pins),
        "retained_input_digests": evidence,
        "adapted_source_sha256": digest(adapted),
        "proof": {
            "insertion_offset": split,
            "insertion_bytes": len(branch),
            "constructor_start": start,
            "constructor_end_before_edit": end,
            "unchanged_prefix_sha256": digest(left),
            "unchanged_suffix_sha256": digest(right),
            "original_fallback_sha256": digest(FALLBACK),
            "original_fallback_preserved": True,
        },
        "unified_diff": diff,
        "signed_execution_authorized": False,
    }
    return proposal, adapted


def approval_message(proposal, policy_pin):
    require(matching(HASH, policy_pin), "separately authenticated review-policy SHA-256 is required")
    return APPROVAL_DOMAIN + canonical({
        "schema": APPROVAL_SCHEMA,
        "decision": "APPROVE",
        "action": "prepare-isolated-constructor-build-input",
        "proposal_sha256": digest(canonical(proposal)),
        "review_policy_sha256": policy_pin,
        "adapted_source_sha256": proposal["adapted_source_sha256"],
    })


def verify_approval(proposal, policy_raw, policy_pin, key, signature):
    require(matching(HASH, policy_pin) and digest(policy_raw) == policy_pin, "review policy does not match the supplied pin")
    policy = fields(parse(policy_raw), ("schema", "proposer_controller", "reviewer_controller",
                                        "reviewer_key_sha256"), "review policy")
    require(policy["schema"] == POLICY_SCHEMA and policy["proposer_controller"] == proposal["scope"]["proposer_controller"]
            and matching(CONTROLLER, policy["reviewer_controller"])
            and policy["reviewer_controller"] != policy["proposer_controller"],
            "review policy does not bind a separately administered reviewer")
    require(key.startswith(KEY_PREFIX) and len(key) == len(KEY_PREFIX) + 32
            and digest(key) == policy["reviewer_key_sha256"], "reviewer Ed25519 key differs from the policy")
    require(len(signature) == 64, "detached Ed25519 signature has the wrong length")
    message = approval_message(proposal, policy_pin)
    with TemporaryDirectory(prefix="manager-constructor-review-") as directory:
        root = Path(directory)
        (root / "reviewer.der").write_bytes(key)
        (root / "approval.bin").write_bytes(message)
        (root / "approval.sig").write_bytes(signature)
        checked = run(["openssl", "pkeyutl", "-verify", "-rawin", "-pubin", "-keyform", "DER",
                       "-inkey", str(root / "reviewer.der"), "-sigfile", str(root / "approval.sig"),
                       "-in", str(root / "approval.bin")], capture_output=True, timeout=10, check=False)
    require(checked.returncode == 0, "reviewer signature does not approve this exact proposal and policy")
    return {
        "status": "PASS",
        "authorized_scope": "isolated-constructor-build-input",
        "fixture_scope": proposal["scope"],
        "authority": "offline-constructor-source-review-only",
        "proposal_sha256": digest(canonical(proposal)),
        "adapted_source_sha256": proposal["adapted_source_sha256"],
        "review_policy_sha256": policy_pin,
        "reviewer_controller": policy["reviewer_controller"],
        "deployment_authorized": False,
        "native_governance_credit": False,
        "signed_execution_authorized": False,
    }


def write_new(path, raw):
    with path.open("xb") as output:
        output.write(raw)


def main():
    parser = ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ("propose", "review-message", "audit-approval", "export-approved-source"):
        command = actions.add_parser(name)
        command.add_argument("--source", required=True, type=Path)
        command.add_argument("--source-sha256", required=True)
        command.add_argument("--pins", required=True, type=Path)
        command.add_argument("--governor-public-record", required=True, type=Path)
        command.add_argument("--comparison-freeze", required=True, type=Path)
        command.add_argument("--mock-deployment-readback", required=True, type=Path)
        if name != "propose":
            command.add_argument("--proposal", required=True, type=Path)
            command.add_argument("--review-policy-sha256", required=True)
        if name in ("audit-approval", "export-approved-source"):
            command.add_argument("--review-policy", required=True, type=Path)
            command.add_argument("--reviewer-key", required=True, type=Path)
            command.add_argument("--approval-signature", required=True, type=Path)
        if name != "audit-approval":
            command.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        proposal, adapted = build_proposal(data_from(args.source), args.source_sha256, data_from(args.pins),
                                           data_from(args.governor_public_record), data_from(args.comparison_freeze),
                                           data_from(args.mock_deployment_readback))
        encoded = canonical(proposal) + b"\n"
        if args.action == "propose":
            write_new(args.output, encoded)
            print(digest(canonical(proposal)))
            return
        require(data_from(args.proposal) == encoded, "saved proposal differs from exact regeneration")
        if args.action == "review-message":
            write_new(args.output, approval_message(proposal, args.review_policy_sha256))
            return
        evidence = verify_approval(proposal, data_from(args.review_policy), args.review_policy_sha256,
                                   data_from(args.reviewer_key, limit=44), data_from(args.approval_signature, limit=64))
        if args.action == "export-approved-source":
            write_new(args.output, adapted)
        print(canonical(evidence).decode("ascii"))
    except (OSError, ValueError) as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    main()
