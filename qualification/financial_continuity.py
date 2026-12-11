"""Authorize a continuing peer from its certified founding and authenticated current state."""

from contextlib import closing
from dataclasses import dataclass

from cryptogenesis import financial_gate, founder_authority, history as witnesses
from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object, block_id
from cryptogenesis.research_storage import read_bounded, sha256
from cryptogenesis.wallet import read_json

from .native_history import NativeHistory, seal_reader
from .unified_network import verify_certified


@dataclass(frozen=True)
class Continuation:
    authorization: financial_gate.AuthorizedActivation
    identity: str
    height: int
    block_id: str
    deployment_id: str | None = None


SCHEMA = "sovereign.financial-commissioning.v1"
DOMAIN = b"SOVEREIGN/commissioned-financial-chain/v1\x00"


def observation_time(receipt, now):
    """Read the claimed observation time. Only verify authenticates the receipt."""
    _object(receipt, {"statement", "signatures"}, "commissioning receipt")
    statement = _object(receipt["statement"], {"schema", "chain_id", "approval_id", "first_block", "observed_at"},
                        "commissioning statement")
    if statement["schema"] != SCHEMA:
        raise LedgerError("unrecognized commissioning receipt")
    return _integer(statement["observed_at"], 1, now, "commissioning observation time")


def message(statement):
    return DOMAIN + canonical(statement)


def _first_block_time(seal, approval, observed_at):
    timestamp = seal["native_block"]["body"].get("timestamp")
    if timestamp is not None and not approval["statement"]["issued_at"] <= timestamp <= observed_at:
        raise LedgerError("the certified first block is outside the observed founding window")


def _requires_dual_family_witnesses(repository_release):
    if repository_release is None:
        return False
    from .repository_financial_admission import verify_release_scope

    return not verify_release_scope(repository_release).legacy


def prepare(initial, seal, policy, approval, *, first_witness=None, **scope):
    """Prepare the public commissioning statement before the founding authorization expires."""
    if initial.height != 0:
        raise LedgerError("commissioning starts at the exact genesis")
    if _requires_dual_family_witnesses(scope.get("repository_release")):
        if first_witness is None:
            raise LedgerError("successor commissioning requires the independent dual-family opening witness")
        opening, witness_keys = authenticate_opening(
            initial, first_witness, approval, block_id(seal["native_block"]["body"]),
            at_unix=scope["at_unix"], require_dual_family=True,
        )
        check_opening_state(opening, seal)
        scope["other_keys"] = set(scope.get("other_keys", ())) | witness_keys
    authorized = financial_gate.verify(initial, policy, approval, **scope)
    if authorized.founding_decisions is None:
        raise LedgerError("commissioning requires authenticated SOV founding decisions")
    certified = verify_certified(initial, seal)
    _first_block_time(seal, approval, scope["at_unix"])
    return {"schema": SCHEMA, "chain_id": initial.chain_id, "approval_id": authorized.approval_id,
            "first_block": certified.tip, "observed_at": scope["at_unix"]}


def authenticate_opening(initial, first_witness, approval, block_id, *, at_unix, require_dual_family=False):
    policy, pin, bundle = first_witness
    checkpoint, keys = witnesses.authenticate(
        policy, pin, bundle, at_unix=at_unix, minimum_height=1, backend=initial.crypto,
    )
    if require_dual_family:
        witnesses.require_dual_family_witnesses(policy)
    subject = checkpoint["chain_id"], checkpoint["height"], checkpoint["block_id"]
    if subject != (initial.chain_id, 1, block_id) or checkpoint["issued_at"] < approval["statement"]["issued_at"]:
        raise LedgerError("the independent opening witness must cover the first certificate within approval")
    witnesses._check_capability_review_roles(initial.genesis, keys)
    witnesses._check_no_role_overlap(initial.state, keys)
    return checkpoint, keys


def check_opening_state(checkpoint, seal):
    body = seal["native_block"]["body"]
    if checkpoint["state_root"] != body["state_root"]:
        raise LedgerError("the independent opening witness differs from the first certified state")
    timestamp = body.get("timestamp")
    if timestamp is not None and timestamp > checkpoint["issued_at"]:
        raise LedgerError("the independent opening witness predates the first certified block")


