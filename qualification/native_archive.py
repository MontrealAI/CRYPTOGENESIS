"""Keyless, bounded TEST replay of complete seals with retained witness succession.

Resource limits and pins come from the verifier, never from the stream. The
historical v1 path is block-only and cannot stand in for full round evidence.
"""
from argparse import ArgumentParser
from contextlib import closing, contextmanager, nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import time

from cryptogenesis import codec, evolution_transitions as edges, history, history_renewal as renewal
from cryptogenesis import ledger, wallet, wallet_sdk
from cryptogenesis.wallet_storage import regular_fd, sync_directory
from qualification import versioned_seals
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger

FULL = "sovereign.test.native-seals.v1"
LEGACY = "cryptogenesis.archive.v1"


def check(ok, message):
    if not ok:
        raise ValueError(message)


class Observer(StandardCrypto):
    def sign(self, *args, **kwargs):
        raise RuntimeError("keyless observer cannot sign")

    generate = sign


def _hash(path):
    with os.fdopen(regular_fd(path, private=True), "rb") as stream:
        check(os.fstat(stream.fileno()).st_size <= codec.MAX_BYTES, "oversized trust record")
        return sha256(stream.read(codec.MAX_BYTES + 1)).hexdigest()


def witnesses(state, origin, trust, backend):
    """Follow content links backward, authenticate forward under both policies."""
    history._commitment(origin, "initial witness pin")
    path = state / renewal.STATE_NAME
    check(_hash(path) == trust, "trust file mismatch")
    current = renewal._read_state(path, backend)
    check(sha256(codec.canonical(current)+b"\n").hexdigest() == trust, "noncanonical or changed trust")
    records, total, cursor = [], 0, current["evidence_digest"]
    while cursor is not None:
        check(len(records) < renewal.MAX_AUDIT_RECORDS, "witness record budget")
        history._commitment(cursor, "retained evidence")
        record = renewal._read_evidence(state, cursor)
        total += len(codec.canonical(record))
        check(total <= renewal.MAX_AUDIT_BYTES, "witness byte budget")
        records.append(record)
        cursor = record["prior_evidence"]
    records.reverse()
    keys, anchors, previous, old, at = set(), [], None, None, 0
    for row in records:
        at = history._integer(row["verified_at"], at, "observation time")
        policy, cp = row["policy"], row["checkpoint"]
        if row["renewal"] is not None:
            check(previous is not None, "initial handover")
            transition = renewal.renewal_statement(previous, cp["statement"])
            origin, _ = renewal._check_renewal(row["renewal"], transition, old, origin, policy, at, backend)
        previous, group = history.authenticate(policy, origin, cp, at_unix=at, previous=previous, backend=backend)
        history.require_dual_family_witnesses(policy)
        check(len(policy["witnesses"]) == 3 and policy["witness_threshold"] == 2, "wrong TEST quorum")
        old = policy
        keys.update(group)
        anchors.append(previous)
    check(records, "no retained checkpoints")
    renewal._verify_evidence(current, records[-1], current["last_verified_at"], backend)
    check(previous == current["anchor"], "incomplete witness chain")
    return current, records, keys, anchors


class Frames:
    """One bounded record at a time. Hash exactly the bytes decoded."""
    def __init__(self, source, limit, *, canonical=True):
        self.canonical = canonical
        self.stream, self.limit, self.size = source, limit, 0
        self.hash = sha256()
        if source is not None:
            info = os.fstat(source.fileno())
            check(stat.S_ISREG(info.st_mode) and info.st_size <= limit, "non-regular file or byte budget exceeded")

    def frame(self, restored=None):
        if self.stream is None:
            raw = codec.canonical(restored)+b"\n"
        else:
            raw = self.stream.readline(min(self.limit-self.size, codec.MAX_BYTES+1)+1)
        self.size += len(raw)
        check(self.size <= self.limit and raw.endswith(b"\n") and len(raw) <= codec.MAX_BYTES+1,
              "incomplete or oversized record")
        self.hash.update(raw)
        value = codec.loads(raw[:-1]) if self.stream is not None else restored
        if self.stream is not None and self.canonical:
            check(codec.canonical(value) == raw[:-1], "noncanonical full seal")
        return value

    def finish(self, expected):
        if self.stream is not None:
            check(not self.stream.read(1), "trailing archive data")
        check(self.hash.hexdigest() == expected, "archive digest mismatch")


@contextmanager
def staging(destination):
    """Reserve a new directory and publish only a completed, verified child."""
    if destination is None:
        yield None
        return
    destination.mkdir(mode=0o700)
    sync_directory(destination.parent)
    with TemporaryDirectory(dir=destination) as tmp:
        staged = Path(tmp)/"pending"
        staged.mkdir(mode=0o700)
        yield staged
        sync_directory(staged)
        os.rename(staged, destination/"verified")
        sync_directory(destination)


