"""Resume a pre-score TEST run after an interruption. Keep the earliest complete weeks.

This operational wrapper never joins target outcomes, alters a policy or chooses
among timings. Keep consecutive whole weeks in the input directory. On restart
restore the counter modulo ten with empty queues, outside the policy sample.
The frozen experiment remains the normal reproduction command.
"""
from argparse import ArgumentParser
from pathlib import Path

from . import data, experiment as e
from .experiment import digest, encode, read, require, write


def resume(folder):
    files = sorted(folder.glob('week-*.json'))
    first = 7 * len(files)
    require(0 < first < len(data.DAYS) and not (folder / 'seal.json').exists())
    start = e.trial.clock()
    source = data.load()
    weeks, saved = {}, []
    for i, path in enumerate(files, 1):
        require(path.name == e.filename(i) and len(read(path)) == 7)
        weeks[path.name] = digest(path.read_bytes())
        saved.extend(read(path))

    def check(record, d):
        require(record['d'] == d)
        require(record['request_sha256'] == digest(encode(data.request(source, d))))
        n = (d-data.DAYS.start) % len(e.METHODS)
        require([p['method'] for p in record['results']] == e.METHODS[n:] + e.METHODS[:n])
        require(all(p['wall_ns'] > 0 and p['cpu_ns'] >= 0 for p in record['results']))
        require([r[0] for r in record['jobs']] == [j[0] for j in source.offers[d]])
        require(record['node'] == saved[0]['node'])

    for record, d in zip(saved, data.DAYS[:first], strict=True):
        check(record, d)
    with e.worker('plan') as ask:
        # A submitted empty batch needs no group tags. Repeat the same input.
        q = dict(data.request(source, data.DAYS[0]), jobs=data.JOBS, tags={})
        for _ in range(first % len(e.METHODS)):
            require(ask(q)['jobs'] == [])
        block = []
        for d in data.DAYS[first:]:
            q = data.request(source, d)
            record = dict(d=d, request_sha256=digest(encode(q)), **ask(q))
            check(record, d)
            block.append(record)
            print(d, flush=True)
            if len(block) == 7:
                name = e.filename(len(weeks)+1)
                write(folder/name, block)
                weeks[name] = digest((folder/name).read_bytes())
                block = []
    require(len(weeks) == 12 and not block)
    cost = dict(resumed_after_calls=first*len(e.METHODS), resume_usage=e.trial.usage(start),
                prior_batch_usage=None,
                prior_recorded_policy_ns={k: sum(r[k] for p in saved for r in p['results'])
                                          for k in ('wall_ns', 'cpu_ns')})
    write(folder/'seal.json', dict(registration=e.REGISTRATION, core=e.CORE, files=e.pins(),
          weeks=weeks, node=saved[0]['node'], schedules=840, cost=cost))
    e.sealed(folder)
    print(digest((folder/'seal.json').read_bytes()))


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    resume(parser.parse_args().folder)
