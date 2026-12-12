"""Keyless TEST recovery from one protected, externally pinned public backup.

Run in an isolated fresh interpreter on the witness host. No operator directory,
signer, journal, network probe, service changes or promotion authority.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from multiprocessing import get_context
from contextlib import closing
from hashlib import file_digest, sha256
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import sys
from time import monotonic_ns, process_time_ns, time_ns
from zipfile import ZipFile, ZIP_DEFLATED

from cryptogenesis import wallet, ledger, codec, native_federation as fed
from qualification import committee_rotation_campaign as c, federation_rehearsal as drill
from qualification.federation_history_feed import FederationHistoryFeed
from qualification.unified_rules import StandardNativeStore
from qualification.validation_transcendence import require

VERSION = "signed-test-cold-49-v1"
STEPS = ("backup_access", "transfer", "restore", "proof_verification",
         "store_open", "catch_up", "durable_readback")
PATH = re.compile(r"genesis\.json|verified-feed/(?:genesis-\d+|\d{12})\.json|"
                  r"seals/\d{8}/(?:manifest\.json|parts/[a-f0-9]{64}\.(?:bin|pairs))")


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def pack(backup, destination):
    """Transfer only component paths, public geneses and certified feed entries."""
    require(not backup.is_symlink(), "linked backup")
    with destination.open("xb") as output:
        with ZipFile(output, "w", ZIP_DEFLATED, compresslevel=1) as archive:
            for path in drill.public_files(backup):
                name = path.relative_to(backup).as_posix()
                require(PATH.fullmatch(name) and path.is_file() and not path.is_symlink(),
                        "unexpected recovery entry")
                archive.write(path, name)
        output.flush()
        os.fsync(output.fileno())
    return dict(archive_sha256=digest(destination), archive_bytes=destination.stat().st_size,
                **drill.inventory(backup))


def unpack(path, target, pin):
    """Restore only the pinned bytes. Reject extra entries, links and expansion beyond the pin."""
    target.mkdir(mode=0o700)
    with ZipFile(path) as archive:
        files = archive.infolist()
        require(sum(x.file_size for x in files) == pin["bytes"] and
                len(files) == len({x.filename for x in files}), "incomplete or duplicate backup")
        for entry in files:
            require(PATH.fullmatch(entry.filename) and (entry.external_attr >> 28) == 8,
                    "non-public backup entry")
            dest = target / entry.filename
            dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with dest.open("xb") as out:
                out.write(archive.read(entry))
    require(drill.inventory(target) == {k: pin[k] for k in ("bytes", "backup_sha256")},
            "restored inventory differs from the independent pin")


def fetch(source, destination, expected, mark):
    require(not source.is_symlink() and source.is_file(), "missing backup provider")
    with source.open("rb") as stream, destination.open("xb") as out:
        mark("backup_access")
        total, h = 0, sha256()
        while chunk := stream.read(1024 * 1024):
            total += len(chunk)
            require(total <= expected["archive_bytes"], "oversized transfer")
            h.update(chunk)
            out.write(chunk)
        out.flush()
        os.fsync(out.fileno())
    require(total == expected["archive_bytes"] and h.hexdigest() == expected["archive_sha256"],
            "incomplete or substituted transfer")
    mark("transfer")


def advance(root, parent, end, store=None):
    for height in range(parent.height+1, end+1):
        seal = c.proof_components.load(root / "seals" / f"{height:08d}", "seal",
                                       c.proof_components.anchor(parent))["seal"]
        parent = c.verify_certified(parent, seal)
        if store is not None:
            store.commit(seal["native_block"])
    return parent


def decode_seal(folder):
    anchor = wallet.read_json(folder / "manifest.json")["anchor"]
    return anchor, c.proof_components.load(folder, "seal", anchor)["seal"]


def verify_prefix(root, initial, end):
    """Overlap decoding one next seal with native checks inside the timed interval.

    The file's parent is untrusted. Join in order and require exact equality
    with the certified parent before calling the ordinary native verifier.
    """
    parent = initial
    with ThreadPoolExecutor(1) as worker:
        current = worker.submit(decode_seal, root / "seals" / "00000001")
        for h in range(1, end+1):
            declared, seal = current.result()
            require(codec.canonical(declared) == codec.canonical(c.proof_components.anchor(parent)),
                    "component anchor differs from certified parent")
            if h < end:
                current = worker.submit(decode_seal, root / "seals" / f"{h+1:08d}")
            parent = c.verify_certified(parent, seal)
    return parent


def verified_dependencies(root, part=None):
    """Check a complete feed, or one side of the longer two-domain fixture.

    The original offline control relayed both entire prefixes before the
    foreign decisions. Preserve all 834 records. The live two-site exchange
    already transmits just the required local reserve and needs no split.
    """
    started, cpu = monotonic_ns(), process_time_ns()
    chain = c.StandardNativeLedger(wallet.read_json(root/"genesis.json"))
    source = root / "verified-feed"
    with TemporaryDirectory(dir=root.parent) as tmp:
        inputs = source
        if part is not None:
            # Local h1..416 and foreign h1..418 (the latter also needs the
            # independently verified local h1..91). Never select a late
            # claim unless its reservation was present earlier in the feed.
            inputs = Path(tmp)
            for slot in (0, 1):
                name = f"genesis-{slot}.json"
                os.link(source / name, inputs / name)
            local = fed.slot(chain)
            spans = [range(slot*416+1, slot*416+1+(416 if slot == part else 91 if slot == local else 0))
                     for slot in (0, 1)]
            entries = [i for span in spans for i in span]
            if part != local:
                entries.extend((833, 834))
            for pos, k in enumerate(entries, 1):
                os.link(source / f"{k:012d}.json", inputs / f"{pos:012d}.json")
        feed = FederationHistoryFeed(inputs, chain, receipt_budget=1024)
        feed.catch_up()
        require(not feed.blocked and feed.position == len(list(inputs.glob("[0-9]*.json"))),
                "unverified or discontinuous history feed")
        if part is not None:
            require(feed.history._sources[part].height == (416 if part == local else 418)
                    and feed.history._sources[1-part].height == (0 if part == local else 91),
                    "unexpected source history layout")
    # Only the verified resolution index crosses the private process pipe.
    # Drop non-transferable OpenSSL handles and mutable append heads. No
    # caller-supplied index, persisted cache or serialized ledger is accepted.
    history = feed.history
    history._sources.clear()
    history._backend = None
    return history, feed.position, monotonic_ns()-started, process_time_ns()-cpu


def recover(source, destination, request, reference=False, *, missing_provider=None):
    """No previously verified prefix. The store base is built inside the timed interval."""
    pin, end = request["pin"], request["checkpoint"]
    require(request["version"] == VERSION and end["height"] == 420, "unexpected TEST target")
    require(not reference or request.get("scope") == "offline signed TEST only",
            "serial diagnostics are offline only")
    destination.mkdir(mode=0o700, parents=False)
    partial = destination / "timing.json"
    local, root = destination / "received.zip", destination / "restored"
    spans = {}
    def mark(name):
        nonlocal last
        instant = monotonic_ns()
        spans[name] = instant - last
        last = instant

    require(missing_provider is None or request.get("scope") == "offline signed TEST only",
            "a file fault is offline-only")
    begin_ms = time_ns() // 1_000_000
    cpu = process_time_ns()
    start = last = monotonic_ns()
    try:
        if missing_provider is not None:
            try:
                with missing_provider.open("rb"):
                    require(False, "expected one unavailable offline provider")
            except FileNotFoundError:
                pass
        fetch(source, local, pin, mark)
        unpack(local, root, pin)
        mark("restore")
        crypto = ledger.OpenSSLCrypto()
        genesis = wallet.read_json(root/"genesis.json")
        initial = c.StandardNativeLedger(genesis, crypto)
        require(initial.committee_test and initial.chain_id == end["chain_id"]
                and fed.slot(initial) == request["slot"], "wrong domain")
        # No foreign receipts are consumed through h415. Both independent
        # checks must finish before even the first post-isolation transaction.
        split = (not reference and genesis[fed.FIELD]["registry"]["domains"] == 2
                 and len(list((root / "verified-feed").glob("[0-9]*.json"))) == 834)
        with ProcessPoolExecutor(2 if split else 1, mp_context=get_context("spawn")) as workers:
            slot = fed.slot(initial)
            task = None if reference else workers.submit(verified_dependencies, root, 1-slot if split else None)
            extra = workers.submit(verified_dependencies, root, slot) if split else None
            t0 = monotonic_ns()
            prefix = (advance if reference else verify_prefix)(root, initial, 415)
            seal_ns = monotonic_ns()-t0
            require(prefix.tip == request["isolated_tip"], "wrong isolated checkpoint")
            index, records, feed_ns, feed_cpu = verified_dependencies(root) if reference else task.result()
            if extra is not None:
                own, count, duration, work = extra.result()
                require(own.registry == index.registry and count == 416 and records == 509
                        and all(index._signer_slots.get(key, home) == home for key, home in own._signer_slots.items())
                        and all(index._receipts.get(k) == v for k, v in own._receipts.items()),
                        "conflicting domain signers or unverified extra receipts")
                records += count-91
                feed_ns, feed_cpu = max(feed_ns, duration), feed_cpu+work
            index.bind(prefix)
        mark("proof_verification")
        kwargs = dict(crypto=crypto, certified_base=prefix, federation_history=index)
        db = destination / "native"
        with closing(StandardNativeStore(db, genesis, **kwargs)) as store:
            require(c.checkpoint(store.ledger) == c.checkpoint(prefix), "incorrect store base")
            mark("store_open")
            final = advance(root, prefix, end["height"], store)
            require(c.checkpoint(final) == c.checkpoint(store.ledger) == end,
                    "certified catch-up differs from target")
            mark("catch_up")
        with closing(StandardNativeStore(db, genesis, **kwargs)) as reopened:
            require(c.checkpoint(reopened.ledger) == end, "durable checkpoint mismatch")
        outcome = dict(request=request, checkpoint=end, native_signer=False,
                       prefix=c.checkpoint(prefix), feed_records=records)
        wallet.write_json(destination/"outcome.json", outcome)
        require(wallet.read_json(destination/"outcome.json") == outcome, "receipt readback failed")
        mark("durable_readback")
    finally:
        # Preserve partial evidence even on the first failed gate. A partial
        # receipt or overrun must never be accepted by the independent verifier.
        ok = tuple(spans) == STEPS
        result = dict(version=VERSION, complete=ok, start_ms=begin_ms,
                      finished_ms=time_ns()//1_000_000, elapsed_ns=(last if ok else monotonic_ns())-start,
                      phases_ns=spans, process_cpu_ns=process_time_ns()-cpu, reference=reference,
                      stage_pass=False, native_signer=False,
                      offline_unavailable_copy=missing_provider is not None)
        if ok:
            result.update(seals_ns=seal_ns, feed_ns=feed_ns,
                          feed_worker_cpu_ns=0 if reference else feed_cpu)
            result["outcome_sha256"] = digest(destination/"outcome.json")
        wallet.write_json(partial, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("request_sha256", help="independently retained request digest")
    parser.add_argument("backup", type=Path, help="read-only backup on the protected route")
    parser.add_argument("destination", type=Path, help="fresh isolated output directory")
    parser.add_argument("--offline-missing-copy", type=Path, help="offline TEST only, require missing primary")
    parser.add_argument("--reference", action="store_true", help="unmemoized offline comparison only")
    args = parser.parse_args()
    require(sys.flags.isolated, "use python -I on the pinned installation")
    raw = args.request.read_bytes()
    require(sha256(raw).hexdigest() == args.request_sha256, "unapproved recovery request")
    from cryptogenesis.codec import loads
    request = loads(raw)
    require(digest(Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])) == request["provider_sha256"],
            "wrong proof verifier")
    recover(args.backup, args.destination, request, args.reference,
            missing_provider=args.offline_missing_copy)


if __name__ == "__main__":
    main()
