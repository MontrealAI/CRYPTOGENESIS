"""Rehearse a four-quorum checkpoint handover, interruption and post-handover recovery."""

import argparse
import copy
import os
from pathlib import Path
import time
from unittest.mock import patch

from cryptogenesis import archive, codec, history, pin_floor, wallet
from cryptogenesis.ledger import block_id
from cryptogenesis.sovereign_pq import digest

from . import native_checkpoint as native
from . import native_committee as renewal
from .native_checkpoint_rehearsal import committee
from .reserve_verifier import _ReplayCrypto, open_verifiers
from .unified_rules import UnifiedLedger


def checkpoint(source, directory, wallets, *, initialize):
    now = int(time.time())
    statement = source.prepare(issued_at=now, valid_until=now + 1800)
    w, c = wallets
    approvals = [source.approve(directory / name, statement, name, keys, initialize=initialize)
                 for name, keys in list(w.items())[:3]]
    bundle = history.assemble(approvals)
    for name in list(c)[:3]:
        source.retain(directory / name, bundle, name, initialize=initialize)
    request = pin_floor.challenge(*source.policies.pins, at_unix=int(time.time()), lifetime=300)
    responses = [native.respond(directory / name, source.policies, request, name, keys)
                 for name, keys in list(c.items())[:3]]
    return bundle, request, responses


