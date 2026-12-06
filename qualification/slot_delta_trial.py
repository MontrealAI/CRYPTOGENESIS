"""Measure checked slot diffs against the complete-map references."""

from hashlib import sha256
import json
import platform
from statistics import median
from time import perf_counter_ns, process_time_ns

from cryptogenesis.evm_storage_tree import SlotTree
from .slot_delta import changed_slots, map_changes, scan_changes, slot_map


WORDS = 50_000
SAMPLES = 7


def fixture_key(index):
    raw = sha256(f"slot-delta-key-{index}".encode()).hexdigest()
    return f"{int(raw, 16) & (2**255 - 1):064x}"


def fixture_value(index, epoch):
    return sha256(f"slot-delta-value-{epoch}-{index}".encode()).hexdigest()


def successor(before, count):
    result = before
    for i in range(count):
        if i % 3 == 1:
            result = result.write(fixture_key(i), None)
        else:
            index = WORDS + i if i % 3 == 2 else i
            result = result.write(fixture_key(index), fixture_value(i, 1))
    return result


def measure(before, after, changed):
    previous, target = slot_map(before), slot_map(after)
    expected = map_changes(previous, target)
    if len(expected) != changed:
        raise ValueError("synthetic change count differs from the trial design")
    arms = {
        "full_scan": lambda: scan_changes(before, after, maximum_updates=changed),
        "preloaded_maps": lambda: map_changes(previous, target),
        "authenticated": lambda: changed_slots(before, after, maximum_updates=changed),
    }
    for diff in arms.values():
        if diff() != expected:
            raise ValueError("warm-up did not reproduce the reference delta")

    samples = {name: [] for name in arms}
    names = tuple(arms)
    for run in range(SAMPLES):
        for position in range(len(names)):
            name = names[(run + position) % len(names)]
            wall, cpu = perf_counter_ns(), process_time_ns()
            actual = arms[name]()
            cpu_elapsed, wall_elapsed = process_time_ns() - cpu, perf_counter_ns() - wall
            if actual != expected:
                raise ValueError("measured delta differs from the reference")
            samples[name].append({"elapsed_ns": wall_elapsed, "cpu_ns": cpu_elapsed})

    rebuilt = before
    for key, value in sorted(expected.items()):
        rebuilt = rebuilt.write(key, value)
    if rebuilt.root != after.root:
        raise ValueError("reapplying the delta did not recover the expected root")
    return {
        "before_words": len(before),
        "after_words": len(after),
        "parent": before.root,
        "successor": after.root,
        "changed": len(expected),
        "arms": {
            name: {
                "samples": rows,
                "median_elapsed_ns": median(row["elapsed_ns"] for row in rows),
                "median_cpu_ns": median(row["cpu_ns"] for row in rows),
            }
            for name, rows in samples.items()
        },
    }


def main():
    mapping = {fixture_key(i): fixture_value(i, 0) for i in range(WORDS)}
    before = SlotTree.from_slots(mapping)
    split = before.write(f"{2**255:064x}", fixture_value(0, 2))
    trials = {}
    for count in (1, 252, 2000):
        trials[f"mixed_{count}"] = measure(before, successor(before, count), count)
    trials["prefix_split"] = measure(before, split, 1)
    trials["prefix_collapse"] = measure(split, before, 1)
    separate = SlotTree.from_slots(dict(reversed(tuple(mapping.items()))))
    trials["equal_independently_reconstructed"] = measure(before, separate, 0)
    print(json.dumps({
        "schema": "sovereign.certified-slot-delta-microbenchmark.v1",
        "system": platform.platform(),
        "python": platform.python_version(),
        "scope": "Changes between authenticated in-memory trees. Input construction and disk writes excluded.",
        "cases": trials,
    }, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
