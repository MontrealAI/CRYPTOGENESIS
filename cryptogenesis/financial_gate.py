"""Verify separately authorized launch or restart authority for a financial genesis."""

from dataclasses import dataclass
from hashlib import sha256, sha384, sha3_384
from hmac import compare_digest
from pathlib import Path
import re

from . import pre_genesis_continuity
from . import sov_constitution
from .codec import MAX_BYTES, canonical, digest, loads
from .ledger import SOV_DYNAMIC_ROSTER_PROFILE, LedgerError, _identifier, _integer, _object
from .research_storage import read_bounded


POLICY = "cryptogenesis.financial-authority.v1"
APPROVAL = "cryptogenesis.financial-activation.v1"
DOMAIN = b"CRYPTOGENESIS/owner-approved-activation/v1\x00"
FOUNDING_POLICY = "cryptogenesis.financial-authority.v2"
CONSTITUTIONAL_POLICY = "cryptogenesis.financial-authority.v3"
FOUNDER_AUTHORITY_POLICY = "cryptogenesis.financial-authority.v4"
DYNASTY_POLICY = "cryptogenesis.financial-authority.v5"
FOUNDING_POLICIES = (FOUNDING_POLICY, CONSTITUTIONAL_POLICY, FOUNDER_AUTHORITY_POLICY, DYNASTY_POLICY)
FOUNDING_APPROVAL = "cryptogenesis.financial-activation.v2"
FOUNDING_DOMAIN = b"CRYPTOGENESIS/authority-approved-founding-activation/v2\x00"
ADOPTION_DOMAIN = b"CRYPTOGENESIS/founder-constitution-adoption/v2\x00"
FOUNDER_DOMAIN = b"CRYPTOGENESIS/founder-financial-activation/v1\x00"
SOFTWARE_ACCEPTANCE = "sovereign.production-software-acceptance.v1"
REPOSITORY_SOFTWARE_MANIFEST = "sovereign.repository-software-distribution.v1"
FOUNDING_FILES = {
    "release_manifest": "release-manifest.json",
    "constitution": "monetary-constitution.md",
    "acceptance_record": "acceptance-record.json",
    "capability_profile": "capability-profile.json",
}
FOUNDING_RUNTIME_FILES = {
    "opening_runtimes": "opening-operator-runtime-approvals.json",
    "continuing_runtimes": "operator-runtime-approvals.json",
}
FOUNDING_REPOSITORY_FILES = {
    "repository_admission": "repository-financial-admission.json",
    "repository_admission_policy": "publication-policy.json",
    "repository_release_readback": "repository-release-readback.json",
}
_SHA = re.compile(r"[0-9a-f]{40}")
_DIGEST = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")


@dataclass(frozen=True)
class ReviewedCompute:
    chain_id: str
    release_sha: str
    topology_sha256: str
    evidence_id: str
    reviewer_keys: frozenset


@dataclass(frozen=True)
class ReviewedCommerce:
    chain_id: str
    release_sha: str
    topology_sha256: str
    core_evidence_id: str
    evidence_id: str
    reviewer_keys: frozenset


@dataclass(frozen=True)
class ReviewedFounding:
    chain_id: str
    release_sha: str
    topology_sha256: str
    review_id: str
    valid_until: int
    commitments: dict[str, str]
    evidence: dict[str, str]
    continuity: pre_genesis_continuity.ReviewedContinuity | None = None


@dataclass(frozen=True)
class FoundingDecisions:
    constitution: str
    adoption_id: str
    activation_id: str
    valid_until: int
    continuity_adoption_id: str | None = None


@dataclass(frozen=True)
class AuthorizedActivation:
    chain_id: str
    release_sha: str
    topology_sha256: str
    approval_id: str
    compute_review: str | None = None
    commerce_review: str | None = None
    founding_decisions: FoundingDecisions | None = None


def policy_pin(policy):
    return digest("financial-activation-authority", policy)


def message(statement):
    domain = FOUNDING_DOMAIN if statement.get("schema") == FOUNDING_APPROVAL else DOMAIN
    return domain + canonical(statement)


def constitution_message(statement):
    return ADOPTION_DOMAIN + canonical(statement)


def founder_activation_message(statement):
    return FOUNDER_DOMAIN + canonical(statement)


