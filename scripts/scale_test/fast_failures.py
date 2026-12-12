"""Offline Linux TEST regression. No dispatch, listener, keys or qualification credit.

Use CPython 3.12 on Linux and the publicly exported diagnostic from
https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/48913568813/artifacts/16590156621
Check the archive SHA-256 against GitHub and ARCHIVE before installing its wheel.
Use a fresh venv and pip install --no-index --no-deps with just that wheel.
python -I -B scripts/scale_test/fast_failures.py ARTIFACT.zip --libcrypto PATH
Only the event scheduler uses logical time. Every proof, state transition and
resource observation uses the installed implementation and ordinary clocks.
"""
import argparse
from contextlib import closing
from copy import deepcopy
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
from sched import scheduler
import sys
import sysconfig
import tracemalloc
from tempfile import TemporaryDirectory
from time import monotonic_ns, process_time_ns
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
if __package__:
    from . import federation_capacity as cap
else:
    sys.path.insert(0, str(HERE))
    import federation_capacity as cap

ARCHIVE = "6a74fb9acd8204b32e580b6fba8c98b676029cc664df676a58873be8106873ab"
WHEEL = "be267ace4d6908e9f65efa58f5dfccae37cfdbbd138ab9a74088f8e76ef741e8"
PROVIDER = "95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab"
# Public #184 comments. The sampled peak alone did not detect these failures.
OOM_CASES = [(7632351077, 3037098, 6, 8), (7633419795, 3049793, 8, 9)]
RETAINED_LIMIT = 8 * 1024**2
DIAGNOSTIC_SOURCE = "cbe3216694ef309636b76709e4e9cb6f5fb9cb11"
DIAGNOSTIC_TREE = "a0a0dda593068cb88cab2723b309dbcb72723232"
PINS = {
    "receipts/h444-input.json": "251bb59241cd05114852189d6b27a35b70e6cf522a22c1283b1167888ff4729f",
    "receipts/parked-h482.json": "9cad59089d6cbb833a815c7ab740ee6e9cf168805428bdccdaabdbe70992eb05",
    "stage-plan.json": "60bb051518af2d12a374e8defa3996743b8ae21640eaaec0ff6d631aa5f294a6",
    "federation_capacity.py": "20d577a85ccf9c3b3b1b580503edeee23fb19675dab8e27e3d5a9c3ce3e2bcbf",
    "restart_probe.py": "b8a654157803167a241709fffc6c61f61a0dac5a1ab18cb5e1ef89c614bc4ac6",
}
# One verified alternate application quorum per duty height, same native tip.
COMPACT_BYTES = 20343854


def require(test, reason):
    if not test:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def unpack(archive, library, root):
    require(sys.flags.isolated and __debug__ and sys.flags.dont_write_bytecode, "require -I -B")
    require(digest(library) == PROVIDER, "wrong installed TEST provider")
    os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"] = str(library.resolve())
    with archive.open("rb") as stream:
        require(file_digest(stream, "sha256").hexdigest() == ARCHIVE, "wrong diagnostic archive")
        stream.seek(0)
        with ZipFile(stream) as z:
            require(z.read("source-tree.txt").decode().split() == [DIAGNOSTIC_SOURCE, DIAGNOSTIC_TREE],
                    "unexpected diagnostic source")
            wheel, = (name for name in z.namelist() if name.endswith(".whl"))
            require(sha256(z.read(wheel)).hexdigest() == WHEEL, "wrong wheel")
            site = Path(sysconfig.get_paths()["purelib"])
            files = json.loads(z.read("installed-files.json"))
            require(len(files) == 921 and all(digest(site / p) == d for p, d in files),
                    "installed file mismatch")
            for name in z.namelist():
                if name.startswith(("nine/native/seals/", "nine/native/duties/", "nine/native/contacts/")) or name in (
                        "nine/native/genesis.json", "nine/native/verified-local-stage.json"):
                    z.extract(name, root)
    return root / "nine/native"


def check_restart(row, height, tip):
    require(row["height"] == height and row["tip"] == tip and row["active"] is False
            and row["signing"] is False and row["within_100s"] is True
            and type(row["visible_ms"]) is int and 0 < row["visible_ms"] <= 100000
            and all(type(value) is int for value in row["calls"].values())
            and row["calls"] == dict(native_open=1, discovery=1, proof_load=2*height,
                                     round_verification=height, visible=1),
            "duplicate, incomplete, late or authorized parked restart")


