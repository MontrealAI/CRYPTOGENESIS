"""Compare durable observer layouts that produce identical proofs and roots."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import median
from subprocess import run
import sys
from time import perf_counter_ns, process_time_ns
from zipfile import ZIP_DEFLATED, ZipFile

from cryptogenesis.codec import canonical
from cryptogenesis.partitioned_state import PartitionedState, _key, verify
from qualification.partitioned_state import distribution, peak_rss_bytes


CONTRACT = Path(__file__).with_name('contract.json')
MODULE = 'qualification.superiority.storage'
PROFILES = (0, 3)
SECTIONS = ('accounts', 'contracts', 'jobs', 'receipts')
METRICS = (
    'write_wall_ns', 'write_cpu_ns', 'query_p95_ns', 'query_cpu_ns', 'verification_p95_ns',
    'stored_bytes', 'snapshot_bytes', 'snapshot_creation_wall_ns', 'restore_wall_ns', 'restore_cpu_ns', 'peak_rss',
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fixture(count, seed, proof_count, absence_count):
    rng = Random(seed)
    rows = []
    for i in range(count):
        section = SECTIONS[i % len(SECTIONS)]
        value = {"sequence": i, "amount": rng.randrange(1, 1_000_000),
                 "status": ("funded", "pending", "settled", "retained")[i % 4],
                 "evidence": rng.randbytes(12 * (1 + i % 8)).hex()}
        rows.append((section, f'value-{i:05d}', value))
    selected = rng.sample(rows, proof_count - absence_count)
    selected += [(SECTIONS[i % len(SECTIONS)], f'absent-{i}', None) for i in range(absence_count)]
    rng.shuffle(selected)
    return rows, selected


def expect_refusal(action, fragment):
    try:
        action()
    except ValueError as error:
        require(fragment in str(error), 'unexpected refusal: ' + str(error))
        return
    raise ValueError('expected refusal was accepted: ' + fragment)


def prove(reader, root, queries):
    digest = sha256()
    query_times, verify_times, sizes = [], [], []
    cpu = process_time_ns()
    for section, identity, expected in queries:
        before = perf_counter_ns()
        packet = reader.proof(section, identity, root)
        query_times.append(perf_counter_ns() - before)
        before = perf_counter_ns()
        actual = verify(packet, root, section, identity)
        verify_times.append(perf_counter_ns() - before)
        require(actual == expected, 'proof resolved to another value')
        encoded = canonical(packet)
        digest.update(encoded + b'\n')
        sizes.append(len(encoded))
    return {
        'canonical_proofs_sha256': digest.hexdigest(), 'proof_bytes': distribution(sizes),
        'query_p95_ns': distribution(query_times)['p95'], 'verification_p95_ns': distribution(verify_times)['p95'],
        'query_cpu_ns': process_time_ns() - cpu,
    }


def trial(folder, count, seed, bits, cases):
    folder.mkdir(parents=True, exist_ok=False)
    rows, queries = fixture(count, seed, cases['proofs_per_trial'], cases['included_absence_proofs'])
    writer = PartitionedState(folder / 'store', bits=bits)
    root = writer.root()
    clock, cpu = perf_counter_ns(), process_time_ns()
    for at in range(0, len(rows), cases['batch_rows']):
        root = writer.append(rows[at:at + cases['batch_rows']], root)
    write_wall, write_cpu = perf_counter_ns() - clock, process_time_ns() - cpu

    reopened = PartitionedState(writer.directory)
    require(reopened.root() == root, 'durable reopen changed the pinned root')
    report = prove(reopened, root, queries)
    files = sorted(writer.directory.glob('*.sqlite3'))
    stored_bytes = sum(path.stat().st_size for path in files)
    clock = perf_counter_ns()
    packet = folder / 'snapshot.zip'
    with ZipFile(packet, 'x', compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for path in files:
            archive.write(path, path.name)
    snapshot_elapsed = perf_counter_ns() - clock

    # All writers are closed between append calls. A new store instance opens
    # freshly restored files. This is application-cold, with normal OS caching.
    restore, cpu = perf_counter_ns(), process_time_ns()
    with ZipFile(packet) as archive:
        require(archive.namelist() == [path.name for path in files], 'unexpected snapshot members')
        archive.extractall(folder / 'restored')
    repaired = PartitionedState(folder / 'restored')
    require(repaired.root() == root, 'restored store changed the pinned root')
    readback = prove(repaired, root, queries)
    require(readback['canonical_proofs_sha256'] == report['canonical_proofs_sha256'], 'restored proofs differ')
    restored_wall, restored_cpu = perf_counter_ns() - restore, process_time_ns() - cpu

    first = rows[0]
    expect_refusal(lambda: repaired.proof(*first[:2], '0' * 64), 'stale partitioned root')
    expect_refusal(lambda: repaired.append([first], root), 'sparse identity already exists')
    require(repaired.root() == root, 'rejected insert changed the root')
    slot = _key(*first[:2])[0] >> (8 - bits)
    missing = repaired.directory / f'records-{slot:02x}.sqlite3'
    offline = missing.with_suffix('.unavailable')
    missing.rename(offline)
    try:
        expect_refusal(lambda: repaired.proof(*first[:2], root), 'physical shard differs from directory commitment')
    finally:
        offline.rename(missing)
    require(repaired.proof(*first[:2], root)['value'] == first[-1], 'reinstated data no longer verifies')

    return {
        'count': count, 'seed': seed, 'physical_shards': 1 << bits, 'pinned_root': root,
        'correctness_controls': ['durable reopen', 'membership and absence', 'snapshot round-trip',
                                 'stale root', 'duplicate atomicity', 'unavailable shard and reinstatement'],
        'write_wall_ns': write_wall, 'write_cpu_ns': write_cpu, 'stored_bytes': stored_bytes,
        'snapshot_bytes': packet.stat().st_size, 'snapshot_creation_wall_ns': snapshot_elapsed,
        'restore_wall_ns': restored_wall, 'restore_cpu_ns': restored_cpu, 'peak_rss': peak_rss_bytes(),
        **report,
    }


def assess(pairs, contract):
    result = {}
    for count in contract['cases']['rows']:
        selected = [pair for pair in pairs if pair['count'] == count]
        measured = [pair for pair in selected if pair['seed'] in contract['cases']['registered_trials']]
        held = next(pair for pair in selected if pair['seed'] == contract['cases']['held_out_seed'])
        ratios = {key: round(median(pair['eight'][key] / pair['one'][key] for pair in measured), 5) for key in METRICS}
        confirm = {key: round(held['eight'][key] / held['one'][key], 5) for key in METRICS}
        margin = contract['margin']
        gain = 1 - margin['minimum_improvement_percent'] / 100
        ceiling = 1 + margin['maximum_regression_percent'] / 100
        advantages = [key for key in METRICS if ratios[key] <= gain and confirm[key] <= gain]
        regressions = [key for key in METRICS if ratios[key] > ceiling or confirm[key] > ceiling]
        result[str(count)] = {
            'eight_to_one_training_paired_median': ratios, 'eight_to_one_held_out': confirm,
            'eight_shard_improvements_at_margin': advantages, 'eight_shard_regressions_at_margin': regressions,
            'eight_shard_component_superiority': bool(advantages) and not regressions,
        }
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--trial', nargs=3, type=int, metavar=('ROWS', 'SEED', 'BITS'))
    args = parser.parse_args()
    registration = CONTRACT.read_bytes()
    contract = json.loads(registration)['experiments']['authenticated_observer_storage']
    cases = contract['cases']
    counts = cases['rows']
    seeds = [*cases['registered_trials'], cases['held_out_seed']]
    if args.trial:
        count, seed, bits = args.trial
        if count not in counts or seed not in seeds or bits not in PROFILES:
            parser.error('trial values must match the registered scope')
        print(json.dumps(trial(args.destination, count, seed, bits, cases), sort_keys=True))
        return

    args.destination.mkdir(parents=True, exist_ok=False)
    pairs = []
    for count in counts:
        for index, seed in enumerate(seeds):
            pair = {'count': count, 'seed': seed}
            order = PROFILES if index % 2 == 0 else PROFILES[::-1]
            for bits in order:
                folder = args.destination / f'{count}-{seed}-{bits}'
                output = run([sys.executable, '-m', MODULE, str(folder), '--trial', str(count), str(seed), str(bits)],
                             capture_output=True, check=True, text=True, timeout=180)
                pair['eight' if bits else 'one'] = json.loads(output.stdout)
            for field in ('pinned_root', 'canonical_proofs_sha256', 'proof_bytes'):
                require(pair['one'][field] == pair['eight'][field], f'physical layout changed {field}')
            pairs.append(pair)
    print(json.dumps({
        'contract_sha256': sha256(registration).hexdigest(), 'scope': contract['scope'],
        'correctness': 'PASS', 'application_cold': True, 'os_cache_evicted': False,
        'pairs': pairs, 'margin_assessment': assess(pairs, contract),
    }, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
