"""Compare two reversible checkpoint encodings of one independently pinned RC.12 tree."""

from argparse import ArgumentParser
from gzip import GzipFile, open as gzip_open
from hashlib import file_digest, sha256
from io import BytesIO
from pathlib import Path
from statistics import median
from subprocess import check_output
from time import perf_counter_ns
import json
import resource
import sys

from cryptogenesis.evm_storage_tree import SlotTree, restore as restore_stock, verify_proof

from qualification import slot_snapshot


def read_stock(path, root, words):
    with gzip_open(path, "rb") as stream:
        nodes = dict(json.loads(line) for line in stream)
    if len(nodes) != 2 * words - 1:
        raise ValueError("stock archive object count differs from its pinned tree")
    return restore_stock(root, words, nodes.__getitem__)


def read_packed(path, root, words):
    with gzip_open(path, "rb") as stream:
        return slot_snapshot.restore(stream, root=root, words=words, maximum_words=words)


def produce(source, target, root, words):
    tree = read_stock(source, root, words)
    with target.open("xb") as raw, GzipFile(filename="", mode="wb", compresslevel=3, mtime=0, fileobj=raw) as stream:
        slot_snapshot.write(tree, stream)
    rebuilt = read_packed(target, root, words)
    assert all(left == right for left, right in zip(tree.objects(), rebuilt.objects(), strict=True))

    slots = sorted(node["slot"] for _, node in tree.objects() if "slot" in node)
    assert len(slots) == words
    for key in slots[::max(1, words // 100)]:
        assert tree.proof(key) == rebuilt.proof(key)
        assert verify_proof(root, key, rebuilt.proof(key), count=words) == tree.get(key)
    assert not tree.get("0" * 64)
    assert verify_proof(root, "0" * 64, rebuilt.proof("0" * 64), count=words) is None


def controls():
    key = lambda i: f"{i:064x}"
    tree = SlotTree.from_slots({key(0): key(1), **{key(1 << bit): key(1) for bit in range(256)}})
    buffer = BytesIO()
    slot_snapshot.write(tree, buffer)
    raw = buffer.getvalue()
    decoded = slot_snapshot.restore(BytesIO(raw), root=tree.root, words=len(tree), maximum_words=len(tree))
    assert list(decoded.objects()) == list(tree.objects())
    assert len(decoded.proof(key(0))) == 257
    empty = slot_snapshot.restore(BytesIO(), root=SlotTree().root, words=0, maximum_words=0)
    assert not len(empty)
    cases = {
        "changed word": (raw[:63] + b"\x02" + raw[64:], tree.root, len(tree), len(tree)),
        "extra byte": (raw + b"x", tree.root, len(tree), len(tree)),
        "truncated word": (raw[:-1], tree.root, len(tree), len(tree)),
        "exceeds word budget": (raw, tree.root, len(tree), len(tree) - 1),
        "duplicate key": (raw[:64] + raw[:64] + raw[128:], tree.root, len(tree), len(tree)),
        "out of order": (raw[64:128] + raw[:64] + raw[128:], tree.root, len(tree), len(tree)),
        "zero word": (b"\0" * 64 + raw[64:], tree.root, len(tree), len(tree)),
        "wrong root": (raw, SlotTree().root, len(tree), len(tree)),
    }
    declined = {}
    for label, (data, root, words, limit) in cases.items():
        try:
            slot_snapshot.restore(BytesIO(data), root=root, words=words, maximum_words=limit)
        except ValueError as refused:
            declined[label] = str(refused)
        else:
            raise AssertionError(label)
    return declined


def measure(case, source, root, words):
    reader = read_stock if case == "stock" else read_packed
    start = perf_counter_ns()
    tree = reader(source, root, words)
    elapsed = perf_counter_ns() - start
    assert tree.root == root and len(tree) == words
    return {"restore_ns": elapsed, "maximum_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("destination", type=Path)
    worker = parser.add_mutually_exclusive_group()
    worker.add_argument("--read", choices=("stock", "packed"))
    worker.add_argument("--produce", action="store_true")
    parser.add_argument("--root")
    parser.add_argument("--words", type=int)
    args = parser.parse_args()
    if args.read:
        print(json.dumps(measure(args.read, args.inputs, args.root, args.words)))
        return
    if args.produce:
        produce(args.inputs, args.destination, args.root, args.words)
        return
    args.destination.mkdir(exist_ok=False)
    results = {"scope": "Local synthetic AGIJobManager slot checkpoint derived from the pinned funded-state layout. No signer, transaction, certificate, or admission.",
               "candidate_sha256": sha256(Path(slot_snapshot.__file__).read_bytes()).hexdigest(),
               "negative_controls": controls(), "cases": {}}
    for population in (1000, 10000):
        source = args.inputs / f"isolated-slots-{population}"
        observation = json.loads((source / "observation.json").read_bytes())
        root, words = observation["tree_root"], observation["words"]
        assert observation["population"] == population and words == 5 * population
        paths = {"stock": source / f"slot-tree-{population}.ndjson.gz",
                 "packed": args.destination / f"slots-{population}.bin.gz"}
        commands = [sys.executable, __file__]
        pins = ["--root", root, "--words", str(words)]
        check_output([*commands, str(paths["stock"]), str(paths["packed"]), "--produce", *pins])
        observations = {kind: [] for kind in paths}
        for iteration in range(3):
            order = tuple(paths) if iteration % 2 == 0 else tuple(reversed(paths))
            for kind in order:
                raw = check_output([*commands, str(paths[kind]), str(args.destination), "--read", kind, *pins])
                observations[kind].append(json.loads(raw))
        row = {"source_tree_root": root, "population": population, "same_native_objects": 2 * words - 1,
               "words": words, "presence_controls": 100, "absence_controls": 1}
        for kind, path in paths.items():
            with path.open("rb") as stream:
                digest = file_digest(stream, "sha256").hexdigest()
            row[kind] = {"archive_sha256": digest, "bytes": path.stat().st_size, "observations": observations[kind],
                         "restore_median_ns": median(sample["restore_ns"] for sample in observations[kind]),
                         "maximum_rss_bytes": max(sample["maximum_rss_bytes"] for sample in observations[kind])}
        results["cases"][str(population)] = row
    text = json.dumps(results, indent=2, sort_keys=True) + "\n"
    (args.destination / "comparison.json").write_text(text)
    print(text, end="")


if __name__ == "__main__":
    main()
