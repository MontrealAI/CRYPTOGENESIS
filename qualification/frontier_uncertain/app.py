"""Build the offline TEST advisor on the exact, two-mode Trace application."""

from argparse import ArgumentParser
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import re

from qualification.frontier_trace import app as trace


HERE = Path(__file__).resolve().parent
HTML = 'FRONTIER-Omega-Advisor.html'
PARENT = '55344befbc333bab1d51fb51798de729e87f14a32d6f2367d89c27461acdf242'
SCHEMA = 'frontier.advisor.v1'


def example():
    from . import data

    return data.request(data.load(), 70)


def render():
    parent = trace.render()
    if sha256(parent).hexdigest() != PARENT:
        raise ValueError('unexpected parent HTML')
    head, script = parent.decode('utf-8').split('<script>')
    js, tail = script.split('</script>')

    def text(name):
        return (HERE / name).read_text(encoding='utf-8')

    # Append after the original two panels so their selectors remain unchanged.
    button = '<button id="advisorTab" aria-pressed="false" aria-controls="advisorPanel"></button>'
    button += '\n  <button id="meterTab" aria-pressed="false" aria-controls="meterPanel"></button>'
    head = head.replace('<button id="traceTab"', button + '\n  <button id="traceTab"')
    head = head.replace('<noscript>', text('ui.html') + text('meter.html') + '\n<noscript>')
    head = head.replace('</style>', '\n' + text('ui.css') + text('meter.css') + '</style>')
    # Only request fields belong in the demo. Never embed scores or answers.
    request = example()
    if set(request) != set(trace.example()) | {'tags'}:
        raise ValueError('unexpected advisor request')
    sample = json.dumps(request, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                        allow_nan=False).replace('<', '\\u003c')
    # The separate meter example contains inputs only. Keep its source credit visible.
    raw = (HERE / 'envelope' / 'week-01.csv').read_bytes()
    if sha256(raw).hexdigest() != '4ccf86fbe97211b4b5965760de80c3903767b978a217bb711b4f9c284d3b48b6':
        raise ValueError('unexpected meter example')
    minute_csv = json.dumps(raw.decode('ascii')).replace('<', '\\u003c')
    js = '\n'.join((js, text('forecast.js'), text('advisor.js'),
                    'const AdvisorExample=' + sample + ';', text('ui.js'),
                    'const MeterExample=' + minute_csv + ';', text('meter.js')))
    if '</script' in js.lower():
        raise ValueError('unexpected script terminator')
    digest = b64encode(sha256(js.encode('utf-8')).digest()).decode('ascii')
    head, count = re.subn(r"script-src 'sha256-[^']+'", f"script-src 'sha256-{digest}'", head)
    if count != 1 or any(head.count(f'id="{key}"') != 1 for key in
                         ('advisorTab', 'advisorPanel', 'meterTab', 'meterPanel')):
        raise ValueError('unexpected Trace shell')
    return (head + '<script>' + js + '</script>' + tail).encode('utf-8')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['build'])
    parser.add_argument('path', type=Path)
    args = parser.parse_args()
    document = render()
    with args.path.open('xb') as destination:
        destination.write(document)
    print(sha256(document).hexdigest())