def verify_authority_signatures(initial, policy, statement, signatures, *, allow_incomplete=False):
    """Check the receipt quorum against the authenticated founding policy."""
    authorities = policy["authorities"]
    signatures = _object(signatures, label="commissioning authority signatures")
    quorum = len(signatures) >= 2 * len(authorities) // 3 + 1
    if not signatures.keys() <= authorities.keys() or (not quorum and not allow_incomplete):
        raise LedgerError("commissioning requires the enrolled authority quorum")
    retired = initial.state["retired_families"]
    for name, bundle in signatures.items():
        initial._authorize(authorities[name], bundle, message(statement), retired, exclude_retired=True)
    return quorum


def witnessed_inputs(initial, admission, observation, *, at_unix, opening_witness_pin, witness_pin,
                     minimum_height=1, previous_checkpoint=None, repository_release=None, repository_policy_pin=None):
    """Load the public founding and checkpoint inputs for a keyless review."""
    from cryptogenesis.monetary_activity import financial_admission_inputs

    receipt = read_json(observation / "commissioning-receipt.json")
    observed_at = observation_time(receipt, at_unix)
    policy, scope = financial_admission_inputs(initial, admission, (), observed_at)
    if repository_release is not None:
        scope.update(repository_release=repository_release, repository_policy_pin=repository_policy_pin)
    first_witness = (
        read_json(observation / "opening-witness-policy.json"),
        opening_witness_pin,
        read_json(observation / "opening-checkpoint.json"),
    )
    return {
        **scope,
        "read_seal": seal_reader(observation / "seals"),
        "receipt": receipt,
        "policy": policy,
        "approval": read_json(admission / "activation-approval.json"),
        "at_unix": at_unix,
        "checkpoint_bundle": read_json(observation / "current-checkpoint.json"),
        "witness_policy": read_json(observation / "current-witness-policy.json"),
        "witness_pin": witness_pin,
        "first_witness": first_witness,
        "minimum_height": minimum_height,
        "previous_checkpoint": previous_checkpoint,
    }


def _authenticate(initial, read_seal, receipt, policy, approval, *, release_sha, topology_sha256,
                  at_unix, checkpoint_bundle, witness_policy, witness_pin, minimum_height=1,
                  protected_keys=(), transport_keys=(), compute_review=None, commerce_review=None,
                  founding_package=None, first_witness=None, previous_checkpoint=None,
                  repository_release=None, repository_policy_pin=None):
    observed_at = observation_time(receipt, at_unix)
    dual_family = _requires_dual_family_witnesses(repository_release)
    if dual_family and first_witness is None:
        raise LedgerError("successor commissioning requires the independent dual-family opening witness")
    checkpoint, witness_keys = witnesses.authenticate(
        witness_policy, witness_pin, checkpoint_bundle, at_unix=at_unix,
        minimum_height=max(1, minimum_height), previous=previous_checkpoint, backend=initial.crypto,
    )
    if dual_family:
        witnesses.require_dual_family_witnesses(witness_policy)
    if checkpoint["chain_id"] != initial.chain_id:
        raise LedgerError("continuing startup requires a current authenticated checkpoint for the same genesis")
    first_checkpoint = None
    if first_witness is not None:
        first_checkpoint, first_keys = authenticate_opening(
            initial, first_witness, approval, receipt["statement"]["first_block"], at_unix=observed_at,
            require_dual_family=dual_family,
        )
        if checkpoint["issued_at"] < first_checkpoint["issued_at"]:
            raise LedgerError("the current checkpoint predates the authenticated opening witness")
        witness_keys = set(witness_keys) | set(first_keys)
    witnesses._check_capability_review_roles(initial.genesis, witness_keys)
    witnesses._check_no_role_overlap(initial.state, witness_keys)
    if set(transport_keys) & set(witness_keys):
        raise LedgerError("commissioning checkpoint witnesses must be independent of protected operational roles")
    authorized = financial_gate.verify(
        initial, policy, approval, release_sha=release_sha, topology_sha256=topology_sha256,
        at_unix=observed_at, other_keys=set(protected_keys) | set(witness_keys), compute_review=compute_review,
        commerce_review=commerce_review, founding_package=founding_package,
        repository_release=repository_release, repository_policy_pin=repository_policy_pin,
    )
    statement = receipt["statement"]
    if (authorized.founding_decisions is None or statement["chain_id"] != initial.chain_id
            or statement["approval_id"] != authorized.approval_id):
        raise LedgerError("commissioning must bind the exact authenticated SOV founding approval")

    verify_authority_signatures(initial, policy, statement, receipt["signatures"])

    retained = {"chain_id": initial.chain_id, "height": 1, "block_id": statement["first_block"]}
    first = read_seal(1)
    if first_checkpoint is not None:
        check_opening_state(first_checkpoint, first)

    def sealed(height):
        return first if height == 1 else read_seal(height)

    constitutional = "founder_authority" in initial.genesis
    replay_witness_keys = witness_keys if constitutional else ()
    with closing(NativeHistory(initial.genesis, initial.chain_id, sealed, retain_blocks=False,
                               backend=initial.crypto, witness_keys=replay_witness_keys)) as history:
        if previous_checkpoint is not None:
            history.advance(previous_checkpoint["height"], previous_checkpoint["block_id"], checkpoint=retained)
            if history.ledger.state_commitment() != previous_checkpoint["state_root"]:
                raise LedgerError("commissioned history conflicts with the previously retained checkpoint")
        history.advance(checkpoint["height"], checkpoint["block_id"], checkpoint=retained)
        if history.ledger.state_commitment() != checkpoint["state_root"]:
            raise LedgerError("commissioned history differs from the independently authenticated current state")
        current = history.ledger
        witnesses._check_no_role_overlap(current.state, witness_keys)
    _first_block_time(first, approval, observed_at)
    return authorized, checkpoint, current, first_checkpoint


