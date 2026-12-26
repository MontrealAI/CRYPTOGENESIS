"""Verify published measurements separately from deterministic solver replay."""

from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import read_bounded, sha256

from . import batch, benchmark, lifecycle, transfer

ROOT = transfer.EVIDENCE


def load(path):
    return loads(read_bounded(path, 512 * 1024))


def match(directory, mode):
    """Compare a fresh computation to the exact published decisions, never the timers."""
    reference = ROOT if mode == 'study' else ROOT / 'transfer'
    manifest = load(directory / 'manifest.json')
    lifecycle.exact(manifest, load(reference / 'manifest.json'))
    lifecycle.exact(sha256(canonical(manifest)), load(reference / 'report.json')['manifest_sha256'])


def inspect(root, second):
    manifest, report = load(root / 'manifest.json'), load(root / 'report.json')
    replay = load(root / 'reproduction.json')
    cohorts = manifest['fresh' if second else 'cohorts']
    seeds = transfer.SEEDS if second else lifecycle.SEEDS
    lifecycle.exact([c['seed'] for c in cohorts], list(seeds))
    lifecycle.exact(sha256(canonical(manifest)), report['manifest_sha256'])
    lifecycle.exact(manifest['gates'], lifecycle.GATES)
    lifecycle.exact(replay['freeze'], transfer.FREEZE if second else lifecycle.FREEZE)
    checker = lifecycle.HERE / ('reproduce_batch.py' if second else 'reproduce.py')
    lifecycle.exact(sha256(read_bounded(checker, 32768)), replay['checker_sha256'])
    if second:
        lifecycle.exact(manifest['parent'], transfer.parent())
        lifecycle.exact(manifest['candidate'], transfer.describe(manifest['parent'], cohorts + manifest['regression']))
        lifecycle.exact([r['seed'] for r in manifest['regression']], list(lifecycle.SEEDS))
    summaries = []
    for c, observed in zip(cohorts, replay['cohorts'], strict=True):
        for key in ('seed', 'results_sha256'):
            lifecycle.exact(c[key], observed[key])
        if second:
            lifecycle.exact(c['recurring'], observed['recurring'])
            lifecycle.exact(c['starts'], observed['starts'])
        else:
            lifecycle.exact(sum(r['outages'] for r in c['cases']), observed['starts'])
            lifecycle.exact(sum(r['priority'] for r in c['cases']), observed['base_points'])
            lifecycle.exact(sum(r['count_first'] for r in c['cases']), observed['count_first_points'])
            lifecycle.exact(c['strict_priority_wins'], observed['priority_wins'])
            lifecycle.exact([{'start': g['start'], 'worst': g['worst_loss'], 'total': g['total_loss'],
                              'noon_worst': g['noon_worst_loss']} for g in c['groups']], observed['recurring'])
        cost = load(root / f"costs-{c['seed']}.json")
        calculated = (batch.summary if second else benchmark.summary)(cost['timings'])
        lifecycle.exact(cost['summary'], calculated)
        summaries.append(calculated)
    if second:
        passed = all(r['speed_pass'] for r in summaries)
        lifecycle.exact(passed, report['speed_pass'])
        repeat = load(root / 'repeat' / 'report.json')
        lifecycle.exact(repeat['manifest_sha256'], report['manifest_sha256'])
        repeated = []
        for seed in seeds:
            cost = load(root / 'repeat' / f'costs-{seed}.json')
            summary = batch.summary(cost['timings'])
            lifecycle.exact(cost['summary'], summary)
            repeated.append(summary['speed_pass'])
        lifecycle.exact(all(repeated), repeat['speed_pass'])
        return {'speed_pass': passed, 'repeat_pass': all(repeated),
                'preferred_batch': 'shared' if passed and all(repeated) else 'parent'}
    gates = {k: all(r[k]['speed_pass'] for r in summaries) for k in ('g1', 'g2')}
    lifecycle.exact(gates, report['speed'])
    return gates


def published():
    # The release commit authenticates the inventory. No clock or third-party
    # attestation follows from the checksums themselves.
    inventory = load(ROOT / 'inventory.json')
    expected = {'manifest.json', 'report.json', 'reproduction.json'}
    paths = {name for name in expected} | {f'transfer/{name}' for name in expected}
    paths.update(f'costs-{s}.json' for s in lifecycle.SEEDS)
    paths.update(f'transfer/costs-{s}.json' for s in transfer.SEEDS)
    paths.add('transfer/repeat/report.json')
    paths.update(f'transfer/repeat/costs-{s}.json' for s in transfer.SEEDS)
    lifecycle.exact(sorted(inventory), sorted(paths))
    for name in paths:
        lifecycle.exact(sha256(read_bounded(ROOT / name, 512 * 1024)), inventory[name])
    return {'study': inspect(ROOT, False), 'transfer': inspect(ROOT / 'transfer', True),
            'scope': 'Published measurements and cross-checks only. Use study and transfer to rerun.'}
