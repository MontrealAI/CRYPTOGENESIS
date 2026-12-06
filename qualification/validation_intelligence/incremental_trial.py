"""Qualify portable native succession against the retained R2 archives."""

from argparse import ArgumentParser
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from resource import RUSAGE_CHILDREN, getrusage
from shutil import copyfile, copytree
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns, time
from unittest.mock import patch

from cryptogenesis import history, ledger, wallet
from cryptogenesis.codec import canonical
from sovereign_compute import ordinary_job_archive

from .. import checkpoint_sync, native_history
from ..tokenogenesis.native_demo import KeylessCrypto
from ..unified_network import StandardCrypto
from ..unified_rules import StandardNativeLedger
from .engine import mission_id, read_document, receipt
from .incremental import TRUST, verify_successors
from .native import METHOD, evaluate_native_batch
from .native_batch_trial import missions_for


R2_MANIFEST = "600a14a8ac6dd3e04875d48c9e55888c81ae0d9eec3a24d3c93f41438794d071"
PROFILES = {
    "validation-r1": ("archive", "archive/trusted-mission.json", 7, 9),
    "productive-r2": ("productive-archive", "productive-trusted-pin.json", 8, 10),
}
EXPECTED_TERMINAL = ["PASS", "PASS", "PASS", "FAIL", "FAIL", "FAIL"]


def _verified_source(source):
    manifest = (source / "SHA256SUMS").read_bytes()
    if sha256(manifest).hexdigest() != R2_MANIFEST:
        raise ValueError("source archive differs from the independently authenticated R2 manifest")
    selected = {}
    for line in manifest.decode("ascii").splitlines():
        fingerprint, prefix = line.split("  ", 1)
        path = prefix.removeprefix("./")
        if path.startswith(("archive/", "productive-archive/")) or path == "productive-trusted-pin.json":
            incoming = source / path
            if sha256(incoming.read_bytes()).hexdigest() != fingerprint:
                raise ValueError(f"retained R2 file changed: {path}")
            selected[path] = incoming
    return selected


def _states(archive, terminal, heights):
    chain = StandardNativeLedger(read_document(archive / "genesis.json"), KeylessCrypto())
    read = native_history.seal_reader(archive / "seals")
    selected = {}
    for height in range(1, terminal["height"] + 1):
        chain = native_history.verify_certified(chain, read(height))
        if height in heights:
            selected[height] = chain
    final = checkpoint_sync.state_head(chain)
    if final != {"chain_id": terminal["chain_id"], "height": terminal["height"],
                 "state_root": terminal["state_root"], "block_id": terminal["tip"]}:
        raise ValueError("the original independent terminal pin does not match")
    return selected


def _witnesses(chain_id, backend):
    keys = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for name in ("observer-a", "observer-b")}
    policy = {"schema": history.POLICY, "chain_id": chain_id, "version": 1, "minimum_height": 1,
              "maximum_age_seconds": 900, "witness_threshold": 2,
              "witnesses": {name: {"threshold": len(pair), "keys": {
                  algorithm: key.public_key for algorithm, key in pair.items()
              }} for name, pair in keys.items()}}
    return keys, policy


def _portable(folder, chain, policy, keys, backend, issued):
    folder.mkdir(mode=0o700)
    head = checkpoint_sync.state_head(chain)
    pin = history.policy_digest(policy)
    statement = {**head, "schema": history.STATEMENT, "policy_digest": pin,
                 "policy_version": policy["version"], "issued_at": issued, "valid_until": issued + 900}
    fragments = [history._sign(name, pair, statement, policy, backend) for name, pair in keys.items()]
    wallet.write_json(folder / "checkpoint.json", history.assemble(fragments))
    checkpoint_sync.publish(chain, folder / "snapshot")
    return {"schema": TRUST, "policy": policy, "policy_pin": pin, "head": head}