def verify_deployment_manifest(path, release, manifest_commitment, *, digest_manifest=sha256,
                               repository_admitted=False, repository_release=None):
    """Bind the exact controlled release inventory to the selected source."""
    from .production_release import MANIFEST, PRODUCTS, REQUIRED_PRODUCTS, delivery

    manifest = read_bounded(path, MAX_BYTES)
    if digest_manifest(manifest) != manifest_commitment:
        raise LedgerError("release manifest differs from the authorized deployment")
    fields = {"schema", "repository", "tag", "source", "tree", "files"}
    entry = _object(loads(manifest), label="production deployment manifest")
    if repository_release is not None and not (
        repository_admitted and entry.get("schema") == financial_gate.REPOSITORY_SOFTWARE_MANIFEST
    ):
        raise LedgerError("the selected immutable release requires its authenticated repository inventory")
    if entry.get("schema") == financial_gate.REPOSITORY_SOFTWARE_MANIFEST and repository_admitted:
        from . import repository_distribution, repository_financial_admission as repository

        identity = repository.LEGACY_IDENTITY
        tree = entry.get("tree")
        if repository_release is not None:
            identity = repository.verify_release_scope(repository_release)
            tree = repository_release["tree"]
            if release != repository_release["source"] or sha256(manifest) != repository_release["manifest_sha256"]:
                raise LedgerError("deployment inventory differs from the independently retained immutable release")
        exact = identity.manifest_identity(release, tree)
        _object(entry, fields | exact.keys() | {"financial_activation", "qualification_sha256"},
                "repository deployment manifest")
        if any(entry[key] != value for key, value in exact.items()):
            raise LedgerError("repository runtime inventory differs from its authorized release identity")
        if entry["financial_activation"] is not False:
            raise LedgerError("repository deployment cannot confer financial authority")
        products = repository_distribution.expected_products(release, identity=identity)
        files = _object(entry["files"], label="repository runtime inventory")
        if {name: value.get("product") for name, value in files.items()} != products:
            raise LedgerError("repository runtime inventory differs from its founding approval")
    else:
        _object(entry, fields, "production deployment manifest")
        if entry["schema"] != MANIFEST:
            raise LedgerError("unsupported externally authenticated deployment manifest")
    if entry["repository"] != delivery.REPO or entry["source"] != release:
        raise LedgerError("release manifest differs from the authorized production source")
    products = set()
    for asset in _object(entry["files"], label="operational successor release inventory").values():
        record = _object(asset, {"product", "bytes", "sha256"}, "operational successor release asset")
        if type(record["product"]) is not str or record["product"] not in PRODUCTS:
            raise LedgerError("operational successor release inventory contains an unknown product")
        products.add(record["product"])
    if not REQUIRED_PRODUCTS <= products:
        raise LedgerError("operational successor release inventory omits a required product")
    return entry


