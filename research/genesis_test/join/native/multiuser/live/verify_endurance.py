"""One command, no network or signing material. Replay the retained TEST prefixes."""
import hashlib
import json
from pathlib import Path
import sys
import tarfile
import tempfile

from cold_audit import audit, match, require, script_rows
from endurance import LOAD

ROOT = Path(__file__).resolve().parent / 'evidence' / 'endurance'


def check(row):
    name = row['run']
    require(name in ('a', 'b', 'c', 'd'), 'unknown rehearsal')
    archive = ROOT / (name + '.tar.xz')
    require(hashlib.sha256(archive.read_bytes()).hexdigest() == row['sha256'], 'archive')
    with tempfile.TemporaryDirectory() as directory:
        dest = Path(directory)
        with tarfile.open(archive) as bundle:
            require(all(m.isfile() or m.isdir() for m in bundle), 'archive member')
            bundle.extractall(dest, filter='data')
        entries = json.loads((dest / 'entries.json').read_bytes())
        retry = json.loads((dest / 'retry.json').read_bytes())
        mode = 'load' if name == 'd' else 'prefix'
        report = audit(dest / 'blocks', row['first'], row['last'], mode)
    require(report == json.loads((ROOT / (name + '.json')).read_bytes()), 'replay differs')
    require(all(e['chain'] == report['chain'] for e in entries), 'entry chain')
    events = report['events']
    selected = script_rows(events, 'load', entries)
    match(LOAD[:len(selected)], selected)
    require(len(events) == row['height'] and len(events) == len(selected)+1, 'height')
    require((report['fees'], report['escrow']) == (row['fees'], row['escrow']), 'totals')
    original, = [e for e in events if e['tx'] == retry['id']]
    require(original['height'] == 4 and retry['id'] == row['retry'] and
            retry['id'] in report['replayRefusals'] and retry['sameTip'] == original['block']
            and retry['found'] == entries[3] and retry['queueDuplicates'] == 4
            and retry['refused'][0] == 'LedgerError', 'retry record')
    require([e['height'] for e in events if e['escrow']] ==
            list(range(10, min(16, len(events)+1))), 'escrow interval')
    if name == 'd':
        require(len(selected) == 22, 'short workload')
        for event in events[4:]:
            third = 'seat-c' if event['height'] <= 12 else 'seat-e'
            require(event['signers'] == ['seat-a', 'seat-b', third], 'unexpected voters')
    print(name, 'height', len(events), 'changes after activation', len(selected),
          'fees', report['fees'], 'open escrow', report['escrow'], flush=True)
    return report['chain']


if __name__ == '__main__':
    rows = json.loads((ROOT / 'build.json').read_bytes())['runs']
    require([r['run'] for r in rows] == list('abcd'), 'inventory')
    chosen = sys.argv[1:] or list('abcd')
    index = {r['run']: r for r in rows}
    chains = {check(index[k]) for k in chosen}
    require(len(chains) == len(chosen), 'histories must be distinct')
