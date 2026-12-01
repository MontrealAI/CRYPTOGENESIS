"""Run the native checkpoint and recovery path with real independent-role PQ credentials."""

import argparse
from pathlib import Path
from time import perf_counter_ns, time

from cryptogenesis import archive, codec, crypto, history, pin_floor, wallet
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS
from cryptogenesis.sovereign_pq import digest

from . import native_checkpoint as trust
from .reserve_verifier import _ReplayCrypto, open_verifiers
from .unified_rules import UnifiedLedger


def committee(chain, role, standard):
    keys = {f"{role}-{index}": wallet.new_keys(standard, PQ_ONLY_ALGORITHMS) for index in range(4)}
    policy = {"schema": history.POLICY, "chain_id": chain, "version": 1, "witness_threshold": 3,
              "minimum_height": 1, "maximum_age_seconds": 3600,
              "witnesses": {name: {"threshold": 2,
                                   "keys": {suite: key.public_key for suite, key in keyset.items()}}
                            for name, keyset in keys.items()}}
    return policy, keys


def rehearse(args, verifier):
    started = perf_counter_ns()
    args.output.mkdir(mode=0o700)
    possession = wallet.read_json(args.campaign / "genesis-possession.json")
    witnesses, witness_keys = committee(args.chain, "witness", verifier.standard)
    custodians, custodian_keys = committee(args.chain, "custodian", verifier.standard)
    policies = trust.Policies(args.chain, witnesses, history.policy_digest(witnesses),
                              custodians, history.policy_digest(custodians), verifier)
    wallet.write_json(args.output / "witness-policy.json", witnesses)
    wallet.write_json(args.output / "pin-policy.json", custodians)
    source = args.campaign / "ledger.jsonl"
    prefix = args.output / "prefix.jsonl"
    with source.open("rb") as stream:
        header, first = [codec.loads(stream.readline(codec.MAX_BYTES + 2)) for _ in range(2)]
    archive.write_archive(prefix, header["genesis"], [first], crypto=verifier, ledger_type=UnifiedLedger)
    recovery = args.output / "recovery"

    def run(label, path, tip, *, initialize=False):
        candidate = trust.NativeArchive(path, possession, tip, policies, verifier)
        now = int(time())
        statement = candidate.prepare(issued_at=now, valid_until=now + 1800)
        approvals = [candidate.approve(args.output / name, statement, name, keys, initialize=initialize)
                     for name, keys in list(witness_keys.items())[:3]]
        bundle = history.assemble(approvals)
        for name in list(custodian_keys)[:3]:
            candidate.retain(args.output / name, bundle, name, initialize=initialize)
        challenge = pin_floor.challenge(*policies.pins, at_unix=int(time()), lifetime=300)
        responses = [trust.respond(args.output / name, policies, challenge, name, keys)
                     for name, keys in list(custodian_keys.items())[:3]]
        receipt = candidate.recover(recovery, bundle, challenge, responses)
        wallet.write_json(args.output / f"{label}-proof.json", {
            "checkpoint": bundle, "challenge": challenge, "responses": responses, "receipt": receipt,
        })
        return candidate, bundle, challenge, responses, receipt

    before, old_checkpoint, old_challenge, old_responses, old = run("prefix", prefix, args.prior_tip, initialize=True)
    after, bundle, challenge, responses, new = run("head", source, args.tip)
    if new["previous_anchor"] != old["anchor"] or new["anchor"]["height"] <= old["anchor"]["height"]:
        raise ValueError("recovery did not extend the protected prefix")
    restored = after.recover(args.output / "restore-after-client-loss", bundle, challenge, responses)
    if restored["anchor"] != new["anchor"] or restored["previous_anchor"] is not None:
        raise ValueError("independent custodian floors did not restore the exact head after client-state loss")
    historical = after.audit(wallet.read_json(args.output / "head-proof.json"),
                             at_unix=new["verified_at"], previous=old["anchor"])
    pointer = recovery / trust.RECOVERY
    protected = digest(pointer)
    refused = {}

    def rejects(name, operation, expected):
        try:
            operation()
        except ValueError as exc:
            if expected not in str(exc):
                raise
            refused[name] = str(exc)
        else:
            raise ValueError(f"native checkpoint accepted {name}")
        if digest(pointer) != protected:
            raise ValueError("rejected recovery changed the protected state")

    rejects("insufficient_custodian_quorum",
            lambda: after.recover(recovery, bundle, challenge, responses[:2]), "custodian quorum")
    rejects("duplicate_custodian_authority",
            lambda: after.recover(recovery, bundle, challenge, [responses[0]] * 3), "duplicate custodian")
    fresh = pin_floor.challenge(*policies.pins, at_unix=int(time()), lifetime=300)
    rejects("replayed_challenge_responses",
            lambda: after.recover(recovery, bundle, fresh, responses), "current challenge")
    rejects("previous_checkpoint_rollback",
            lambda: before.recover(recovery, old_checkpoint, old_challenge, old_responses), "rolls back")
    blocked_restore = args.output / "recovery-without-local-floor"
    rejects("stale_client_after_local_state_loss",
            lambda: before.recover(blocked_restore, old_checkpoint, challenge, responses), "exact proposed")
    if (blocked_restore / trust.RECOVERY).exists():
        raise ValueError("rejected client disaster recovery installed a checkpoint")
    bad_archive = trust.NativeArchive(prefix, possession, args.tip, policies, verifier)
    rejects("archive_prefix_substitution",
            lambda: bad_archive.recover(recovery, bundle, challenge, responses), "trusted final checkpoint")
    wrong_tip = trust.NativeArchive(source, possession, args.prior_tip, policies, verifier)
    rejects("independent_tip_substitution",
            lambda: wrong_tip.recover(recovery, bundle, challenge, responses), "trusted native tip")
    bad_possession = trust.NativeArchive(source, {}, args.tip, policies, verifier)
    rejects("missing_genesis_possession",
            lambda: bad_possession.recover(recovery, bundle, challenge, responses), "genesis possession")
    rejects("missing_witness_quorum",
            lambda: after.recover(recovery, bundle | {"approvals": {}}, challenge, responses), "witness quorum")
    rejects("custodian_without_retained_checkpoint",
            lambda: trust.respond(args.output / "empty", policies, challenge, "custodian-3",
                                  custodian_keys["custodian-3"]), "no protected native checkpoint")
    rejects("operator_floor_missing_after_enrollment",
            lambda: after.retain(args.output / "empty", bundle, "custodian-3"),
            "lacks its protected native floor")
    rejects("witness_readmitting_a_prior_height",
            lambda: before.approve(args.output / "witness-0", old_checkpoint["statement"], "witness-0",
                                   witness_keys["witness-0"]), "rolls back")
    rejects("custodian_readmitting_a_prior_height",
            lambda: before.retain(args.output / "custodian-0", old_checkpoint, "custodian-0"), "rolls back")
    rejects("expired_custodian_challenge",
            lambda: after.verify(bundle, challenge, responses, at_unix=challenge["valid_until"]), "expired")
    return {"schema": "cryptogenesis.unified-checkpoint-rehearsal.v1", "passed": True,
            "scope": "single-host valueless rehearsal with disjoint credentials and separate local state",
            "provider_identities": [verifier.bridge.identity, verifier.replacement.identity],
            "incumbent_provider": verifier.standard.version, "archive_sha256": digest(source),
            "prefix_sha256": digest(prefix), "protected_state_sha256": protected,
            "witness_policy_digest": policies.witness_digest, "pin_policy_digest": policies.pin_digest,
            "prefix": old, "head": new, "restored_after_client_loss": restored,
            "historical_audit": historical["historical_audit"], "rejected": refused,
            "elapsed_milliseconds": (perf_counter_ns() - started) // 1_000_000, "production_qualification": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("campaign", "output", "sqisign-archive", "faest-archive"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("chain", "tip", "prior-tip"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--cmake-root", type=Path)
    args = parser.parse_args(argv)
    try:
        with open_verifiers(args.sqisign_archive, args.faest_archive, cmake_root=args.cmake_root) as verifiers:
            report = rehearse(args, _ReplayCrypto(*verifiers))
        wallet.write_json(args.output / "report.json", report)
        print(codec.canonical(report).decode("ascii"))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"native checkpoint rehearsal refused: {exc}\n")


if __name__ == "__main__":
    main()
