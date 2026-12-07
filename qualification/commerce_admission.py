"""Verify the separately signed financial Ω ASSETS application dossier."""

from argparse import ArgumentParser
from pathlib import Path

from cryptogenesis.codec import canonical, digest
from cryptogenesis.financial_gate import ReviewedCommerce
from cryptogenesis.history import _check_no_role_overlap
from cryptogenesis.ledger import LedgerError, _object
from cryptogenesis.wallet import read_json
from sovereign_compute import native
from sovereign_compute.proof_bundle import load_history

from . import compute_admission, compute_commissioning, production_profile


def context_commitment(ledger, manifest, release):
    context = compute_commissioning.campaign_context(
        ledger, manifest, release=release, operations=compute_commissioning.commerce_operations(ledger.compute_config()),
    )
    return context, digest("sovereign-commerce-commissioning-v1", context)


def verify(target, request, *, release, topology, at_unix, core_review, protected_keys=()):
    _object(request, {"history", "pins", "manifest", "policy", "dossier", "files"}, "financial commerce package")
    genesis = target.genesis
    if genesis.get("native_compute", {}).get("profile") != native.COMMERCE_PROFILE or "commerce_admission" not in genesis:
        raise LedgerError("financial commerce review requires its own prepared genesis profile")
    if (core_review.chain_id, core_review.release_sha, core_review.topology_sha256) != (target.chain_id, release, topology):
        raise LedgerError("core review does not cover this exact commerce destination")
    manifest = _object(request["manifest"], label="commerce review manifest")
    if manifest.get("financial_destination") != {"chain": target.chain_id, "topology_sha256": topology}:
        raise LedgerError("commerce dossier covers another financial destination")
    policy = request["policy"]
    source = Path(request["history"])
    pins = request["pins"]
    shadow = load_history(source, pins)
    expected = {**genesis["native_compute"], "profile": native.STRICT_PROFILE}
    if "financial_authority" in shadow.genesis or shadow.genesis.get("native_compute") != expected:
        raise LedgerError("commerce resource, fee and application policies differ from the valueless review")

    context, deployment = context_commitment(shadow, manifest, release)
    dossier = request["dossier"]
    result = production_profile.verify(
        shadow, policy, genesis["commerce_admission"], dossier, request["files"], release=release,
        deployment=deployment, now=at_unix, protected_keys=set(protected_keys) | set(core_review.reviewer_keys),
    )
    if (result["scope"], result["component"]) != ("commerce", native.COMMERCE_PROFILE):
        raise LedgerError("dossier reviews another application profile")
    keys = frozenset(key for role in policy["reviewers"].values() for key in role["keys"].values())
    _check_no_role_overlap(target.state, keys)

    signed = dossier["statement"]["evidence"]
    engine = compute_commissioning
    resources = engine.resource_audit(source, pins, commerce=True)
    if engine.signed_artifact(request["files"]["metering"], signed["metering"]) != resources:
        raise LedgerError("signed commerce metering differs from certified replay")
    performance = engine.reviewed_performance(
        shadow, context, deployment, request["files"]["performance"], signed["performance"],
        engine.commerce_operations(shadow.compute_config()),
    )
    if any(report["operations"][name] > count
           for report in performance["platforms"].values() for name, count in resources["commerce_operations"].items()):
        raise LedgerError("commerce workload exceeds authenticated committed activity")

    evidence = digest("sovereign-financial-commerce-evidence-v1", {
        "chain": target.chain_id, "core": core_review.evidence_id, "release": release,
        "topology_sha256": topology, "application": result["evidence"], "context": deployment,
        "resources": digest("sovereign-financial-commerce-resource-v1", resources),
    })
    return ReviewedCommerce(target.chain_id, release, topology, core_review.evidence_id, evidence, keys)


def main(argv=None):
    from .unified_network import StandardCrypto
    from .unified_rules import StandardNativeLedger

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--genesis", required=True, type=Path)
    parser.add_argument("--compute", required=True, type=Path)
    parser.add_argument("--commerce", required=True, type=Path)
    parser.add_argument("--release", required=True)
    parser.add_argument("--topology", required=True)
    parser.add_argument("--at-unix", required=True, type=int)
    options = parser.parse_args(argv)
    target = StandardNativeLedger(read_json(options.genesis), StandardCrypto())
    parameters = {"release": options.release, "topology": options.topology, "at_unix": options.at_unix}
    core = compute_admission.verify(target, read_json(options.compute), **parameters)
    app = verify(target, read_json(options.commerce), core_review=core, **parameters)
    print(canonical({"chain": target.chain_id, "source": app.release_sha, "security": core.evidence_id,
                     "commerce": app.evidence_id, "financial_activation": "held"}).decode("ascii"))


if __name__ == "__main__":
    main()
