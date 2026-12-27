"""Installed offline recovery of sealed TEST histories or v1 transfer fixtures.

Neither profile supplies current witness freshness or operational authority.
"""
from hashlib import sha256
import json
import os
import subprocess
import sys
import time
from pathlib import Path
import stat

from . import archive, codec, history, wallet_sdk
from .wallet_storage import regular_fd
from qualification import native_archive as native


def _manifest(path, digest, profile):
    with os.fdopen(regular_fd(path), "rb") as f:
        native.check(stat.S_ISREG(os.fstat(f.fileno()).st_mode), "manifest must be a regular file")
        raw = f.read(codec.MAX_BYTES+1)
    native.check(len(raw) <= codec.MAX_BYTES and sha256(raw).hexdigest() == digest, "wrong manifest")
    m = codec.loads(raw)
    common = {"chain", "height", "origin", "sha256", "tip", "trust"}
    if profile == "seals":
        native.check(set(m) == common | {"bytes", "receipt", "state"} and m["receipt"], "wrong seal pins")
    else:
        native.check(profile == "transfers" and set(m) in (common | {"size"}, common | {"size", "deferred"}),
                     "wrong transfer pins")
    return m, archive.ArchivePin(m["sha256"], m["bytes" if profile == "seals" else "size"], m["height"])


def _copy(source, dest, pin):
    # Freeze the bytes first. Verify that same private copy before publication.
    with os.fdopen(regular_fd(source), "rb") as src, dest.open("xb") as out:
        meta = os.fstat(src.fileno())
        native.check(stat.S_ISREG(meta.st_mode) and meta.st_size == pin.size, "wrong source size")
        left = pin.size
        while left:
            data = src.read(min(left, 1024*1024))
            native.check(data, "truncated source")
            out.write(data)
            left -= len(data)
        native.check(not src.read(1), "source grew while copying")
        out.flush()
        os.fsync(out.fileno())


def _deferred(m, expected, settled):
    """A missing envelope is a prefix observation, never a claim of a payable debt."""
    if "deferred" not in m:
        native.check(expected is None, "no deferred envelope in this manifest")
        return None
    digest = m["deferred"]
    native.check(type(digest) is str and len(digest) == 64 and set(digest) <= set("0123456789abcdef")
                 and digest != "0"*64, "invalid deferred envelope")
    if expected is not None:
        native.check(expected == digest, "different deferred envelope")
        native.check(not settled, "deferred envelope already settled")
        return "absent from verified prefix"
    native.check(settled > 0, "missing deferred settlement")
    return "settled"


def _transfers(source, m, pin, staged, expected):
    from qualification.v888_evidence.receipt_stream import Receipts
    backend = native.Observer()
    current, records, keys, anchors = native.witnesses(source/"retained", m["origin"], m["trust"], backend)
    end = anchors[-1]
    native.check((end["chain_id"], end["block_id"], end["height"]) == (m["chain"], m["tip"], pin.height),
                 "terminal checkpoint mismatch")
    witness = history._observes_history(keys, *anchors)
    path = source/"history.jsonl"
    if staged:
        _copy(path, staged/path.name, pin)
        path = staged/path.name
    first = None

    def observe(chain, block):
        nonlocal first
        if block is None:
            native.check("round_protocol" not in chain.genesis, "full seals required")
        elif chain.height == 1:
            tx, = block["body"]["transactions"]
            first = wallet_sdk.certify([block], wallet_sdk.transaction_id(tx))
        witness(chain, block)
        index.observe(chain, block)

    with (staged/"receipts.jsonl" if staged else Path(os.devnull)).open("xb" if staged else "wb") as out:
        index = Receipts(out, m.get("deferred"))
        head = archive.verify_archive(path, expected_chain_id=m["chain"], expected_tip=m["tip"],
                                      crypto=backend, snapshot=pin, observe_state=observe)
        native.check(head.state_commitment() == end["state_root"], "wrong final state")
        observation = _deferred(m, expected, index.settled)
        if staged:
            out.flush()
            os.fsync(out.fileno())
            native._retain(staged, current, records)
    if not staged:
        with os.fdopen(regular_fd(source/"receipts.jsonl"), "rb") as f:
            meta = os.fstat(f.fileno())
            native.check(stat.S_ISREG(meta.st_mode) and meta.st_size <= pin.size, "invalid receipt index")
            h = sha256()
            left = meta.st_size
            while left:
                data = f.read(min(left, 1024*1024))
                native.check(data, "incomplete receipt index")
                h.update(data)
                left -= len(data)
            native.check(not f.read(1) and h.digest() == index.rolling.digest(), "receipt index mismatch")
    return dict(height=head.height, tip=head.tip, state=head.state_commitment(), chain=head.chain_id,
                supply_atoms=index.supply, transfers=index.height, receipt=first, bytes=pin.size,
                sha256=pin.digest, checkpoints=len(records), handovers=sum(r["renewal"] is not None for r in records),
                full_rounds=False, balances=index.balance, fees=index.fees, deferred=index.settled or None,
                deferred_observation=observation, first_envelope=index.first, index_sha256=index.rolling.hexdigest(), authorization="NONE",
                freshness="historical verification times only"), head


