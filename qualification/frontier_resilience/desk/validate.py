"""Replay the published offline TEST decisions and check the recorded timing arithmetic."""

from argparse import ArgumentParser
import json
from statistics import median

from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import read_bounded, sha256

from .. import lifecycle, successor
from . import build, controls, trial
from .inputs import convert


FREEZE = 'b19e25a81bedbcec170441b561ccdfe9932f17d7'
SUMMARY = 'bbd644cdecacaa29370ee04024a6fd6b4e179da609cba7e7a65795f9ae753cec'
CONVERTER = '40f57e2ebb8a48be7e8f52a7107664ab2a6506504aad3da6e0a8166637470f66'
SOURCES = ('trial.py', 'engine.js', 'observe.cjs', 'controls.py', 'protocol.json', 'inputs/sources.json')


def inputs():
    """Rebuild the two normalized profiles from the retained public excerpts."""
    lifecycle.exact(sha256(read_bounded(trial.DATA / 'convert.py', 32768)), CONVERTER)
    records = loads(read_bounded(trial.DATA / 'sources.json', 32768))
    lifecycle.exact(sorted(records), sorted(convert.SOURCES))
    profiles = {}
    for name, (mirror, day, interval) in convert.SOURCES.items():
        info = records[name]
        lifecycle.exact([info['mirror_sha256'], info['date'], info['interval_minutes']], [mirror, day, interval])
        raw = read_bounded(trial.DATA / f'{name}-raw.csv', 131072)
        lifecycle.exact(sha256(raw), info['raw_sha256'])
        rows = convert.convert(name, raw)
        lifecycle.exact(sha256(rows), info['csv_sha256'])
        if rows != read_bounded(trial.DATA / f'{name}.csv', 131072):
            raise ValueError('normalized day differs from the source conversion')
        profiles[name] = rows
    return profiles


def medians(rows):
    """Check the original observations, without treating new timings as evidence."""
    names = {'dense', 'packed', 'sparse', 'browser_js'}
    if type(rows) is not list or len(rows) != 24:
        raise ValueError('expected 24 timing records')
    for row in rows:
        if type(row) is not dict or set(row) != names:
            raise ValueError('incomplete timing methods')
        for samples in row.values():
            if (type(samples) is not list or len(samples) != 7
                    or any(type(pair) is not list or len(pair) != 2
                           or any(type(n) is not int or n <= 0 for n in pair) for pair in samples)):
                raise ValueError('expected seven positive wall and process CPU pairs')
    return {name: [int(median(pair[k] for row in rows for pair in row[name])) for k in (0, 1)]
            for name in names}


def records():
    summary_bytes = read_bounded(build.EVIDENCE / 'summary.json', 32768)
    lifecycle.exact(sha256(summary_bytes), SUMMARY)
    summary = loads(summary_bytes)
    lifecycle.exact([summary['freeze'], summary['outcomes']], [FREEZE, 24])
    lifecycle.exact(summary['source'], {n: sha256(read_bounded(trial.HERE / n, 131072)) for n in SOURCES})
    decisions = read_bounded(build.EVIDENCE / 'decisions.json', 512 * 1024)
    timings = read_bounded(build.EVIDENCE / 'timings.json', 128 * 1024)
    lifecycle.exact(summary['files'], {'decisions.json': sha256(decisions), 'timings.json': sha256(timings)})
    lifecycle.exact(medians(loads(timings)), summary['median_ns'])
    # The aggregate exceeds the wire item budget. Verify the pinned bytes above,
    # then enforce canonical encoding independently on each bounded decision.
    rows = json.loads(decisions)
    if (type(rows) is not list or len(rows) != 24
            or decisions != b'[' + b','.join(canonical(row) for row in rows) + b']\n'):
        raise ValueError('expected 24 canonical decisions')
    return summary, rows


def check(row, case, profiles):
    seed, source, name, request = case
    raw = profiles[source]
    answer = controls.solve(raw, request, 'sparse')
    controls.verify(raw, request, answer)
    for method in ('dense', 'packed'):
        lifecycle.exact(controls.solve(raw, request, method), answer)
    lifecycle.exact(row, dict(name=name, source=source, seed=seed, request=request,
                              result=answer, metrics=trial.effects(raw, request, answer)))


def validate():
    summary, rows = records()
    lifecycle.exact(successor.verify()['local_test_routes'], ['batch', 'priority', 'single'])
    profiles = inputs()
    for row, case in zip(rows, trial.cases(FREEZE), strict=True):
        check(row, case, profiles)
    return {'schema': 'sovereign.frontier.desk-validation.v1', 'status': 'PASS', 'matched_cases': len(rows),
            'freeze': FREEZE, 'decisions_sha256': summary['files']['decisions.json'],
            'timing_sha256': summary['files']['timings.json'], 'summary_sha256': SUMMARY,
            'html_sha256': sha256(build.render()), 'observations': len(rows) * 4 * 7,
            'scope': 'Offline TEST. Python replay of recorded decisions and timing arithmetic. No browser execution.'}


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        print(canonical(validate()).decode('ascii'))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
