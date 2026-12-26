"""Make the single-file, network-free application from the reviewed checkout."""

from argparse import ArgumentParser
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parents[2] / 'evidence' / 'frontier-resilience' / 'desk'


def render():
    def text(name):
        return (HERE / name).read_text(encoding='utf-8')

    examples = json.loads((EVIDENCE / 'decisions.json').read_bytes())
    # Build sample requests from the frozen inputs. Never embed known answers.
    cases = [{'source': r['source'], 'name': r['name'], 'request': r['request']} for r in examples]
    sources = json.loads(text('inputs/sources.json'))
    for name, source in sources.items():
        raw = text('inputs/' + name + '.csv')
        if sha256(raw.encode('ascii')).hexdigest() != source['csv_sha256']:
            raise ValueError('unexpected meter bytes')
        samples = raw.splitlines()[1::source['interval_minutes']]
        source['csv'] = 'date,time,watts\n' + '\n'.join(samples) + '\n'
    data = json.dumps({'sources': sources, 'cases': cases}, ensure_ascii=True, separators=(',', ':'))
    js = text('engine.js') + '\nconst Library=' + data.replace('<', '\\u003c') + ';\n' + text('interface.js')
    if '</script' in js.lower():
        raise ValueError('unexpected script terminator')
    digest = b64encode(sha256(js.encode('utf-8')).digest()).decode('ascii')
    document = text('shell.html').replace('@@HASH@@', digest).replace('@@CSS@@', text('screen.css'))
    return document.replace('@@JS@@', js).encode('utf-8')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    data = render()
    with args.output.open('xb') as destination:
        destination.write(data)
    print(sha256(data).hexdigest())
