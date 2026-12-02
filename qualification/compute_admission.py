"""Join independently qualified strict Compute evidence to an exact financial destination."""

from argparse import ArgumentParser
from hashlib import sha384, sha3_384
from os import fdopen
from pathlib import Path

from cryptogenesis.codec import MAX_BYTES, canonical, digest, loads
from cryptogenesis.financial_gate import ReviewedCompute
from cryptogenesis.history import _check_no_role_overlap
from cryptogenesis.ledger import LedgerError, _object
from cryptogenesis.wallet import read_json
from cryptogenesis.wallet_storage import regular_fd
from sovereign_compute import native
from sovereign_compute.proof_bundle import load_history

from . import compute_commissioning, production_profile


def verify(target, request, *, release, topology, at_unix, protected_keys=()):
    _object(request, {"history", "pins", "manifest", "policy", "dossier", "files"}, "financial Compute review package")
    proposed = target.genesis
    if (proposed.get("native_compute", {}).get("profile") != native.FINANCIAL_PROFILE
            or "financial_authority" not in proposed or "compute_admission" not in proposed):
        raise LedgerError("financial Compute review needs a prepared financial core profile")
    policy = request["policy"]
    if production_profile.reviewer_pin(policy) != proposed["compute_admission"]:
        raise LedgerError("reviewers differ from the prepared genesis authority")
    manifest = request["manifest"]
    destination = _object(manifest, label="reviewed workload manifest").get("financial_destination")
    if destination != {"chain": target.chain_id, "topology_sha256": topology}:
        raise LedgerError("review package has another financial destination")
    source = Path(request["history"])
    shadow = load_history(source, request["pins"])
    expected = {**proposed["native_compute"], "profile": native.STRICT_PROFILE}
    if "financial_authority" in shadow.genesis or shadow.genesis.get("native_compute") != expected:
        raise LedgerError("finite resource and fees differ from the reviewed valueless strict profile")
    result = compute_commissioning.verify(shadow, manifest, policy, proposed["compute_admission"], request["dossier"],
                                         request["files"], release=release, now=at_unix,
                                         protected_keys=protected_keys)
    reviewer_keys = frozenset(key for role in policy["reviewers"].values() for key in role["keys"].values())
    _check_no_role_overlap(target.state, reviewer_keys)
    resources = compute_commissioning.resource_audit(source, request["pins"])
    def signed_file(name):
        with fdopen(regular_fd(Path(request["files"][name])), "rb") as report:
            raw = report.read(MAX_BYTES + 1)
        fingerprint = sha384(raw).hexdigest() + ":" + sha3_384(raw).hexdigest()
        if fingerprint != request["dossier"]["statement"]["evidence"][name]:
            raise LedgerError("reviewed evidence bytes changed")
        return loads(raw)

    if signed_file("metering") != resources:
        raise LedgerError("signed metering evidence does not reproduce the strict resource audit")
    committed = resources["committed_actions_observed"]
    activity = {"invocations": committed.get("invoke", 0) + committed.get("agent_invoke", 0),
                "module_changes": committed.get("deploy", 0) + committed.get("upgrade", 0),
                "job_settlements": committed.get("job_settle", 0)}
    performance = signed_file("performance")
    if any(report["operations"][key] > limit for report in performance["platforms"].values()
           for key, limit in activity.items()):
        raise LedgerError("recorded workload exceeds authenticated committed activity")
    evidence = digest("sovereign-financial-compute-evidence-v1", {
        "chain": target.chain_id, "release": release, "topology_sha256": topology,
        "review": result["dossier"]["evidence"], "context": result["context"],
        "resources": digest("sovereign-financial-compute-resource-v1", resources),
    })
    return ReviewedCompute(target.chain_id, release, topology, evidence, reviewer_keys)


def main(argv=None):
    from .unified_network import StandardCrypto
    from .unified_rules import StandardNativeLedger

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--genesis", required=True, type=Path)
    parser.add_argument("--request", required=True, type=Path)
    parser.add_argument("--release", required=True)
    parser.add_argument("--topology", required=True)
    parser.add_argument("--at-unix", required=True, type=int)
    options = parser.parse_args(argv)
    target = StandardNativeLedger(read_json(options.genesis), StandardCrypto())
    checked = verify(target, read_json(options.request), release=options.release, topology=options.topology,
                     at_unix=options.at_unix)
    print(canonical({"profile": native.FINANCIAL_PROFILE, "chain": checked.chain_id, "source": checked.release_sha,
                     "security_evidence": checked.evidence_id, "financial_activation": "held"}).decode("ascii"))


if __name__ == "__main__":
    main()