def refusal_cases(receipt):
    cap.diagnostic_nine(receipt)
    cases = {}
    for comment, pss, before, after in OOM_CASES:
        cases[f"oom_184_{comment}"] = dict(peak_pss_kib=pss, kernel_oom_kills=after-before)
    cases["over_pss"] = dict(peak_pss_kib=cap.LIMITS["peak_pss_kib"] + 1)
    cases["over_cpu"] = dict(mean_cpu_cores=cap.LIMITS["max_average_cpu_cores"] + .001)
    cases["short_workspace"] = dict(workspace_free_bytes_minimum_sampled=cap.LIMITS["minimum_workspace_free_bytes"] - 1)
    cases["cold_recovery_timeout"] = dict(cold_recovery_ms=cap.LIMITS["max_cold_proof_recovery_ms"] + 1)
    # Keep the derived ratio and legacy comparison consistent. The reservation
    # must be the sole reason for the one-byte rejection.
    def boundary(size):
        return dict(shared_pool_bytes=size, same_subsets_legacy_bytes=cap.PROOF_BYTES + 2,
                    bytes_per_checkpoint=size / 41)
    limit = deepcopy(receipt)
    limit["metrics"].update(boundary(cap.PROOF_BYTES))
    cap.diagnostic_nine(limit)
    cases["proof_overflow"] = boundary(cap.PROOF_BYTES + 1)
    for case, metrics in cases.items():
        changed = deepcopy(receipt)
        changed["metrics"].update(metrics)
        try:
            cap.diagnostic_nine(changed)
        except ValueError as exc:
            require(str(exc) == "trial exceeded resource limits", "wrong refusal")
        else:
            raise ValueError("accepted " + case)
    restart_cases = dict(timeout=dict(start_to_visible_ms=100001), signing=dict(signing_keys_loaded=True),
                         stale_tip=dict(tip="stale"), incomplete=dict(proof_count=37))
    for case, fields in restart_cases.items():
        changed = deepcopy(receipt)
        changed["parked_restart"].update(fields)
        try:
            cap.diagnostic_nine(changed)
        except ValueError as exc:
            require(str(exc) == "missing or stale parked restart", "wrong restart refusal")
        else:
            raise ValueError("accepted " + case)
    return dict(metrics=cases, parked_restart=restart_cases)


def memory_probe(source):
    """Stop at a small Python retention threshold, without starving any process.

    Report observed heap allocations, not an OOM reproduction or process PSS.
    The separate historical kill deltas exercise the original admission checks.
    """
    from cryptogenesis.wallet import read_json
    from qualification import proof_components as proofs

    entries = sorted((source / "seals").iterdir())
    anchors = [read_json(e / "manifest.json")["anchor"] for e in entries]

    def run(retain):
        held = []
        start = process_time_ns()
        tracemalloc.start()
        try:
            for height, (entry, anchor) in enumerate(zip(entries, anchors, strict=True), 1):
                obj = proofs.load(entry, "seal", anchor)
                if retain:
                    held.append(obj)
                del obj
                current, peak = tracemalloc.get_traced_memory()
                if current >= RETAINED_LIMIT:
                    break
            return dict(heights=height, retained_heap_bytes=current, peak_heap_bytes=peak,
                        cpu_seconds=(process_time_ns()-start)/1e9, stopped_at_threshold=current >= RETAINED_LIMIT)
        finally:
            tracemalloc.stop()

    streamed, held = run(False), run(True)
    require(streamed["heights"] == 41 and not streamed["stopped_at_threshold"] and held["stopped_at_threshold"],
            "expected retention threshold only for the deliberately retained copies")
    return dict(synthetic_retention_threshold_bytes=RETAINED_LIMIT, released_per_height=streamed,
                deliberately_retained=held)


def reserve(root, folder):
    from qualification.shared_proof_reservation import SharedProofReservation
    directory = root / folder
    directory.mkdir()
    SharedProofReservation.create(directory, cap.PROOF_BYTES)
    store = SharedProofReservation(directory, cap.PROOF_BYTES)
    # Model already committed space, without writing filler or editing a live DB.
    occupied = cap.PROOF_BYTES - COMPACT_BYTES
    store.database.execute("UPDATE budget SET reserved=? WHERE slot=1", (occupied,))
    store.database.execute("INSERT INTO content VALUES ('fixture-occupancy', ?)", (occupied,))
    return store


def accounting(store):
    return store.database.execute(
        "SELECT reserved, (SELECT sum(bytes) FROM content), (SELECT count(*) FROM content) FROM budget"
    ).fetchone()


def attempt(store, action, *args):
    from cryptogenesis.ledger import LedgerError
    before = accounting(store)
    try:
        action(*args)
    except LedgerError as exc:
        require(str(exc) == "shared certified TEST proof storage reservation exhausted" and
                before == accounting(store), "unexpected error or partial reservation")
        return False
    return True


