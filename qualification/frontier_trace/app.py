"""Build a single HTML file or replay its private, self-checksummed JSON export."""

from argparse import ArgumentParser
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import json
import re
from subprocess import run

from cryptogenesis.research_storage import read_bounded
from qualification.frontier_resilience.desk import build
from . import trial, verify

HTML = 'FRONTIER-Omega-Trace.html'
SCHEMA = 'frontier.trace.decision.v1'
PARENT = '092f7ad203aa59c59a91175101cf77e9e488a1c60fa5d8a4129f74c7ad5af352'


def example():
    return trial.request(trial.inputs(), 28)[2]


def render():
    original = build.render()
    trial.require(trial.digest(original) == PARENT, 'desk revision changed')
    page = original.decode('utf-8')

    def text(n):
        return (trial.HERE / n).read_text('utf-8')

    before, script = page.split('<script>')
    body, after = script.split('</script>')
    data = trial.encode(example()).decode('ascii').replace('<', '\\u003c')
    js = body + '\n' + text('policy.js') + '\nconst TraceExample=' + data + ';\n' + text('ui.js')
    trial.require('</script' not in js.lower())
    tag = b64encode(sha256(js.encode()).digest()).decode('ascii')
    before, count = re.subn(r"script-src 'sha256-[^']+'", f"script-src 'sha256-{tag}'", before)
    trial.require(count == 1 and before.count('<main class="wrap">') == 1)
    before = before.replace('</style>', '\n' + text('ui.css') + '</style>')
    before = before.replace('<main class="wrap">', text('ui.html') + '\n<main class="wrap">')
    return (before + '<script>' + js + '</script>' + after).encode('utf-8')


def replay(path):
    data = read_bounded(path, 2 * 1024 * 1024)
    # Individual CSV strings may exceed the native codec's 256 KiB field limit.
    # Match the exact, sorted, ASCII browser serialization before executing code.
    obj = json.loads(data.decode('ascii'))
    trial.require(trial.encode(obj) + b'\n' == data, 'keep the original JSON export')
    trial.require(type(obj) is dict and set(obj) == {'request', 'plan', 'schema', 'sha256'})
    checksum = obj.pop('sha256')
    trial.require(obj['schema'] == SCHEMA and trial.digest(trial.encode(obj)) == checksum)
    q, plan = obj['request'], obj['plan']
    method = plan.get('method')
    trial.require(method in ('frontier', 'locked'), 'unknown trace mode')
    script = """const p=require('./policy.js'), raw=require('node:fs').readFileSync(0,'utf8');
        process.stdout.write(JSON.stringify(p.plan(JSON.parse(raw),process.argv[1])));"""
    result = run(['node', '-e', script, method], input=trial.encode(q), capture_output=True,
                 cwd=trial.HERE, timeout=90, check=True)
    trial.require(trial.encode(json.loads(result.stdout)) == trial.encode(plan), 'policy replay disagrees')
    count = verify.witness(q, plan, verify.parse(q))
    return dict(status='PASS', scope='offline forecast only', selected=count, start=plan['stop'],
                date=q['date'], sha256=checksum, procedure=plan['kind'])


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('build', 'replay'))
    parser.add_argument('path', type=Path)
    args = parser.parse_args()
    if args.mode == 'replay':
        print(trial.encode(replay(args.path)).decode('ascii'))
    else:
        data = render()
        with args.path.open('xb') as f:
            f.write(data)
        print(trial.digest(data))