def document_commitment(content):
    return sha384(content).hexdigest() + ":" + sha3_384(content).hexdigest()


def package_commitments(directory, *, continuity=False):
    """Commit to the exact retained founding files for the accepted software profile."""
    directory = Path(directory)
    commitments = {}
    files = FOUNDING_FILES | pre_genesis_continuity.FILES if continuity else FOUNDING_FILES
    acceptance = read_bounded(directory / files["acceptance_record"], MAX_BYTES)
    commitments["acceptance_record"] = document_commitment(acceptance)
    manifest = read_bounded(directory / files["release_manifest"], MAX_BYTES)
    commitments["release_manifest"] = document_commitment(manifest)
    try:
        release = loads(manifest)
    except ValueError:
        release = None
    repository_release = type(release) is dict and release.get("schema") == REPOSITORY_SOFTWARE_MANIFEST
    if repository_release and not continuity:
        raise LedgerError("repository software requires the chartered founding admission profile")
    if continuity:
        try:
            record = loads(acceptance)
        except ValueError:
            # Earlier profiles committed to opaque acceptance documents.
            record = None
        if type(record) is dict and record.get("schema") == SOFTWARE_ACCEPTANCE:
            files = files | FOUNDING_RUNTIME_FILES
        elif repository_release:
            raise LedgerError("repository software requires independent software acceptance with runtime commitments")
        if repository_release:
            files = files | FOUNDING_REPOSITORY_FILES
    for key, filename in files.items():
        if key not in commitments:
            commitments[key] = document_commitment(read_bounded(directory / filename, MAX_BYTES))
    return commitments


def _verify_repository_admission(ledger, directory, release_sha, founding_issued_at, at_unix, external_keys, commitments,
                                 *, repository_release=None, repository_policy_pin=None):
    from . import history
    from qualification import repository_financial_admission as repository

    def read(name):
        value = read_bounded(Path(directory) / (FOUNDING_FILES | FOUNDING_REPOSITORY_FILES)[name], MAX_BYTES)
        if document_commitment(value) != commitments[name]:
            raise LedgerError("repository admission files differ from the signed founding commitments")
        return value

    readback = loads(read("repository_release_readback"))
    approval = loads(read("repository_admission"))
    policy = loads(read("repository_admission_policy"))
    manifest = read("release_manifest")
    if (readback["source"] != release_sha
            or readback["manifest_sha256"] != sha256(manifest).hexdigest()):
        raise LedgerError("native repository admission differs from the signed founding manifest")
    identity = (repository.LEGACY_IDENTITY if repository_release is None
                else repository.verify_release_scope(repository_release, readback))
    if identity != repository.LEGACY_IDENTITY:
        if repository_policy_pin is None:
            raise LedgerError("successor admission requires the independently retained native policy commitment")
        exact = identity.manifest_identity(release_sha, repository_release["tree"])
        inventory = _object(loads(manifest), exact.keys() | {"schema", "financial_activation", "qualification_sha256",
                                                            "files"}, "successor repository manifest")
        if (inventory["schema"] != REPOSITORY_SOFTWARE_MANIFEST or inventory["financial_activation"] is not False
                or any(inventory[key] != value for key, value in exact.items())):
            raise LedgerError("successor manifest differs from the independently retained release identity")
    policy_pin = approval["statement"]["policy_pin"] if repository_policy_pin is None else repository_policy_pin
    issued, expires = repository.verify(readback, read("acceptance_record"), policy, policy_pin,
                                        approval, at_unix=at_unix, backend=ledger.crypto, identity=identity)
    _integer(founding_issued_at, issued, label="the founding approval cannot predate the repository admission")
    keys = {key for signer in policy["signers"].values() for key in signer.values()}
    if keys & external_keys:
        raise LedgerError("repository admission requires keys independent of founding approvals and witnesses")
    history._check_capability_review_roles(ledger.genesis, keys)
    history._check_no_role_overlap(ledger.state, keys)
    return keys, expires


def verify(ledger, policy, approval, *, release_sha, topology_sha256, at_unix, other_keys=(), compute_review=None,
           commerce_review=None, founding_package=None, repository_release=None, repository_policy_pin=None):
    return _verify(ledger, policy, approval, release_sha=release_sha, topology_sha256=topology_sha256,
                   at_unix=at_unix, other_keys=other_keys, compute_review=compute_review,
                   commerce_review=commerce_review, founding_package=founding_package, inspection=False,
                   repository_release=repository_release, repository_policy_pin=repository_policy_pin)