def replay(root, source, library, receipt):
    from cryptogenesis import ledger, native_committee_handoff as election, validator_registry_governance as registry
    from cryptogenesis.wallet import read_json
    from qualification import proof_components as proofs
    from qualification.consensus_scale_ramp import checkpoint
    from qualification.public_retention_profile import measure
    from qualification.unified_network import verify_certified
    from qualification.unified_rules import StandardNativeLedger
    from qualification.shared_proof_reservation import SharedProofReservation
    if __package__:
        from .restart_probe import probe
    else:
        from restart_probe import probe

    chain = StandardNativeLedger(read_json(source / "genesis.json"))
    require(chain.committee_test and chain.genesis["native_asset"]["symbol"] == "TEST", "TEST only")
    audit = receipt["duty_audit"]
    tick = legacy_refused = alternates = votes = included = 0
    roles, certified, events, collected = set(), set(), [], []
    extra = startup = None

    def advance(delay):
        nonlocal tick
        tick += delay

    def save(obj, anchor, tag):
        nonlocal legacy_refused
        prepared = proofs.prepare(obj, "seal", anchor)
        if not legacy_refused and not attempt(legacy, legacy.reserve, prepared):
            legacy_refused = tick
        target = root / "public" / f"{tick}-{tag}"
        compact.publish(target, prepared)
        require(proofs.load(target, "seal", anchor) == obj, "changed public proof")

    def step():
        nonlocal chain, alternates, extra, votes, included
        require(tick == chain.height + 1, "logical clock skipped history")
        name = f"{tick:08d}"
        anchor = proofs.anchor(chain)
        obj = proofs.load(source / "seals" / name, "seal", anchor)
        block = obj["seal"]["native_block"]
        advanced = verify_certified(chain, obj["seal"])
        save(obj, anchor, "original")
        for tx in block["body"]["transactions"]:
            if tx["body"]["kind"] == ledger.SOV_DYNAMIC_ROSTER_OPERATION:
                change = tx["body"]["payload"]["change"]
                if change["kind"] in (registry.REGISTER, registry.EXIT, registry.ROTATE_TEST_KEYS, election.ROTATE):
                    events.append([tick, change["kind"]])
        if 19 <= tick <= 38:
            row = read_json(source / "duties" / (name + ".json"))
            proposal = ledger.block_id(block["body"])
            cert, outbox = block["certificate"], row["performed_outbox"]
            scheduled = set(chain._state["validators"])
            require(row["parent"] == chain.tip and row["proposal"] == proposal and row["height"] == tick
                    and set(cert) | set(outbox) == scheduled, "missing or shifted vote")
            for role, sigs in outbox.items():
                chain.validate_vote(block["body"], dict(validator=role, block_id=proposal, signatures=sigs))
            roles.update(scheduled)
            certified.update(cert)
            votes += len(scheduled)
            included += len(cert)
            # Reconstruct another valid threshold subset, never fabricate a vote.
            other = sorted(set(outbox) - set(cert))[0]
            for removed in [sorted(cert)[-1], *([] if extra else [sorted(cert)[0]])]:
                variant = deepcopy(obj)
                new = variant["seal"]["native_block"]["certificate"]
                del new[removed]
                new[other] = outbox[other]
                require(checkpoint(verify_certified(chain, variant["seal"])) == checkpoint(advanced),
                        "changed alternate checkpoint")
                if removed == sorted(cert)[-1]:
                    save(variant, anchor, "alternate")
                    alternates += 1
                else:
                    extra = proofs.prepare(variant, "seal", anchor)
        collected.append(dict(height=tick, election_epoch=advanced._state[election.FIELD]["selection_epoch"],
                              checkpoint=checkpoint(advanced)))
        chain = advanced

    def restart():
        nonlocal startup
        require(chain.height == tick == 38, "wrong restart checkpoint")
        startup = probe(source, receipt["parked_restart"]["role"], library, checkpoint(chain))
        check_restart(startup, tick, chain.tip)
        events.append([tick, "read_only_restart"])

    timer = scheduler(lambda: tick, advance)
    for h in range(1, 42):
        timer.enterabs(h, 0, step)
    timer.enterabs(38, 1, restart)
    with closing(reserve(root, "legacy")) as legacy, closing(reserve(root, "compact")) as compact:
        timer.run()
        full = accounting(compact)
        require(full[0] == full[1] == cap.PROOF_BYTES and legacy_refused and alternates == 20,
                "reservation boundary changed")
    with closing(SharedProofReservation(root / "compact", cap.PROOF_BYTES)) as reopened:
        target = root / "overflow"
        require(not attempt(reopened, reopened.publish, target, extra) and not target.exists()
                and accounting(reopened) == full, "overflow on reopen must be atomic")
        reopened.publish(root / "duplicate", proofs.prepare(
            proofs.load(root / "public/19-alternate", "seal", extra.manifest["anchor"]),
            "seal", extra.manifest["anchor"]))
        require(accounting(reopened) == full, "duplicate charged")
        # Remove only the simulated occupation of this temporary fixture.
        # The installed public inventory audit must now reconcile every real byte.
        reopened.database.execute("DELETE FROM content WHERE identity='fixture-occupancy'")
        reopened.database.execute("UPDATE budget SET reserved=reserved-? WHERE slot=1",
                                  (cap.PROOF_BYTES - COMPACT_BYTES,))
    inventory = measure(root / "compact", chain.chain_id, collected, cap.PROOF_BYTES)
    actual = inventory["reserved_bytes"]
    prior = inventory["legacy_layout_bytes_for_same_manifests"]
    require(actual == COMPACT_BYTES and prior > actual and legacy_refused == 35,
            "public proof inventory or first refusal changed")
    expected = [[h, registry.REGISTER] for h in range(2, 11, 2)]
    expected += [[h, election.ROTATE] for h in [12,15,*range(20,39,2)]]
    expected += [[38, "read_only_restart"], [39, registry.EXIT], [40, registry.ROTATE_TEST_KEYS]]
    require(events == expected and checkpoint(chain) == audit["checkpoint"]
            and (votes, included, len(roles), len(certified)) == (98, 78, 9, 8), "lifecycle or vote mismatch")
    return dict(logical_events=events, terminal_height=chain.height, original_performers=len(roles),
                original_included_identities=len(certified), performed_duties=votes, included_duties=included,
                parked_restart=startup, alternate_subsets=alternates, compact_public_bytes=actual,
                legacy_public_bytes=prior, saved_public_bytes=prior-actual,
                synthetic_occupied_bytes=cap.PROOF_BYTES-COMPACT_BYTES, legacy_first_refused_height=legacy_refused,
                atomic_refusal_after_reopen=True, duplicate_free=True)