def _checkpointed(mission, chain, label):
    head = checkpoint_sync.state_head(chain)
    pins = {"chain_id": head["chain_id"], "height": head["height"],
            "tip": head["block_id"], "state_root": head["state_root"]}
    return {**mission, "id": label, "claim": {**mission["claim"], **pins}}


def _r2(missions, archive):
    groups = {}
    for index, mission in enumerate(missions):
        groups.setdefault(mission["claim"]["height"], []).append((index, mission))
    output = [None] * len(missions)
    for indexed in groups.values():
        checked = evaluate_native_batch([item[1] for item in indexed], archive)
        for (index, _), result in zip(indexed, checked, strict=True):
            output[index] = result
    return output


def _conventional(missions, archive, portable, trust, checked_at):
    """Use the existing witness restore and one pass through the relevant certificates."""
    base = Path(portable)
    genesis = read_document(archive / "genesis.json")
    bundle = read_document(base / "checkpoint.json")
    manifest = read_document(base / "snapshot/manifest.json")
    ledger, keys = checkpoint_sync.restore_ledger(
        genesis, trust["head"]["chain_id"], trust["policy"], trust["policy_pin"], bundle, manifest,
        lambda commitment: read_document(base / "snapshot/pages" / checkpoint_sync.page_name(commitment)),
        at_unix=checked_at, minimum_height=trust["head"]["height"], backend=KeylessCrypto(),
    )
    if checkpoint_sync.state_head(ledger) != trust["head"]:
        raise ValueError("conventional reference restored another head")
    read = native_history.seal_reader(archive / "seals")
    output = [None] * len(missions)
    heights = sorted(set(row["claim"]["height"] for row in missions))
    for height in heights:
        while ledger.height < height:
            ledger = native_history.verify_certified(ledger, read(ledger.height + 1), witness_keys=keys)
        head = {"chain_id": ledger.chain_id, "height": height, "tip": ledger.tip,
                "state_root": ledger.state_commitment()}
        state = ledger.state["compute"]
        for index, mission in enumerate(missions):
            claim = mission["claim"]
            if claim["height"] != height:
                continue
            if any(claim[key] != value for key, value in head.items()):
                raise ValueError("conventional workload differs from the independent target")
            observed = head.copy()
            reason = "NATIVE_CHECKPOINT_VERIFIED"
            if "job" in claim:
                expected = claim["job"]
                actual = ordinary_job_archive.lookup(state, expected["id"])
                if actual is None:
                    reason = "JOB_MISSING"
                else:
                    observed["job"] = {"id": expected["id"], "spec": actual["spec"], "evidence": actual["evidence"],
                                       "amount": str(actual["amount"]), "status": actual["status"]}
                    if actual["escrow"] != 0 or observed["job"] != expected:
                        reason = "JOB_MISMATCH"
            output[index] = receipt(mission_id(mission), METHOD, "PASS" if reason == "NATIVE_CHECKPOINT_VERIFIED" else
                                    "FAIL", reason, observed, observed)
    return output


def _total_cpu():
    children = getrusage(RUSAGE_CHILDREN)
    return process_time_ns() + int((children.ru_utime + children.ru_stime) * 10**9)


def _measure(procedure):
    actual = native_history.verify_certified
    count = 0

    def counted(*args, **kwargs):
        nonlocal count
        count += 1
        return actual(*args, **kwargs)

    with patch.object(native_history, "verify_certified", counted):
        start, cpu = perf_counter_ns(), _total_cpu()
        result = procedure()
        canonical(result)
        measurement = {"elapsed_ns": perf_counter_ns() - start, "cpu_with_child_processes_ns": _total_cpu() - cpu,
                       "verified_seals": count}
    return result, measurement