def verify_founding_runtime(authorized, approval, identity, manifest_path, launch, *, opening=False,
                            founding_package=None, repository_release=None):
    """Check the exact founding distribution before attaching the validator signer."""
    from .deployment_runtime import verify as verify_runtime

    if manifest_path is None or launch is None:
        raise LedgerError("chartered SOV startup requires the exact founding distribution and verified operator runtime")
    commitments = approval["statement"]["founding_package"]
    manifest = verify_deployment_manifest(manifest_path, authorized.release_sha, commitments["release_manifest"],
                                          digest_manifest=financial_gate.document_commitment,
                                          repository_admitted=(
                                              financial_gate.FOUNDING_REPOSITORY_FILES.keys() <= commitments.keys()
                                          ), repository_release=repository_release)
    verify_runtime(manifest_path, manifest, identity, launch, opening=opening,
                   founding_package=founding_package, commitments=commitments)


def verify(initial, identity, read_seal, receipt, policy, approval, *, runtime_release=None,
           runtime_topology=None, deployment_manifest=None, deployment_launch=None, **scope):
    """Verify historic commissioning and the current witnessed validator deployment."""
    authorized, checkpoint, current, opening = _authenticate(initial, read_seal, receipt, policy, approval, **scope)
    state = current._state
    if _identifier(identity, "continuing validator") not in state["validators"]:
        raise LedgerError("the identity is outside the authenticated current validator roster")
    deployment = founder_authority.operational_deployment(state)
    runtime = (authorized.release_sha if runtime_release is None else runtime_release,
               authorized.topology_sha256 if runtime_topology is None else runtime_topology)
    if deployment is None:
        chartered = policy["schema"] == financial_gate.DYNASTY_POLICY
        if (runtime != (authorized.release_sha, authorized.topology_sha256)
                or (not chartered and (deployment_manifest is not None or deployment_launch is not None))):
            raise LedgerError("a runtime successor requires a witnessed certified operational deployment")
        if chartered:
            verify_founding_runtime(authorized, approval, identity, deployment_manifest, deployment_launch,
                                    founding_package=scope.get("founding_package"),
                                    repository_release=scope.get("repository_release"))
    else:
        if opening is None or deployment_manifest is None:
            raise LedgerError("operational deployment requires the opening witness and exact release manifest")
        if runtime != (deployment["release"], deployment["topology_sha256"]):
            raise LedgerError("runtime source or topology differs from the witnessed certified deployment")
        from .deployment_runtime import verify as verify_runtime

        manifest = verify_deployment_manifest(
            deployment_manifest, deployment["release"], deployment["release_manifest_sha256"],
        )
        verify_runtime(deployment_manifest, manifest, identity, deployment_launch)
    return Continuation(authorized, identity, checkpoint["height"], checkpoint["block_id"],
                        deployment["id"] if deployment is not None else None)


def observe(initial, read_seal, receipt, policy, approval, *, first_witness, **scope):
    """Produce a keyless observation from independently witnessed opening and current checkpoints."""
    if first_witness is None:
        raise LedgerError("founding observation requires an independently authenticated opening witness")
    authorized, checkpoint, current, opening = _authenticate(
        initial, read_seal, receipt, policy, approval, first_witness=first_witness, **scope,
    )
    return {
        "schema": "sovereign.founding-observation.v1",
        "chain_id": authorized.chain_id,
        "approval_id": authorized.approval_id,
        "first_block": opening["block_id"],
        "opening_witness_pin": opening["policy_digest"],
        "opening_witness_time": opening["issued_at"],
        "commissioned_at": receipt["statement"]["observed_at"],
        "checkpoint_height": checkpoint["height"],
        "checkpoint_block": checkpoint["block_id"],
        "checkpoint_state": checkpoint["state_root"],
        "checkpoint_witness_pin": checkpoint["policy_digest"],
        "checkpoint_witness_time": checkpoint["issued_at"],
        "checkpoint_anchor": checkpoint,
        "checkpoint_valid_until": scope["checkpoint_bundle"]["statement"]["valid_until"],
        "validator_count": current.validator_count,
        "verified_at": scope["at_unix"],
    }