def verify_new_launch(ledger, policy, approval, *, continuity_pin=None, **scope):
    """Apply the constitutional admission requirement to the first live SOV startup."""
    genesis = ledger.genesis
    if genesis.get("native_asset", {}).get("symbol") == "SOV":
        from . import founder_continuity

        enrolled = genesis.get("founder_authority", {})
        if (type(policy) is not dict or policy.get("schema") != DYNASTY_POLICY
                or enrolled.get("schema") not in (founder_continuity.SCHEMA, founder_continuity.ATOMIC)):
            raise LedgerError("new SOV startup requires genesis-pinned constitutional Founder Authority, "
                              "reserve mandates and authenticated Founder continuity")
        repository = scope.get("repository_release")
        if (type(repository) is dict and repository.get("tag") == "sovereign-v3.3.3"
                and enrolled["schema"] != founder_continuity.ATOMIC):
            raise LedgerError("v3.3.3 startup requires initial and renewable continuity coverage")
        if type(continuity_pin) is not str or not _DIGEST.fullmatch(continuity_pin):
            raise LedgerError("first SOV startup requires the independently retained current founding review")
    authorized = verify(ledger, policy, approval, **scope)
    if genesis.get("native_asset", {}).get("symbol") == "SOV" and not compare_digest(
            continuity_pin, authorized.approval_id):
        raise LedgerError("activation differs from the independently retained current founding review")
    return authorized


def inspect_founding(ledger, policy, review, **scope):
    """Authenticate the prerequisite quorum review without issuing startup authority."""
    return _verify(ledger, policy, review, inspection=True, **scope)