def _prepare(profile, source, root, original_files, issued, backend):
    directory, trust_file, floor, successor = PROFILES[profile]
    root.mkdir()
    original = source / directory
    terminal = read_document(source / trust_file)
    template = missions_for(profile, original, terminal)
    terminal = template[0]["claim"]
    retained = _states(original, terminal, (floor, successor))
    for archive, height in (("full", 0), ("suffix", floor), ("successor-suffix", successor)):
        target = root / archive / "seals"
        target.mkdir(parents=True)
        copyfile(original_files[directory + "/genesis.json"], target.parent / "genesis.json")
        for number in range(height + 1, terminal["height"] + 1):
            name = f"{number:08d}.json"
            copyfile(original_files[directory + "/seals/" + name], target / name)
    keys, policy = _witnesses(terminal["chain_id"], backend)
    trust = _portable(root / "checkpoint", retained[floor], policy, keys, backend, issued)
    next_trust = _portable(root / "successor-checkpoint", retained[successor], policy, keys, backend, issued + 1)
    missions = template + [_checkpointed(template[0], retained[floor], "earlier-checkpoint"),
                           _checkpointed(template[1], retained[floor], "payment-before-settlement"),
                           _checkpointed(template[0], retained[successor], "intermediate-checkpoint")]
    for name, value in (("trust.json", trust), ("successor-trust.json", next_trust), ("missions.json", missions)):
        wallet.write_json(root / name, value)


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _controls(root, missions, trust, checked_at, valid):
    def run(rows, archive=None, base=None, pin=None, at=checked_at):
        return verify_successors(rows, archive or root / "suffix", checkpoint=base or root / "checkpoint",
                                 trust=pin or trust, as_of=at)

    def reasons(report):
        return [row["reason"] for row in report["receipts"]]

    next_trust = read_document(root / "successor-trust.json")
    fresh_tasks = [row for row in missions if row["claim"]["height"] >= next_trust["head"]["height"]]
    next_result = run(fresh_tasks, root / "successor-suffix", root / "successor-checkpoint", next_trust)
    expected = {row["mission"]: row for row in valid["receipts"]}
    _check(all(expected[row["mission"]] == row for row in next_result["receipts"]), "fresh anchor changed a receipt")
    _check(next_result["verified_seals"] < valid["verified_seals"], "witness succession did not shorten replay")
    wrong_policy = {**trust, "policy_pin": trust["head"]["block_id"]}
    changed = run(missions, pin=wrong_policy)
    old_floor = run(fresh_tasks, root / "successor-suffix", root / "successor-checkpoint")
    early = run(missions, at=checked_at - 5)
    too_late = run(missions, at=None)
    _check(set(reasons(changed)) == set(reasons(old_floor)) == {"WITNESSED_CHECKPOINT_REJECTED"},
           "a superseded policy or unexpected witness head was accepted")
    _check(set(reasons(early)) == set(reasons(too_late)) == {"WITNESS_OUTSIDE_VALIDITY"},
           "the witness time window did not gate acceptance")
    changed_root = deepcopy(missions)
    last_height = changed_root[-1]["claim"]["height"]
    for task in changed_root:
        if task["claim"]["height"] == last_height:
            task["claim"]["state_root"] = trust["head"]["state_root"]
    root_refusal = run(changed_root)
    _check(root_refusal["receipts"][-1]["reason"] == "CHECKPOINT_MISMATCH"
           and root_refusal["receipts"][0]["reason"] == "PREDECESSOR_UNVERIFIED", "wrong state root advanced acceptance")

    with TemporaryDirectory() as temporary:
        scratch = Path(temporary)
        partial = scratch / "suffix"
        copytree(root / "suffix", partial)
        (partial / "seals" / f"{last_height:08d}.json").unlink()
        interrupted = run(missions, partial)
        _check(interrupted["receipts"][-1]["reason"] == "NATIVE_EVIDENCE_UNAVAILABLE" and
               interrupted["receipts"][0]["reason"] == "PREDECESSOR_UNVERIFIED" and
               interrupted["receipts"][-3] == valid["receipts"][-3], "interruption changed accepted history")
        altered = scratch / "checkpoint"
        copytree(root / "checkpoint", altered)
        page = next((altered / "snapshot/pages").iterdir())
        page.write_bytes(canonical({"altered": True}))
        corrupted = run(missions, base=altered)
        _check(set(reasons(corrupted)) == {"WITNESSED_CHECKPOINT_REJECTED"}, "altered portable page was accepted")
    _check(run(missions) == valid, "retry after interruption did not reproduce signed evidence")
    return {"advanced_anchor_seals": next_result["verified_seals"], "replacement_policy": reasons(changed),
            "unexpected_anchor": reasons(old_floor), "not_yet_valid": reasons(early), "expired": reasons(too_late),
            "wrong_state_root": reasons(root_refusal), "missing_seal": reasons(interrupted),
            "altered_page": reasons(corrupted), "complete_retry": True}


