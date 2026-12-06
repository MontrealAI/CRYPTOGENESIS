"""Exercise an independently pinned slot roster through durable bounded updates."""

from argparse import ArgumentParser
from contextlib import closing
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sqlite3
from subprocess import run
import sys
from time import perf_counter

from cryptogenesis.evm_storage_tree import LEAF_KIND, SlotTree, verify_proof
from . import slot_snapshot
from .slot_store import SlotStore


def retained_slots(path):
    words = {}
    with gzip.open(path, "rb") as source:
        for line in source:
            _, record = json.loads(line)
            if record["kind"] == LEAF_KIND:
                slot = record["slot"]
                if slot in words:
                    raise ValueError("duplicate retained slot")
                words[slot] = record["value"]
    return words


def full_entropy(words):
    return {sha256(f"qualification/slot/{index}".encode()).hexdigest():
            sha256(f"qualification/value/{index}".encode()).hexdigest() for index in range(words)}


def packed(words):
    return BytesIO(b"".join(bytes.fromhex(key + value) for key, value in sorted(words.items())))


def refused(operation):
    try:
        operation()
    except ValueError:
        return
    raise AssertionError("unqualified checkpoint operation succeeded")


def timed(action):
    started = perf_counter()
    result = action()
    return result, perf_counter() - started


def check_crash(path, changed):
    program = """import os, sqlite3, sys
connection = sqlite3.connect(sys.argv[1])
connection.execute('BEGIN IMMEDIATE')
connection.execute('DELETE FROM slots WHERE slot=?', (bytes.fromhex(sys.argv[2]),))
connection.execute('UPDATE head SET root=? WHERE id=1', ('uncommitted test change',))
os._exit(73)
"""
    process = run([sys.executable, "-c", program, str(path), changed], check=False, timeout=15)
    if process.returncode != 73:
        raise AssertionError("the interrupted checkpoint write did not run")


def exercise(path, words, expected_root):
    count = len(words)
    ceiling = count + 1
    store, setup = timed(lambda: SlotStore.create(path, packed(words), root=expected_root,
                                                   words=count, maximum_words=ceiling))
    keys = sorted(words)
    changed = keys[-250:]
    added = next(f"{slot:064x}" for slot in range(count + 1) if f"{slot:064x}" not in words)
    replacement = sha256(b"qualification-persistent-slot-update").hexdigest()
    expected = store.tree
    update_elapsed = []
    with closing(store):
        with closing(SlotStore(path, root=expected_root, words=count, maximum_words=ceiling)) as stale:
            intended = expected.write(added, replacement)
            refused(lambda: store.advance({added: replacement}, parent=expected.root, root=expected.root, maximum_updates=1))
            refused(lambda: store.advance({added: replacement}, parent=expected.root, root=intended.root, maximum_updates=0))
            _, elapsed = timed(lambda: store.advance({added: replacement}, parent=expected.root, root=intended.root,
                                                      maximum_updates=1))
            update_elapsed.append(elapsed)
            refused(lambda: stale.advance({added: replacement}, parent=expected.root, root=intended.root, maximum_updates=1))
            expected = intended
        second = next(f"{slot:064x}" for slot in range(1, count + 2)
                      if f"{slot:064x}" not in words and f"{slot:064x}" != added)
        excessive = expected.write(second, replacement)
        refused(lambda: store.advance({second: replacement}, parent=expected.root, root=excessive.root, maximum_updates=1))
        for slot in changed:
            intended = expected.write(slot, replacement)
            _, elapsed = timed(lambda: store.advance({slot: replacement}, parent=expected.root, root=intended.root,
                                                      maximum_updates=1))
            update_elapsed.append(elapsed)
            expected = intended
            words[slot] = replacement
        terminal = expected.write(added, None)
        _, elapsed = timed(lambda: store.advance({added: None}, parent=expected.root, root=terminal.root, maximum_updates=1))
        update_elapsed.append(elapsed)
        if store.tree.root != terminal.root or len(store.tree) != count:
            raise AssertionError("checkpoint did not retain the exact terminal state")
    check_crash(path, changed[-1])
    refused(lambda: SlotStore(path, root=expected_root, words=count, maximum_words=ceiling))
    restored, restore_time = timed(lambda: SlotStore(path, root=terminal.root, words=count, maximum_words=ceiling))
    with closing(restored):
        source = SlotTree.from_slots(words)
        if source.root != restored.tree.root:
            raise AssertionError("canonical all-slot rebuild differs from keyless recovery")
        for slot in (keys[0], changed[-1], added):
            if verify_proof(source.root, slot, restored.tree.proof(slot), count=count) != words.get(slot):
                raise AssertionError("storage proof differs from the retained value")
    return {"opening_root": expected_root, "terminal_root": terminal.root, "words": count,
            "database_bytes": path.stat().st_size, "packed_uncompressed_bytes": count * slot_snapshot.ENTRY_BYTES,
            "packed_gzip_bytes": len(gzip.compress(packed(words).getvalue(), compresslevel=3, mtime=0)),
            "import_seconds": setup, "independent_restore_seconds": restore_time,
            "committed_updates": len(update_elapsed), "durable_update_total_seconds": sum(update_elapsed),
            "durable_update_median_seconds": sorted(update_elapsed)[len(update_elapsed) // 2],
            "sqlite_version": sqlite3.sqlite_version, "crash_rollback_verified": True,
            "refusals": ["wrong-successor", "update-budget", "stale-writer", "word-budget", "obsolete-recovery-pin"]}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("retained", type=Path)
    parser.add_argument("observation", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    observed = json.loads(args.observation.read_bytes())
    words = retained_slots(args.retained)
    if len(words) != observed["words"]:
        raise ValueError("wrong retained shape")
    args.output.mkdir(parents=True)
    layout = exercise(args.output / "layout.db", words, observed["tree_root"])
    entropy = full_entropy(len(words))
    dense = exercise(args.output / "entropy.db", entropy, SlotTree.from_slots(entropy).root)
    skew = {f"{slot:064x}": f"{slot + 1:064x}" for slot in (0, *(1 << bit for bit in range(256)))}
    deep = exercise(args.output / "maximum-path.db", skew, SlotTree.from_slots(skew).root)
    result = {"schema": "sovereign.slot-checkpoint-durable-qualification.v1", "layout": layout,
              "high_entropy": dense, "maximum_branch_path": deep,
              "scope": "Isolated authenticated state writes and keyless recovery. No live ledger or Job campaign admission."}
    (args.output / "comparison.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: {"words": val["words"], "db_bytes": val["database_bytes"], "restore_seconds": val["independent_restore_seconds"]}
                      for key, val in result.items() if isinstance(val, dict)}))


if __name__ == "__main__":
    main()