def _retain(staged, current, records):
    state = staged/"retained"
    state.mkdir(mode=0o700)
    for row in records:
        codec.canonical(row, max_bytes=codec.MAX_BYTES-1)  # Reserve the native JSON newline.
        renewal._save_evidence(state, row)
    wallet.write_json(state/renewal.STATE_NAME, current, max_bytes=codec.MAX_BYTES-1)
    sync_directory(state)


def _seal(head, frames, stored, staged, height):
    compressed = edges.uses(head._state, "storage", edges.STORAGE_V2)
    if stored is None:
        seal = frames.frame()
    else:
        row, kind = versioned_seals.read(stored, height, expected_compressed=compressed)
        check(kind == compressed and set(row) == {"source", "seal"} and row["source"] == "peer-sync",
              "wrong seal storage era")
        seal = frames.frame(row["seal"])
    advanced = verify_certified(head, seal)
    block = seal["native_block"]
    check(head.quorum == 3 and len(head._state["validators"]) == 4, "unexpected validator profile")
    if staged:
        row = {"source": "peer-sync", "seal": seal}
        if compressed:
            versioned_seals.write(staged, height, row)
        else:
            wallet.write_json(staged/f"{height:08d}.json", row, max_bytes=codec.MAX_BYTES-1)
    return advanced, block, compressed, seal["format"]


def _entries(folder):
    with os.scandir(folder) as items:
        for item in items:
            yield Path(item.path)


def _inventory(root, height, records):
    """Check the complete closed store. No suffix, second era or sidecar is hidden."""
    state = root/"retained"
    check(not state.is_symlink() and state.is_dir(), "bad retained store")
    count = 0
    for entry in _entries(root):
        if entry == state:
            continue
        check(not entry.is_symlink() and entry.is_file(), "unexpected store entry")
        if entry.name in ("header.json", versioned_seals.NAME):
            continue
        check(entry.suffix == ".json" and entry.stem.isascii() and entry.stem.isdecimal(),
              "unexpected store entry")
        h = int(entry.stem)
        check(1 <= h <= height and entry.name == f"{h:08d}.json", "unaccounted JSON height")
        count += 1
    if (root/versioned_seals.NAME).exists():
        with closing(versioned_seals._db(root/versioned_seals.NAME)) as db:
            schema = db.execute("SELECT sql FROM sqlite_schema LIMIT 2").fetchall()
            check(schema == [(versioned_seals.TABLE,)], "unexpected seal schema")
            rows, lo, hi = db.execute("SELECT count(*),min(height),max(height) FROM seals").fetchone()
            check(rows and lo >= 1 and hi <= height, "unaccounted SQLite height")
            check(db.execute("PRAGMA integrity_check(1)").fetchone() == ("ok",), "damaged seal store")
            count += rows
    # Per-height reads enforce the era, uniqueness and absence of gaps.
    check(count == height, "incomplete store inventory")
    for entry in _entries(state):
        check(not entry.is_symlink() and entry.name in ("evidence", renewal.STATE_NAME),
              "unexpected retained entry")
    for i, entry in enumerate(_entries(state/"evidence"), 1):
        check(i <= records and not entry.is_symlink() and entry.is_file(), "unlinked witness evidence")