def observe(root, profile, checked_at, *, repetitions=3):
    missions, trust = [read_document(root / name) for name in ("missions.json", "trust.json")]
    quoted = lambda: verify_successors(missions, root / "suffix", checkpoint=root / "checkpoint",
                                       trust=trust, as_of=checked_at)
    procedures = {
        "r2_separate_checkpoint_batches": lambda: _r2(missions, root / "full"),
        "one_pass_from_genesis": lambda: verify_successors(missions, root / "full")["receipts"],
        "conventional_witnessed_incremental": lambda: _conventional(missions, root / "suffix", root / "checkpoint",
                                                                     trust, checked_at),
        "r3_witnessed_incremental": lambda: quoted()["receipts"],
    }
    measurements, expected = {name: [] for name in procedures}, None
    order = list(procedures)
    for sample in range(repetitions):
        for name in order[sample:] + order[:sample]:
            output, costs = _measure(procedures[name])
            if expected is None:
                expected = output
            _check(output == expected, "comparators did not produce exact matching receipts")
            measurements[name].append(costs)
    checked = quoted()
    _check([row["status"] for row in expected[:6]] == EXPECTED_TERMINAL and expected[-2]["status"] == "FAIL",
           "archived rights and the before-settlement claim did not have their expected outcomes")
    _check(checked["receipts"] == expected, "reproduction changed an individual claim")
    output = {"profile": profile, "historical_as_of": checked_at, "exact_receipt_match": True,
              "measurements": measurements, "median_elapsed_ns": {
                  name: int(median(row["elapsed_ns"] for row in rows)) for name, rows in measurements.items()
              }, "controls": _controls(root, missions, trust, checked_at, checked)}
    return output, checked


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--retained-r2", type=Path, help="original independently authenticated R2 artifact")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args(argv)
    if args.verify == bool(args.retained_r2):
        parser.error("choose either --retained-r2 or --verify")
    output = args.output
    if args.verify:
        metadata = read_document(output / "campaign.json")
        for profile in PROFILES:
            root = output / profile
            observed, checked = observe(root, profile, metadata["historical_as_of"], repetitions=1)
            _check(checked == read_document(root / "expected.json"), "the consumer replay differs from the producer")
            _check(observed["controls"] == metadata["profiles"][profile]["controls"], "control outcome changed")
        print(canonical({"status": "VERIFIED", "profiles": list(PROFILES),
                         "retained_r2_manifest": R2_MANIFEST, "matched_receipts": len(PROFILES) * 9}).decode("ascii"))
        return
    output.mkdir(parents=True)
    source = args.retained_r2
    original = _verified_source(source)
    issued = int(time()) - 3600
    checked_at = issued + 4
    backend = StandardCrypto()
    metadata = {"schema": "validation-incremental-campaign-v1", "historical_as_of": checked_at,
                "retained_r2_manifest": R2_MANIFEST, "profiles": {},
                "scope": "certified valueless archives and separate witness keys under one laboratory administration"}
    for profile in PROFILES:
        root = output / profile
        _prepare(profile, source, root, original, issued, backend)
        report, checked = observe(root, profile, checked_at)
        metadata["profiles"][profile] = report
        wallet.write_json(root / "expected.json", checked)
    wallet.write_json(output / "campaign.json", metadata)
    print(canonical(metadata).decode("ascii"))


if __name__ == "__main__":
    main()