def _replay(profile, source, manifest, digest, restore, cold, expected):
    native.check(not source.is_symlink() and source.is_dir(), "invalid recovery root")
    m, pin = _manifest(manifest, digest, profile)
    if profile == "transfers":
        with native.staging(restore) as staged:
            result, head = _transfers(source, m, pin, staged, expected)
    else:
        result, head, _ = native.replay(
            source if cold else source/"seals.jsonl", source/"retained", m["origin"], m["trust"],
            pin.digest, max_bytes=pin.size, max_blocks=pin.height, receipt=m["receipt"],
            restore=restore, cold=cold)
        for name in ("chain", "height", "tip", "state", "sha256", "bytes"):
            native.check(result[name] == m[name], "seal manifest mismatch: " + name)
        # The retained H700 decisions do not reference the enrolled rehearsal
        # instrument. Keep their historical finality and never promote them.
        historical = "1bd6a87b4e61dd085a7f28ccbbaa2499122f99d00caf538661bda04f94e3de74"
        result["instrument_review"] = ("historical-only" if digest == historical else "separate review required")
    return dict(result, manifest_sha256=digest, profile=profile), head


def _metrics(start, cpu):
    elapsed = dict(seconds=round(time.monotonic()-start, 4), cpu=round(time.process_time()-cpu, 4))
    if sys.platform == "linux":
        import resource
        elapsed["peak_rss_kib_linux"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return elapsed


def recover(profile, source, manifest, digest, *, restore=None, cold=False, expect_unsettled=None):
    """Publish only after a second installed interpreter agrees. Never returns signing keys."""
    native.check(cold == (restore is None), "choose restore or cold readback")
    native.check(profile == "transfers" or expect_unsettled is None, "expect-unsettled requires transfers")
    started, cpu = time.monotonic(), time.process_time()
    if cold:
        result, head = _replay(profile, source, manifest, digest, None, True, expect_unsettled)
        return dict(result, metrics=_metrics(started, cpu)), head
    with native.staging(restore) as staged:
        scratch = staged.with_name("recovery")
        result, head = _replay(profile, source, manifest, digest, scratch, False, expect_unsettled)
        metrics = _metrics(started, cpu)
        path = scratch/"verified"
        mode = ["--expect-unsettled", expect_unsettled] if expect_unsettled is not None else []
        check = subprocess.run(
            [sys.executable, "-IB", "-m", "cryptogenesis", "recover-test", profile, str(path),
             "--cold", "--manifest", str(manifest), "--sha256", digest, *mode], stdout=subprocess.PIPE)
        native.check(check.returncode == 0, "cold revalidation failed")
        replay = json.loads(check.stdout)
        metrics["cold"] = replay.pop("metrics")
        native.check(result == replay, "cold readback differs")
        staged.rmdir()
        path.rename(staged)
    return dict(result, metrics=metrics), head