def counter(path, key):
    return next(int(row.split()[1]) for row in Path(path).read_text().splitlines() if row.split()[0] == key)


def main():
    import resource

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--libcrypto", type=Path, required=True)
    args = parser.parse_args()
    start, cpu = monotonic_ns(), process_time_ns()
    kills = counter("/proc/vmstat", "oom_kill")
    logical = counter("/proc/self/io", "wchar:")
    writes = counter("/proc/self/io", "write_bytes:")
    for name, pin in PINS.items():
        require(digest(HERE / name) == pin, "unexpected diagnostic input " + name)
    old = HERE / "receipts/parked-h482.json"
    adverse = json.loads(old.read_bytes())
    exhausted = json.loads((HERE / "receipts/h444-input.json").read_bytes())
    require(exhausted["gate_pass"] is False and exhausted["certified_prefix"] == 444
            and adverse["original"]["qualified"] is False and adverse["original"]["repeat"] == "skipped"
            and adverse["after_wheel_sha256"] == WHEEL, "inconsistent history")
    tip = adverse["before"]["tip"]
    try:
        check_restart(adverse["before"], 482, tip)
    except ValueError:
        pass
    else:
        raise ValueError("accepted historical duplicate replay")
    check_restart(adverse["after"], 482, tip)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        source = unpack(args.archive, args.libcrypto, root)
        receipt = json.loads((source / "verified-local-stage.json").read_bytes())
        refusals = refusal_cases(receipt)
        memory = memory_probe(source)
        result = replay(root, source, args.libcrypto, receipt)
    delta = counter("/proc/vmstat", "oom_kill") - kills
    require(delta == 0, "kernel OOM counter changed")
    print(json.dumps(dict(scope="TEST offline regression only. Archived duty identities, no new live votes. "
                              "Synthetic occupancy and bounded Python retention. No historical timeout or OOM recreated.",
                          live_performers=0, live_included_identities=0, qualifying_trials=0, admission_authorized=False,
                          source=DIAGNOSTIC_SOURCE, tree=DIAGNOSTIC_TREE, pinned_inputs=PINS,
                          unqualified_historical_prefixes=[444, 482],
                          artifact_16590156621_sha256=ARCHIVE, wheel_sha256=WHEEL, libcrypto_sha256=PROVIDER,
                          script_sha256=digest(Path(__file__)), rejected_diagnostic_variants=refusals,
                          memory_scope="Python tracemalloc for decoded proofs. RSS for the full diagnostic.",
                          io_scope="Linux process wchar and write_bytes deltas. Zero write_bytes on tmpfs "
                                   "does not measure persistent physical writes.",
                          memory=memory, replay=result, parent_cpu_seconds=(process_time_ns()-cpu)/1e9,
                          parent_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          parent_logical_write_bytes=counter("/proc/self/io", "wchar:")-logical,
                          parent_write_bytes=counter("/proc/self/io", "write_bytes:")-writes,
                          kernel_oom_delta=delta, elapsed_seconds=(monotonic_ns()-start)/1e9),
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
