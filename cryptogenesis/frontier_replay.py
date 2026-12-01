"""Reconsider blocked defensive research using a verified source-observer receipt."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .codec import canonical
from .public_observations import MAX_SOURCE_BYTES, PUBLIC_SOURCES
from .research_storage import HEX, directory, retain, retained, sha256
from .source_monitor import ADVISORY_SCHEMA, checked_receipt

SCHEMA = "cryptogenesis.research.frontier-replay.v1"
PORTFOLIO = {
    "independent-third-pq-family": {
        "purpose": "Restore cryptographic diversity with an independently qualified additional signature family.",
        "blocker": "The reserve laboratory uses variants of each candidate's own submission.",
        "prior_evidence": "docs/SOVEREIGN-PQ.md",
        "evidence_needed": "Confirm the publisher revision and establish implementation independence, interoperability, and assumption diversity.",
        "sources": ["nist_ir_8610", "nist_pq_signatures_round_3", "cirg_statement_001", "anthropic_lattice_readme"],
    },
    "recover-after-pq-family-loss": {
        "purpose": "Preserve ownership and resume legitimate finality after losing a post-quantum family.",
        "blocker": "The qualified two-family profile halts after loss of either enrolled family.",
        "prior_evidence": "docs/SOVEREIGN-PQ-ONLY-LAUNCH.md",
        "evidence_needed": "Demonstrate prepared recovery and an authenticated migration under the declared failure model, with unchanged ownership and finality requirements.",
        "sources": ["nist_fips_204", "nist_fips_205", "nist_ir_8547", "nist_sp_800_208",
                    "ietf_composite_signatures", "nist_ir_8610", "nist_pq_signatures_round_3",
                    "cirg_statement_001", "anthropic_lattice_readme"],
    },
    "verification-provider-continuity": {
        "purpose": "Keep certified historical replay available through a verifier dependency transition.",
        "blocker": "Verified cross-provider signatures cover pinned versions. A changed verifier requires new qualification.",
        "prior_evidence": "docs/SOVEREIGN-SIGNATURE-INTEROP.md",
        "evidence_needed": "Confirm affected installed versions and independently replay the same signed histories and known-answer vectors.",
        "sources": ["nist_fips_204", "nist_fips_205", "openssl_35_advisories", "debian_openssl_advisories"],
    },
    "independent-witness-operation": {
        "purpose": "Maintain checkpoint continuity across independent operators.",
        "blocker": "The hosted witness cohorts depend on a single administration platform.",
        "prior_evidence": "docs/HOSTED-CEREMONY-REPLAY.md",
        "evidence_needed": "Qualify receipt verification and a separate authenticated path for initial pins, then demonstrate sustained independently operated witnesses.",
        "sources": ["ietf_scitt_mmr_receipts"],
    },
}


def observed_source(observation, name):
    row = observation["sources"].get(name)
    if (type(row) is not dict or row.get("url") != PUBLIC_SOURCES[name] or row.get("status") != "observed"
            or type(row.get("sha256")) is not str or HEX.fullmatch(row["sha256"]) is None
            or type(row.get("bytes")) is not int or not 1 <= row["bytes"] <= MAX_SOURCE_BYTES):
        raise ValueError(f"source observation is missing valid observed evidence for {name}")
    return row


def verify_advisory(observer, advisory_receipt):
    for store in (observer, observer / "advisories", observer / "source-observations"):
        if store.is_symlink() or not store.is_dir():
            raise ValueError("observer records must be in existing directories")
    advisory = retained(observer / "advisories", advisory_receipt)
    if (type(advisory) is not dict or advisory.get("schema") != ADVISORY_SCHEMA
            or advisory.get("status") != "human-review-required" or advisory.get("approval_authority") is not False):
        raise ValueError("expected a source-monitor review advisory without approval authority")
    observations = advisory.get("observations")
    changes = advisory.get("changed_sources")
    if (type(observations) is not dict or set(observations) != {"before", "after"}
            or type(changes) is not dict or not changes or not changes.keys() <= PUBLIC_SOURCES.keys()):
        raise ValueError("advisory must identify known source changes and before/after receipts")
    before_id, after_id = observations["before"], observations["after"]
    before = checked_receipt(observer, before_id)
    after = checked_receipt(observer, after_id)
    if after.get("prior_receipt") != before_id:
        raise ValueError("observations are not linked in the declared order")
    observed_changes = {name for name, row in after["sources"].items()
                        if type(row) is dict and row.get("change") == "review_source_change"}
    if changes.keys() != observed_changes:
        raise ValueError("advisory changes do not match the observation")

    evidence = {}
    loaded = {before_id: before}
    for name, declared in sorted(changes.items()):
        last = before["sources"].get(name)
        if (type(last) is not dict or last.get("url") != PUBLIC_SOURCES[name]
                or last.get("status") not in ("observed", "unavailable")):
            raise ValueError(f"preceding observation is missing the expected source {name}")
        if last["status"] == "observed":
            prior_id, prior_digest = before_id, last.get("sha256")
        else:
            prior_id, prior_digest = last.get("last_observed_receipt"), last.get("last_observed_sha256")
        if type(prior_id) is not str or HEX.fullmatch(prior_id) is None:
            raise ValueError(f"preceding observation lacks a verified prior receipt for {name}")
        if prior_id not in loaded:
            loaded[prior_id] = checked_receipt(observer, prior_id)
        prior = observed_source(loaded[prior_id], name)
        current = observed_source(after, name)
        expected = {"url": PUBLIC_SOURCES[name], "previous_sha256": prior["sha256"],
                    "prior_successful_receipt": prior_id, "observed_sha256": current["sha256"]}
        if (declared != expected or prior["sha256"] != prior_digest or prior["sha256"] == current["sha256"]
                or current.get("last_observed_receipt") != prior_id
                or current.get("last_observed_sha256") != prior_digest):
            raise ValueError(f"advisory disagrees with the verified source observations for {name}")
        evidence[name] = {**expected, "previous_bytes": prior["bytes"], "observed_bytes": current["bytes"]}
        for label, row in (("previous", prior), ("observed", current)):
            if "payload_sha256" in row:
                if row["payload_sha256"] != row["sha256"]:
                    raise ValueError("public source body commitment disagrees with observed bytes")
                evidence[name][label + "_body_retained"] = True
    return observations, evidence


def replay(observer_state, state, advisory_receipt):
    observer, output = Path(observer_state), Path(state)
    if output.resolve().is_relative_to(observer.resolve()):
        raise ValueError("replay output must be outside the read-only observer state")
    observations, changes = verify_advisory(observer, advisory_receipt)
    decisions = {}
    for name, objective in PORTFOLIO.items():
        affected = sorted(set(objective["sources"]) & changes.keys())
        decisions[name] = {**objective, "changed_sources": affected,
                           "review_status": "reopened" if affected else "unchanged",
                           "blocker_status": "unresolved"}
    result = {
        "schema": SCHEMA, "approval_authority": False,
        "advisory_receipt": advisory_receipt, "observations": observations, "changes": changes,
        "portfolio_sha256": sha256(canonical(PORTFOLIO)), "objectives": decisions,
        "evidence_scope": "Verified observer receipt links and source byte digests. Publisher confirmation and qualification are pending.",
    }
    receipt = retain(directory(output) / "frontier-replays", result)
    return {**result, "replay_receipt": receipt}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--observer-state", type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--advisory", metavar="SHA256")
    action.add_argument("--show-replay", metavar="SHA256")
    options = parser.parse_args(argv)
    if bool(options.observer_state) != bool(options.advisory):
        parser.error("--observer-state is required with --advisory only")
    try:
        if options.advisory:
            result = replay(options.observer_state, options.state, options.advisory)
        else:
            result = retained(options.state / "frontier-replays", options.show_replay)
            if (type(result) is not dict or result.get("schema") != SCHEMA
                    or result.get("approval_authority") is not False):
                raise ValueError("receipt does not identify an advisory frontier replay")
            result["replay_receipt"] = options.show_replay
    except (OSError, ValueError) as error:
        parser.exit(1, f"frontier replay: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