def replay(source, state, origin, trust, digest, *, max_bytes, max_blocks, receipt=None,
           restore=None, cold=False, legacy=False, observe=None):
    """Only pure, in-process observations are permitted before the final digest."""
    for n in (max_bytes, max_blocks):
        history._integer(n, 1, "operator resource budget")
    for pin in (trust, digest):
        check(type(pin) is str and len(pin) == 64 and set(pin) <= set("0123456789abcdef"), "bad SHA256")
    if receipt is not None:
        check(type(receipt) is str and len(receipt) == 64 and set(receipt) <= set("0123456789abcdef"),
              "invalid transaction identity")
    check(not (legacy and (cold or restore)), "legacy blocks are not full native round evidence")
    check(not (cold and restore), "choose restore or cold readback")
    backend = Observer()
    current, records, keys, anchors = witnesses(state, origin, trust, backend)
    final = anchors[-1]
    check(final["height"] <= max_blocks, "archive exceeds block budget")
    witness = history._observes_history(keys, *anchors)
    stored = source if cold else None
    if cold:
        check(not source.is_symlink() and source.is_dir(), "bad store")
    if cold:
        check(state.resolve() == (source/"retained").resolve(), "cold store requires its own witness state")
        _inventory(source, final["height"], len(records))
    opened = nullcontext(None) if cold else os.fdopen(regular_fd(source), "rb")
    with opened as stream, staging(restore) as staged:
        frames = Frames(stream, max_bytes, canonical=not legacy)
        header = frames.frame(wallet.read_json(stored/"header.json") if cold else None)
        fmt = LEGACY if legacy else FULL
        check(type(header) is dict and set(header) == {"format", "genesis"} and header["format"] == fmt,
              "archive type mismatch")
        genesis = header["genesis"]
        check("financial_authority" not in genesis and genesis.get("native_asset", {}).get("symbol","TEST") == "TEST",
              "requires a nonfinancial TEST history")
        if legacy:
            check("round_protocol" not in genesis, "full native rounds required")
        else:
            check(genesis.get("native_asset", {}).get("symbol") == "TEST", "explicit TEST denomination required")
        head = (ledger.Ledger if legacy else StandardNativeLedger)(genesis, crypto=backend)
        check(head.chain_id == final["chain_id"], "foreign genesis")
        witness(head, None)
        if staged:
            wallet.write_json(staged/"header.json", header, max_bytes=codec.MAX_BYTES-1)
        if observe:
            observe(head, None)
        def balance(chain):
            return sum(account["balance"] for account in chain._state["accounts"].values())
        supply = balance(head)
        found, sqlite, formats, payments = None, 0, {}, 0
        for h in range(1, final["height"]+1):
            if legacy:
                block = frames.frame()
                head.commit(block)
            else:
                head, block, compressed, mode = _seal(head, frames, stored, staged, h)
                sqlite += int(compressed)
                formats[mode] = formats.get(mode, 0)+1
            check(head.height == h and balance(head) == supply, "height or TEST balances differ")
            witness(head, block)
            if observe:
                observe(head, block)
            for tx in block["body"]["transactions"]:
                payments += int(tx["body"]["kind"] == "transfer")
                if receipt and wallet_sdk.transaction_id(tx) == receipt:
                    check(found is None, "repeated transaction")
                    found = wallet_sdk.certify([block], receipt)
        check(not receipt or found, "missing receipt")
        footer = dict(format="cryptogenesis.archive.end.v1" if legacy else FULL+".end",
                      chain_id=head.chain_id, height=head.height, tip=head.tip)
        actual = frames.frame(footer)
        check(codec.canonical(actual) == codec.canonical(footer), "footer mismatch")
        frames.finish(digest)
        check(head.tip == final["block_id"] and head.state_commitment() == final["state_root"], "wrong terminal state")
        if staged:
            _retain(staged, current, records)
            _inventory(staged, head.height, len(records))
        return dict(height=head.height, tip=head.tip, state=head.state_commitment(), chain=head.chain_id,
                    supply_atoms=supply, transfers=payments, receipt=found, bytes=frames.size, sha256=digest,
                    checkpoints=len(records), handovers=sum(r["renewal"] is not None for r in records),
                    full_rounds=not legacy, formats=formats, sqlite=sqlite, authorization="NONE",
                    freshness="historical verification times only"), head, records


def main():
    import resource
    p = ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("--state", type=Path, required=True)
    for arg in ("origin", "trust", "sha256"):
        p.add_argument("--"+arg, required=True)
    for arg in ("max-bytes", "max-blocks", "cpu-seconds", "memory-mib"):
        p.add_argument("--"+arg, type=int, required=True)
    p.add_argument("--receipt")
    modes = p.add_mutually_exclusive_group()
    modes.add_argument("--restore", type=Path)
    modes.add_argument("--cold", action="store_true")
    modes.add_argument("--legacy", action="store_true")
    a = p.parse_args()
    for key, amount in ((resource.RLIMIT_CPU, a.cpu_seconds), (resource.RLIMIT_AS, a.memory_mib*1024**2)):
        soft, hard = resource.getrlimit(key)
        check(amount > 0, "positive limit required")
        resource.setrlimit(key, (min(amount, soft) if soft != resource.RLIM_INFINITY else amount, hard))
    started = time.monotonic()
    result, _, _ = replay(a.source, a.state, a.origin, a.trust, a.sha256, max_bytes=a.max_bytes,
                           max_blocks=a.max_blocks, receipt=a.receipt, restore=a.restore, cold=a.cold,
                           legacy=a.legacy)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    print(json.dumps(dict(result, seconds=round(time.monotonic()-started, 3),
                          cpu=round(usage.ru_utime+usage.ru_stime, 3), peak_rss_kib_linux=usage.ru_maxrss),
                     sort_keys=True))


if __name__ == "__main__":
    main()