def rehearse(args, backend):
    data = args.output
    data.mkdir(mode=0o700)
    ledger_path = args.campaign / "ledger.jsonl"
    possession = wallet.read_json(args.campaign / "genesis-possession.json")
    with ledger_path.open("rb") as stream:
        header, first = [codec.loads(stream.readline(codec.MAX_BYTES + 2)) for _ in range(2)]
    if block_id(first["body"]) != args.cutover:
        raise ValueError("first certified block differs from external activation pin")
    start = time.perf_counter_ns()
    prefix = data / "activation.jsonl"
    archive.write_archive(prefix, header["genesis"], [first], crypto=backend, ledger_type=UnifiedLedger)
    policies, keys = {}, {}
    for seat in renewal.SEATS:
        policy, keys[seat] = committee(args.chain, seat, backend.standard)
        policy["version"] = 1 if seat.startswith("outgoing-") else 2
        policies[seat] = policy
    pins = renewal.policy_pins(args.chain, args.cutover, policies)
    pin = renewal.commitment(pins)
    wallet.write_json(data / "policies.json", policies)
    wallet.write_json(data / "pins.json", pins)
    subject = renewal.Renewal(prefix, possession, policies, pins, pin, backend)
    ow, oc, iw, ic = renewal.SEATS
    old, new = subject.old_archive, subject.new_archive
    prior = checkpoint(old, data, [keys[ow], keys[oc]], initialize=True)
    client = data / "client"
    original = old.recover(client, *prior)
    recovery_file = client / native.RECOVERY
    wallet.write_json(data / "outgoing-proof.json", wallet.read_json(recovery_file)["proof"])
    old_digest = digest(recovery_file)
    target = checkpoint(new, data, [keys[iw], keys[ic]], initialize=True)
    refused = {}

    def reject(label, fn, reason):
        try:
            fn()
        except (ValueError, OSError) as error:
            if reason not in str(error):
                raise
            refused[label] = str(error)
        else:
            raise ValueError(f"accepted {label}")

    def vote(seat, *, ready=None):
        return [subject.vote(data / name, seat, name, credentials, incoming=ready)
                for name, credentials in list(keys[seat].items())[:3]]

    reject("outgoing_before_incoming_ready", lambda: vote(ow), "requested committee quorums")
    incoming = vote(iw) + vote(ic)
    ready = subject.assemble(incoming, ready_only=True)
    old_witness = vote(ow, ready=ready)
    old_custodian = vote(oc, ready=ready)
    votes = incoming + old_witness + old_custodian
    bundle = subject.assemble(votes)
    wallet.write_json(data / "certificate.json", bundle)
    if vote(ow, ready=ready) != old_witness:
        raise ValueError("a retried outgoing approval changed its durable decision")
    for seat in renewal.SEATS:
        partial = copy.deepcopy(bundle)
        partial["votes"][seat].pop(next(iter(partial["votes"][seat])))
        reject("insufficient_" + seat, lambda: subject.verify(partial), "quorum")
    weak = copy.deepcopy(bundle)
    first_name = next(iter(weak["votes"][iw]))
    first_signature = weak["votes"][iw][first_name]
    first_signature.pop(next(iter(first_signature)))
    reject("one_signature_family", lambda: subject.verify(weak), "dual-PQ signatures")
    reject("duplicate_vote", lambda: subject.assemble(votes + [votes[0]]), "duplicate")
    switched = copy.deepcopy(bundle)
    switched["plan"]["height"] += 1
    reject("wrong_activation_height", lambda: subject.verify(switched), "exact replayed handover")
    switched = copy.deepcopy(bundle)
    switched["plan"]["height"] = True
    reject("boolean_activation_height", lambda: subject.verify(switched), "exact replayed handover")
    switched = copy.deepcopy(bundle)
    left, right = list(switched["votes"][ic])[:2]
    switched["votes"][ic][left] = switched["votes"][ic][right]
    reject("substituted_voter", lambda: subject.verify(switched), "invalid incoming-custodian")
    reject("wrong_external_pin", lambda: renewal.Renewal(prefix, possession, policies, pins, args.chain, backend),
           "independent committee")
    weak_policies = copy.deepcopy(policies)
    weak_policies[ic]["maximum_age_seconds"] *= 2
    weak_pins = renewal.policy_pins(args.chain, args.cutover, weak_policies)
    reject("weakened_freshness", lambda: renewal.Renewal(prefix, possession, weak_policies, weak_pins,
           renewal.commitment(weak_pins), backend), "weakens")
    shared = copy.deepcopy(policies)
    shared[ic]["witnesses"][first_name.replace("witness", "custodian")] = next(iter(policies[ow]["witnesses"].values()))
    shared_pins = renewal.policy_pins(args.chain, args.cutover, shared)
    reject("outgoing_key_reenrolled_incoming", lambda: renewal.Renewal(prefix, possession, shared, shared_pins,
           renewal.commitment(shared_pins), backend), "disjoint old and new")
    # A completely different, legitimately ready successor must still lose once incumbents seal.
    alternate = dict(policies)
    alternate_keys = {}
    for seat in renewal.INCOMING:
        alt_policy, alternate_keys[seat] = committee(args.chain, "alternate-" + seat, backend.standard)
        alternate[seat] = alt_policy | {"version": 2}
    alt_pins = renewal.policy_pins(args.chain, args.cutover, alternate)
    other = renewal.Renewal(prefix, possession, alternate, alt_pins, renewal.commitment(alt_pins), backend)
    checkpoint(other.new_archive, data, [alternate_keys[iw], alternate_keys[ic]], initialize=True)
    alt_incoming = [other.vote(data / name, seat, name, pair) for seat in renewal.INCOMING
                    for name, pair in list(alternate_keys[seat].items())[:3]]
    alt_ready = other.assemble(alt_incoming, ready_only=True)
    for seat in renewal.SEATS[:2]:
        name, pair = next(iter(keys[seat].items()))
        reject("conflicting_ready_successor_" + seat,
               lambda: other.vote(data / name, seat, name, pair, incoming=alt_ready), "different renewal decision")
    name, keypair = next(iter(keys[ow].items()))
    reject("sealed_incumbent_witness", lambda: old.approve(data / name, prior[0]["statement"], name, keypair),
           "sealed its outgoing")
    name, keypair = next(iter(keys[oc].items()))
    reject("sealed_incumbent_custodian_respond", lambda: native.respond(data / name, old.policies, prior[1], name,
           keypair), "sealed its outgoing")
    reject("sealed_incumbent_custodian_retain", lambda: old.retain(data / name, prior[0], name), "sealed its outgoing")
    reject("missing_incoming_retention", lambda: subject.install(client, bundle, target[0], target[1], target[2][:2]),
           "custodian quorum")
    reject("old_responses_on_new_challenge", lambda: subject.install(client, bundle, target[0], target[1], prior[2]),
           "current challenge")
    reject("client_has_no_old_floor", lambda: subject.install(data / "unprovisioned", bundle, *target),
           "independently installed old client floor")
    incoming_only = data / "incoming-only"
    new.recover(incoming_only, *target)
    incoming_digest = digest(incoming_only / native.RECOVERY)
    reject("incoming_only_client_cannot_claim_retry", lambda: subject.install(incoming_only, bundle, *target),
           "no retained certificate for this handover")
    if digest(incoming_only / native.RECOVERY) != incoming_digest or list(incoming_only.glob("native-renewal-*.json")):
        raise ValueError("rejected incoming-only retry modified protected state")
    if digest(recovery_file) != old_digest or list(client.glob("native-renewal-*.json")):
        raise ValueError("a refused installation changed the active client state or its certificate evidence")

    # Simulate loss immediately before the durable pointer replacement, after the evidence is saved.
    original_replace = os.replace

    def interrupt(src, dst):
        if Path(dst) == recovery_file:
            raise OSError("simulated interrupted activation write")
        return original_replace(src, dst)

    with patch.object(os, "replace", interrupt):
        reject("interrupted_pointer_write", lambda: subject.install(client, bundle, *target), "interrupted activation")
    if digest(recovery_file) != old_digest or not list(client.glob("native-renewal-*.json")):
        raise ValueError("interruption changed the old floor or lost the verified certificate")
    activated = subject.install(client, bundle, *target)
    repeated = subject.install(client, bundle, *target)
    if activated["current"] != repeated["current"] or activated["balances"] != original["balances"]:
        raise ValueError("cutover retry or ownership differs at the handover")
    wallet.write_json(data / "activation-proof.json", wallet.read_json(recovery_file)["proof"])
    reject("retired_committee_client_rollback", lambda: old.recover(client, *prior), "different operator or pin policy")
    successor = native.NativeArchive(ledger_path, possession, args.tip, subject.new, backend)
    final_checkpoint = checkpoint(successor, data, [keys[iw], keys[ic]], initialize=False)
    final = successor.recover(client, *final_checkpoint)
    wallet.write_json(data / "post-handover-proof.json", wallet.read_json(recovery_file)["proof"])
    audit = successor.audit(wallet.read_json(data / "post-handover-proof.json"), at_unix=final["verified_at"],
                           previous=activated["current"])
    if final["anchor"]["height"] <= activated["current"]["height"] or not audit["historical_audit"]:
        raise ValueError("the new committees failed to resume independently replayable recovery")
    reject("repeat_after_newer_floor", lambda: subject.install(client, bundle, *target), "already advanced")
    return {"schema": "cryptogenesis.native-committee-rehearsal.v1", "passed": True,
            "providers": [backend.bridge.identity, backend.replacement.identity],
            "standard_provider": backend.standard.version, "external_pins_digest": pin,
            "archive_sha256": digest(ledger_path), "certificate_sha256": digest(data / "certificate.json"),
            "elapsed_ms_after_verifier_builds": (time.perf_counter_ns() - start) // 1_000_000,
            "rejected": refused, "old_anchor": original["anchor"], "installed": activated, "final": final,
            "scope": "four two-family quorums on one disposable host", "production_qualification": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("campaign", "output", "sqisign-archive", "faest-archive"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("chain", "tip", "cutover"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--cmake-root", type=Path)
    args = parser.parse_args()
    with open_verifiers(args.sqisign_archive, args.faest_archive, cmake_root=args.cmake_root) as providers:
        report = rehearse(args, _ReplayCrypto(*providers))
    wallet.write_json(args.output / "report.json", report)
    print(codec.canonical(report).decode("ascii"))


if __name__ == "__main__":
    main()
