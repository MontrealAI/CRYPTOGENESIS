"""Verify the prior record and measure transfer to six simultaneous durations."""

from pathlib import Path
import platform
import resource
from time import perf_counter_ns, process_time_ns

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.research_storage import read_bounded, sha256
from qualification import frontier_dispatch as dispatch
from sovereign_compute import omega_assets

from . import batch, campaign, lifecycle, study

EVIDENCE = lifecycle.HERE.parents[1] / 'evidence' / 'frontier-resilience'
FREEZE = '75e3d75fd881e5941587ee52c0f2ccafe37e51a0'
SEEDS = tuple(int(FREEZE[i:i + 8], 16) for i in (0, 8))
PINS = {'batch.py': '664ed17987d5cd99deb3dc0133bdd5b8b002e91db94f610acdbe857403ab949c',
        'batch_controls.py': '15f2f118e4ff27de13c452dab9638c7392757b5f5487197ce37fabbf1c419b7a',
        'durations.py': 'b346b0a182e6f4bbc5ec685d6dd303978829d3a8ae42f1cc5bd7ed40afb3c7ec'}


def parent():
    protocol = batch.protocol()
    for name, expected in PINS.items():
        dispatch.parent._read_pin(lifecycle.HERE / name, expected)
    manifest = loads(read_bounded(EVIDENCE / 'manifest.json', 128 * 1024))
    lifecycle.exact(sha256(canonical(manifest)), protocol['parent_manifest'])
    lifecycle.exact(manifest['discovery'], lifecycle.discovery())
    lifecycle.exact(manifest['decision'], 'retain-for-test')
    return protocol['parent_manifest']


def describe(receipt, outcomes):
    description = {
        'schema': omega_assets.SCHEMA, 'type': 'flexible-compute-planner', 'version': 'test-2',
        'implementation': omega_assets.artifact_commitment(lifecycle.HERE / 'durations.py'),
        'rights': digest('frontier-local-test-scope-v1', lifecycle.TERMS), 'capabilities': ['multi-duration'],
        'extensions': {'frontier.local-parent': receipt, 'frontier.protocol': batch.TRANSFER,
                       'frontier.source': FREEZE, 'frontier.test-evidence': sha256(canonical(outcomes))}}
    return {'description': description, 'commitment': omega_assets.metadata_commitment(description)}


def run(root: Path, timed=False):
    wall, cpu = perf_counter_ns(), process_time_ns()
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    try:
        receipt = parent()
        profiles, samples, setup = study.load()
        outcomes, passed = [], []
        for seed in (*SEEDS, *lifecycle.SEEDS):
            outcome, costs = batch.evaluate(profiles, samples, seed, timed and seed in SEEDS)
            outcomes.append(outcome)
            if costs:
                summary = batch.summary(costs)
                passed.append(summary['speed_pass'])
                campaign.write(root / f'costs-{seed}.json', {'timings': costs, 'summary': summary})
        manifest = {'schema': 'sovereign.frontier-resilience.transfer-results.v1', 'freeze': FREEZE,
                    'parent': receipt, 'lengths': list(batch.LENGTHS), 'fresh': outcomes[:2],
                    'regression': outcomes[2:], 'candidate': describe(receipt, outcomes), 'gates': lifecycle.GATES}
        campaign.write(root / 'manifest.json', manifest)
        report = {'manifest_sha256': sha256(canonical(manifest)), 'setup': setup, 'pins': PINS,
                  'runner_sha256': sha256(Path(__file__).read_bytes()), 'timed': timed,
                  'speed_pass': all(passed) if len(passed) == 2 else None,
                  'runtime': [platform.system(), platform.machine(), platform.python_version()],
                  'max_rss_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss *
                                   (1024 if platform.system() == 'Linux' else 1),
                  'study_ns': [perf_counter_ns() - wall, process_time_ns() - cpu]}
        campaign.write(root / 'report.json', report)
        return report
    except Exception as exc:
        campaign.write(root / 'refusal.json', {'stage': 'transfer', 'exception': type(exc).__name__,
                                              'message': str(exc)[:512].encode('ascii', 'replace').decode()})
        raise
