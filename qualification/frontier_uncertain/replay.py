"""Recompute an exported English or French advisory decision entirely offline."""

from argparse import ArgumentParser
import json
from pathlib import Path
from subprocess import run, SubprocessError

from cryptogenesis.research_storage import read_bounded
from qualification.frontier_trace.trial import encode, require, digest
from . import app


def check_forecast(q, plan):
    """Independently check planned occupation, the reserve and every reported margin."""
    jobs = {line.split(',')[0] for line in q['jobs'].splitlines()[1:]}
    by_id = {a['id']: a for a in plan['assess']}
    require(len(by_id) == len(plan['assess']) and set(by_id) == jobs, 'incomplete queue')
    meter = plan['background']
    require(len(meter) == 144 and all(type(w) is int and w >= 0 for w in meter))
    stop, free = plan['stop'], 480
    require(type(stop) is int and 600 <= stop <= 840)
    if plan['method'] in ('direct', 'neighbor'):
        require(stop == q['proposed'])
    seen, energy = set(), 0
    for job in plan['jobs']:
        key, start, end = job['id'], job['start'], job['end']
        require(key not in seen and key in by_id)
        item = by_id[key]
        require(free <= start < end <= 960 and (end <= stop or start >= stop+60))
        require(end - start == (item['seconds']+59)//60)
        margin = q['cap'] - max(meter[t//10] for t in range(start, end)) - item['watts']
        require(margin >= 150 and item['margin'] == margin, 'forecast reserve')
        require(item['action'] == ('postpone' if start > free else 'admit'))
        energy += (end-start)*item['watts']
        free = end
        seen.add(key)
    for key in jobs-seen:
        require(by_id[key]['action'] == 'decline' and by_id[key]['margin'] is None)
    return dict(status='PASS', scope='forecast only', decision=plan['method'], date=q['date'],
                accepted=len(seen), declined=len(jobs-seen), scheduled_watt_minutes=energy,
                minimum_planned_margin=min((by_id[key]['margin'] for key in seen), default=None))


def compute(q, method):
    require(method in ('guard', 'direct', 'neighbor'))
    command = ['node', str(app.HERE/'worker.cjs'), 'replay']
    p = run(command, input=encode(dict(q=q, method=method))+b'\n', check=True, capture_output=True, timeout=90)
    return json.loads(p.stdout)


def export(q, method):
    doc = dict(schema=app.SCHEMA, request=q, plan=compute(q, method))
    return encode(dict(**doc, sha256=digest(encode(doc)))) + b'\n'


def verify(raw):
    obj = json.loads(raw.decode('ascii'))
    require(type(obj) is dict and set(obj) == {'request', 'schema', 'plan', 'sha256'})
    require(encode(obj)+b'\n' == raw and obj['schema'] == app.SCHEMA, 'keep original bytes')
    checksum = obj.pop('sha256')
    require(digest(encode(obj)) == checksum, 'changed checksum')
    q, plan = obj['request'], obj['plan']
    require(encode(plan) == encode(compute(q, plan['method'])), 'policy mismatch')
    return dict(**check_forecast(q, plan), sha256=checksum)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('decision', type=Path)
    args = parser.parse_args()
    try:
        print(encode(verify(read_bounded(args.decision, 2*1024*1024))).decode('ascii'))
    except (KeyError, TypeError, ValueError, OSError, RecursionError, SubprocessError) as exc:
        parser.error(str(exc))
