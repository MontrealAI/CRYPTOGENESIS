"""Cross-check the two complete passes before selecting a local TEST planner."""

from argparse import ArgumentParser
from pathlib import Path

from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import read_bounded, sha256
from sovereign_compute import omega_assets

from . import audit, batch, lifecycle, qualification as q, sparse

FREEZE = '8c0a5a32a1dcfeda28d2e6679ca6c8e1291b4d1b'
EVIDENCE = audit.ROOT / 'successor'
PIN = '5bf612c7b1a76e901f99f6ea559640e8e22c9c57e49b413ff69e9ae1e73c8cdf'


def gate(sets):
    if len(sets) != 4 or any(set(row) != q.METHODS.keys() for row in sets):
        raise ValueError('require two cohorts in both passes')
    return {stage: all(row[stage] is True for row in sets) for stage in q.METHODS}


def decisions(manifest, seeds, prior=False):
    lifecycle.exact([c['seed'] for c in manifest], list(seeds))
    approved = []
    for record in manifest:
        tasks = list(q.oracle.cases(record['seed']))
        lifecycle.exact([r[0] for r in record['cases']], [q.fingerprint(t[1]) for t in tasks])
        gains = [b - a for _, a, b in record['cases']]
        changes = []
        for group, (_, m, *_) in zip(record['common'], q.oracle.STRATA, strict=True):
            for (worst, total, start, noon), duration in zip(group, batch.LENGTHS, strict=True):
                if not (0 <= worst <= noon and worst <= total <= 3 * worst and 0 <= start <= 1440 - duration):
                    raise ValueError('invalid common decision')
                if duration == m:
                    changes.append(noon - worst)
        if min(gains) < 0:
            raise ValueError('count-first comparison regressed')
        improved = max(gains) > 0 and max(changes) > 0
        lifecycle.exact(improved, record['planning_gain'])
        approved.append(improved)
        if prior:
            archive = audit.load(audit.ROOT / 'transfer' / 'manifest.json')
            original = next(c for c in archive['fresh'] + archive['regression'] if c['seed'] == record['seed'])
            lifecycle.exact(record['results_sha256'], original['results_sha256'])
            lifecycle.exact([[x[:3] for x in g] for g in record['common']], original['recurring'])
    return all(approved)


def verify():
    """Inspect immutable run records. Replaying the solver is a separate command."""
    q.check_scope(FREEZE)
    seeds = q.seeds(FREEZE)
    paths = ['reproduction.json', 'manifest.json', 'regression/manifest.json', 'regression/report.json']
    for mode in ('primary', 'repeat'):
        paths.extend([f'{mode}/report.json', *(f'{mode}/{s}.json' for s in seeds)])
    inventory = loads(q.dispatch.parent._read_pin(EVIDENCE / 'inventory.json', PIN))
    lifecycle.exact(sorted(paths), sorted(inventory))
    for path in paths:
        lifecycle.exact(sha256(read_bounded(EVIDENCE / path, 512 * 1024)), inventory[path])

    fresh = audit.load(EVIDENCE / 'manifest.json')
    old = audit.load(EVIDENCE / 'regression/manifest.json')
    quality = decisions(fresh, seeds)
    decisions(old, q.PRIOR, prior=True)
    verdicts = []
    for mode in ('primary', 'repeat', 'regression'):
        root = EVIDENCE / mode
        report = audit.load(root / 'report.json')
        lifecycle.exact(report['mode'], mode)
        lifecycle.exact(report['protocol'], q.PROTOCOL)
        lifecycle.exact(report['freeze'], FREEZE)
        lifecycle.exact(report['results'], q.fingerprint(old if mode == 'regression' else fresh))
        for key, module in [('candidate', sparse), ('runner', q)]:
            lifecycle.exact(report[key], sha256(Path(module.__file__).read_bytes()))
        checks = []
        if mode != 'regression':
            for seed in seeds:
                raw = audit.load(root / f'{seed}.json')
                lifecycle.exact([raw['mode'], raw['seed']], [mode, seed])
                summary = q.summarize(raw['rows'])
                lifecycle.exact(raw['summary'], summary)
                checks.append({key: summary[key]['pass'] for key in q.METHODS})
        lifecycle.exact(checks, report['gates'])
        verdicts.extend(checks)
    replay = audit.load(EVIDENCE / 'reproduction.json')
    lifecycle.exact(replay['freeze'], FREEZE)
    lifecycle.exact(replay['checker_sha256'], sha256((lifecycle.HERE / 'reproduce_successor.py').read_bytes()))
    lifecycle.exact(replay['cohorts'], [[c['seed'], c['results_sha256']] for c in fresh + old])
    lifecycle.exact(replay['results'], q.fingerprint(fresh))
    lifecycle.exact(replay['regression'], q.fingerprint(old))
    lifecycle.exact(replay['gates'], {'primary': verdicts[:2], 'repeat': verdicts[2:], 'regression': []})
    speeds = gate(verdicts)
    selected = [name for name in sorted(speeds) if speeds[name] and quality]
    description = {
        'schema': omega_assets.SCHEMA, 'type': 'flexible-compute-planner', 'version': 'test-3',
        'implementation': omega_assets.artifact_commitment(Path(sparse.__file__)),
        'rights': lifecycle.digest('frontier-local-test-scope-v1', lifecycle.TERMS),
        'capabilities': selected,
        'extensions': {'frontier.protocol': q.PROTOCOL, 'frontier.source': FREEZE,
                       'frontier.test-evidence': PIN, 'frontier.local-parent': q.transfer.parent()}}
    return {'freeze': FREEZE, 'speed': speeds, 'quality': quality, 'local_test_routes': selected,
            'candidate': description, 'commitment': omega_assets.metadata_commitment(description),
            'gates': lifecycle.GATES}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('verify', 'primary', 'repeat', 'regression', 'replay'))
    parser.add_argument('directory', nargs='?', type=Path)
    args = parser.parse_args()
    if args.mode == 'verify':
        if args.directory:
            parser.error('verification reads published evidence only')
        print(canonical(verify()).decode('ascii'))
        return
    if not args.directory:
        parser.error('supply a fresh output directory')
    report = q.run(args.directory, FREEZE, args.mode)
    expected = EVIDENCE / 'regression' if args.mode == 'regression' else EVIDENCE
    lifecycle.exact(audit.load(args.directory / 'manifest.json'), audit.load(expected / 'manifest.json'))
    print(canonical(report | {'decisions_match': True}).decode('ascii'))


if __name__ == '__main__':
    main()
