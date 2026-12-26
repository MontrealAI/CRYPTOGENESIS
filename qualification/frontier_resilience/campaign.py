"""Run a bounded offline study and preserve deterministic and measured evidence separately."""

from pathlib import Path
import platform
import resource
from time import perf_counter_ns, process_time_ns

from cryptogenesis.codec import canonical
from cryptogenesis.research_storage import retain, sha256

from . import benchmark, lifecycle, study


def source():
    return {p.name: sha256(p.read_bytes()) for p in sorted(lifecycle.HERE.glob('*.py'))}


def write(path, data):
    with path.open('xb') as stream:
        stream.write(canonical(data) + b'\n')


def run(root: Path, timed=False):
    wall, cpu = perf_counter_ns(), process_time_ns()
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    records = root / 'records'
    try:
        manifest = {'schema': 'sovereign.frontier-resilience.v1', 'discovery': lifecycle.discovery(),
                    'gates': lifecycle.GATES, 'cohorts': []}
        profiles, samples, setup = study.load()
        summaries = []
        for seed in lifecycle.SEEDS:
            result, cost = study.cohort(records, profiles, samples, seed, benchmark.measure if timed else None)
            manifest['cohorts'].append(result)
            if timed:
                summary = benchmark.summary(cost['timings'])
                summaries.append(summary)
                cost['summary'] = summary
            write(root / f'costs-{seed}.json', cost)
        manifest['planning_gain'] = all(c['planning_gain'] for c in manifest['cohorts'])
        manifest['decision'] = 'retain-for-test' if manifest['planning_gain'] else 'keep-incumbent'
        receipt = retain(records, manifest)
        write(root / 'manifest.json', manifest)
        prior_bytes = sum(f.stat().st_size for f in root.rglob('*.json'))
        report = {'manifest_sha256': receipt, 'setup': setup, 'timed': timed,
                  'source': source(), 'runtime': [platform.system(), platform.machine(), platform.python_version()],
                  'written_bytes_before_report': prior_bytes, 'units': '[wall ns, process CPU ns]',
                  'cost_scope': 'Offline study, excluding imports and report serialization. C$0 incremental. '
                                'Energy, labor, materials, model and opportunity costs unknown.',
                  'speed': {k: all(s[k]['speed_pass'] for s in summaries) for k in ('g1', 'g2')} if timed else {},
                  'max_rss_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss *
                                   (1024 if platform.system() == 'Linux' else 1),
                  'study_ns': [perf_counter_ns() - wall, process_time_ns() - cpu]}
        write(root / 'report.json', report)
        return report
    except Exception as exc:
        write(root / 'refusal.json', {'stage': 'study', 'exception': type(exc).__name__,
                                      'message': str(exc)[:512].encode('ascii', 'replace').decode()})
        raise