def _verify(ledger, policy, approval, *, release_sha, topology_sha256, at_unix, inspection, other_keys=(),
            compute_review=None, commerce_review=None, founding_package=None,
            repository_release=None, repository_policy_pin=None):
    genesis = ledger.genesis
    if "opening_continuity" in genesis:
        raise LedgerError("unqualified opening review cannot authorize financial operation")
    if "continuity_test" in genesis:
        raise LedgerError("continuity TEST cannot authorize financial operation")
    if genesis.get("validator_capacity") == SOV_DYNAMIC_ROSTER_PROFILE:
        raise LedgerError("dynamic SOV startup requires a separate qualified enrollment, runtime and budget admission")
    pinned = genesis.get("financial_authority")
    _object(policy, label="financial activation policy")
    founding = policy.get("schema") in FOUNDING_POLICIES
    dynasty = policy.get("schema") == DYNASTY_POLICY
    if repository_release is not None and not dynasty:
        raise LedgerError("the selected immutable release requires the chartered repository admission")
    permanent = dynasty or policy.get("schema") == FOUNDER_AUTHORITY_POLICY
    constitutional = permanent or policy.get("schema") == CONSTITUTIONAL_POLICY
    enrolled = ledger.genesis.get("founder_authority")
    if permanent != (enrolled is not None):
        raise LedgerError("financial policy and permanent Founder Authority enrollment differ")
    if enrolled is not None:
        from . import founder_continuity

        if dynasty != (enrolled["schema"] in (founder_continuity.SCHEMA, founder_continuity.ATOMIC)):
            raise LedgerError("financial policy and native continuity enrollment differ")
    if inspection and not founding:
        raise LedgerError("founding review requires a founding authority")
    fields = {"schema", "authorities"}
    if founding:
        fields.add("founder")
    if constitutional:
        fields.add("monetary_terms")
    _object(policy, fields, "financial activation policy")
    if pinned is None or policy["schema"] not in (POLICY, *FOUNDING_POLICIES) or not compare_digest(policy_pin(policy), pinned):
        raise LedgerError("financial activation policy differs from the genesis pin")
    authorities = _object(policy["authorities"], label="financial activation authorities")
    if len(authorities) not in (4, 7):
        raise LedgerError("financial activation uses four or seven distinct review authorities")
    roles = dict(authorities)
    if founding:
        founder = _object(policy["founder"], {"identity", "policy"}, "founder authorization role")
        founder_name = _identifier(founder["identity"], "founder authorization identity")
        if founder_name in roles:
            raise LedgerError("founder authorization needs its own role identity")
        roles[founder_name] = founder["policy"]
        if permanent and (founder != {key: enrolled[key] for key in founder}
                          or not isinstance(policy["monetary_terms"], dict)
                          or policy["monetary_terms"].get("allocation_accounts") != enrolled["allocation_accounts"]):
            raise LedgerError("founding signer and allocation accounts must match the native Founder Authority")
        if ledger.genesis.get("native_asset", {}).get("symbol") != "SOV":
            raise LedgerError("founding authorization requires the separate SOV financial genesis")
    elif founding_package is not None:
        raise LedgerError("unexpected founding package for a version-one authority")

    state = ledger.state
    all_keys = set(other_keys)
    native_roles = set(state["accounts"]) | set(state["validators"]) | set(state.get("governors", ()))
    for name, entry in roles.items():
        _identifier(name, "financial authority")
        if name in native_roles:
            raise LedgerError("activation authority needs its own role identity")
        ledger._policy(entry, state["retired_families"], admitted=ledger.active_algorithms)
        # Genesis already verifies the enrolled founder's separation from all
        # native roles. Other signing roles must also exclude those credentials.
        if not permanent or name != founder_name:
            ledger._ensure_distinct_keys(state, entry)
        proposed = set(entry["keys"].values())
        if proposed & all_keys:
            raise LedgerError("activation authorities must have disjoint signing keys")
        all_keys.update(proposed)
    approval_fields = {"statement", "approvals"}
    if founding and not inspection:
        approval_fields |= {"constitution_adoption", "founder_activation"}
        if dynasty:
            approval_fields.add("continuity_adoption")
    _object(approval, approval_fields, "activation approval")
    statement_fields = {"schema", "chain_id", "release", "topology_sha256", "review_evidence", "issued_at", "valid_until"}
    if founding:
        statement_fields.add("founding_package")
    statement = _object(approval["statement"], statement_fields, "activation statement")
    expected_schema = FOUNDING_APPROVAL if founding else APPROVAL
    if (type(release_sha) is not str or not _SHA.fullmatch(release_sha)
            or type(topology_sha256) is not str or not re.fullmatch("[0-9a-f]{64}", topology_sha256)
            or statement["schema"] != expected_schema or statement["chain_id"] != ledger.chain_id
            or statement["release"] != release_sha or statement["topology_sha256"] != topology_sha256):
        raise LedgerError("activation does not cover the exact chain, source and operator topology")
    expected = {"security", "operators", "hardware", "recovery", "economics"}
    repository_expiry = None
    if founding:
        expected.add("legal")
        if permanent:
            from . import reserve_mandates

            expected.add("founder-authority")
            if enrolled["schema"] == reserve_mandates.SCHEMA or dynasty:
                expected.add("reserve-mandates")
        if dynasty:
            expected.add("founder-continuity")
            if enrolled["schema"] == founder_continuity.ATOMIC:
                expected.add("participant-procedure")
        if founding_package is None:
            file_count = "six" if dynasty else "four"
            raise LedgerError(f"founding activation requires the {file_count} retained founding files")
        retained = package_commitments(founding_package, continuity=dynasty)
        commitments = _object(statement["founding_package"], set(retained), "founding package commitments")
        if commitments != retained:
            raise LedgerError("founding package differs from the signed commitments")
        if repository_release is not None and not FOUNDING_REPOSITORY_FILES.keys() <= retained.keys():
            raise LedgerError("the selected immutable release has no signed repository admission")
        if "repository_admission" in retained:
            admission_keys, repository_expiry = _verify_repository_admission(
                ledger, founding_package, release_sha, statement["issued_at"], at_unix, all_keys, commitments,
                repository_release=repository_release, repository_policy_pin=repository_policy_pin,
            )
            all_keys.update(admission_keys)
    commerce = "commerce_admission" in ledger.genesis
    if commerce:
        expected.add("commerce")
    evidence = _object(statement["review_evidence"], expected, "review evidence commitments")
    if any(type(value) is not str or not _DIGEST.fullmatch(value) for value in evidence.values()):
        raise LedgerError("activation requires all exact external qualification commitments")
    if "compute_admission" in ledger.genesis:
        if (not isinstance(compute_review, ReviewedCompute)
                or (compute_review.chain_id, compute_review.release_sha, compute_review.topology_sha256)
                    != (ledger.chain_id, release_sha, topology_sha256)
                or evidence["security"] != compute_review.evidence_id
                or set(compute_review.reviewer_keys) & all_keys):
            raise LedgerError("financial Compute needs separate exact authorities and owner approval of its reviewed evidence")
    elif compute_review is not None:
        raise LedgerError("unexpected Compute review for a foundation-only activation")
    if commerce:
        if (not isinstance(commerce_review, ReviewedCommerce)
                or (commerce_review.chain_id, commerce_review.release_sha, commerce_review.topology_sha256,
                    commerce_review.core_evidence_id) != (ledger.chain_id, release_sha, topology_sha256, compute_review.evidence_id)
                or evidence["commerce"] != commerce_review.evidence_id
                or set(commerce_review.reviewer_keys) & (all_keys | set(compute_review.reviewer_keys))):
            raise LedgerError("financial commerce needs disjoint application reviewers and explicit owner approval")
    elif commerce_review is not None:
        raise LedgerError("unexpected commerce review for this activation profile")
    issued = _integer(statement["issued_at"], label="authorization issuance")
    expires = _integer(statement["valid_until"], issued + 1, label="authorization expiration")
    if repository_expiry is not None:
        expires = min(expires, repository_expiry)
    now = _integer(at_unix, label="activation verification time")
    if not issued <= now < expires:
        raise LedgerError("the financial activation authorization is unavailable or expired")
    checked = _object(approval["approvals"], label="activation signature bundles")
    if not set(checked) <= set(authorities) or len(checked) < 2 * len(authorities) // 3 + 1:
        raise LedgerError("activation needs a quorum of separately enrolled authorities")
    for name, signatures in checked.items():
        ledger._authorize(authorities[name], signatures, message(statement), state["retired_families"],
                          exclude_retired=True)
    if constitutional:
        reserve = sov_constitution.verify_terms(ledger.genesis, policy["monetary_terms"], commitments["constitution"])
        budget = read_bounded(Path(founding_package) / sov_constitution.BUDGET_FILE, MAX_BYTES)
        if not compare_digest(document_commitment(budget), evidence["economics"]):
            raise LedgerError("validator security budget differs from the quorum-approved economic evidence")
        sov_constitution.verify_budget(ledger.genesis, ledger.chain_id, loads(budget), reserve)
    continuity = None
    if dynasty:
        path = Path(founding_package) / pre_genesis_continuity.FILES[pre_genesis_continuity.RECORD]
        content = read_bounded(path, MAX_BYTES)
        if not compare_digest(document_commitment(content), commitments[pre_genesis_continuity.RECORD]):
            raise LedgerError("pre-Genesis continuity instrument changed during verification")
        continuity = pre_genesis_continuity.inspect(loads(content), founding_statement=statement, enrolled=enrolled)
    if inspection:
        return ReviewedFounding(ledger.chain_id, release_sha, topology_sha256,
                                digest("financial-activation", statement), expires, dict(commitments),
                                dict(evidence), continuity)
    decisions = None
    if founding:
        continuity_adoption = None
        if continuity is not None:
            if not continuity.clears_founding:
                raise LedgerError("the authenticated pre-Genesis continuity disposition holds activation")
            ledger._authorize(founder["policy"], approval["continuity_adoption"],
                              pre_genesis_continuity.adoption_message(statement), state["retired_families"],
                              exclude_retired=True)
            continuity_adoption = digest("pre-genesis-continuity-adoption", statement)
        ledger._authorize(founder["policy"], approval["constitution_adoption"], constitution_message(statement),
                          state["retired_families"], exclude_retired=True)
        ledger._authorize(founder["policy"], approval["founder_activation"], founder_activation_message(statement),
                          state["retired_families"], exclude_retired=True)
        decisions = FoundingDecisions(
            commitments["constitution"],
            digest("founding-constitution-adoption", statement),
            digest("founder-financial-activation", statement),
            expires,
            continuity_adoption,
        )
    return AuthorizedActivation(ledger.chain_id, release_sha, topology_sha256, digest("financial-activation", statement),
                                compute_review.evidence_id if compute_review else None,
                                commerce_review.evidence_id if commerce_review else None, decisions)
