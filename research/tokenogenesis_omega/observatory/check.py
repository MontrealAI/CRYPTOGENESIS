"""Check the matched closing balances, without loading the JavaScript implementation."""
import csv, json, hashlib
from pathlib import Path
from collections import defaultdict

D = Path(__file__).resolve().parent
assert __debug__
raw = (D / 'paired.csv').read_bytes()
summary = json.loads((D / 'summary.json').read_bytes())
assert hashlib.sha256(raw).hexdigest() == summary['paired_sha256']
v = defaultdict(dict)
for row in csv.DictReader(raw.decode().splitlines()):
    rule = row.pop('rule')
    r = {k:int(n) for k,n in row.items()}
    key = (r['stress'], r['k'], r['j'])
    assert rule not in v[key]
    v[key][rule] = r
    assert 0 <= r['held'] <= r['attempts'] - r['paid']
    assert (r['held'] == 0) == (r['escrow'] == 0)
    assert r['joint'] == r['owner'] + r['net']
    assert r['net'] == r['fees'] - r['security'] - r['tail'] - r['deposit']
    assert r['loss'] == max(0, -r['net'])
    if rule not in ('flat','gross','meter','protected'):
        assert r['net'] >= 0 and r['deposit'] + r['tail'] == 272 * bool(r['attempts'])
        gross = (r['fees'] - r['security'] - r['tail']) if not r['escrow'] else 0
        assert r['gross'] == gross
        for f in (3, 15, 68):
            returned = max(0, gross - f)
            assert returned == r['return'+str(f)]
            service_end = 810 + r['fees'] - r['security'] - r['tail'] - returned - (f if returned else 0)
            assert service_end >= 810
            if r['held']:
                assert not returned and service_end >= 810 + r['deposit']
        assert r['loss15'] == (r['owner']+r['return15'] < 0)
        assert r['below15'] == (r['owner']+r['return15'] < -96)
        assert r['charge15'] == 15 * bool(r['return15'])
        budget = int(''.join(k for k in rule if k.isdigit()) or '1544')
        assert r['peak'] <= budget and r['owner'] >= -96-budget
assert len(v) == 2*16*24 and all(len(t)==11 for t in v.values())
for s in summary['cases']:
    matched = [t[s['rule']] for (shock,k,j),t in v.items() if shock == s['stress']
               and s['cohort'] in ('both','first' if k<8 else 'second')]
    assert len(matched) == s['markets']
    for key in set(matched[0]) - {'stress','k','j'}:
        assert sum(r[key] for r in matched) == s[key], key
    assert min(r['owner'] for r in matched) == s['worst']
    assert max(r['peak'] for r in matched) == s['peakDraw']
assert len(summary['cases']) == 66
print('Checked 8448 paired rows, 66 summaries and all closing cash constraints.')
