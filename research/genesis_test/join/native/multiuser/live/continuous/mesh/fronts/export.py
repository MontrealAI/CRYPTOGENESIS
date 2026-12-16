"""Export only TEST payment proofs with native audit results and matching redacted HTTPS trace."""
from collections import Counter
from hashlib import sha256
import base64
import json
from pathlib import Path
import re
import sys

run, transcript, dest, evidence = map(Path, sys.argv[1:])
public = run/'spool'/'out'
audit = json.loads((run/'audit.json').read_bytes())
rows = audit['history']
lines = transcript.read_text().splitlines()
sha = lambda p: sha256(p.read_bytes()).hexdigest()


def only(prefix):
    found, = [s[len(prefix):] for s in lines if s.startswith(prefix)]
    return found


def check(key):
    assert re.fullmatch('bafkrei[a-z2-7]{52}', key)
    f = public/key
    assert f.is_file() and not f.is_symlink() and f.stat().st_size <= 1048576
    d = f.read_bytes()
    code = base64.b32encode(bytes([1,85,18,32])+sha256(d).digest()).decode().lower().rstrip('=')
    assert 'b'+code == key
    files[key] = d
    return json.loads(d)


assert __debug__ and len(rows) == 7
assert 'OVERLAP-PASS' in lines
assert only('CHECKPOINT-VERIFIED 7 ') == audit['root']+' journals=3 pending=0'
assert only('LAST-ROOT ') == audit['root']
assert only('NATIVE-AUDIT ') == sha(run/'audit.json')
assert only('CHAIN ') == audit['chain']
assert only('APP-PIN ') == sha(run/'trust.json')
assert only('DIRECTORY-SHA ') == sha(run/'routes.json')
assert set(s for s in lines if s.startswith('INGRESS-DOWN ')) == {
    'INGRESS-DOWN 8871 503','INGRESS-DOWN 8872 503'}
fronts = Counter((int(p),op,int(status))
                 for _,p,op,status,_ in (s.split() for s in lines if s.startswith('FRONT ')))
for port, count in ((8871,8),(8872,4)):
    assert fronts[(port,'reserve',200)] == fronts[(port,'submit',200)] == count

timing = {}
for phase in ('claim','payment'):
    events = json.loads(only('OVERLAP '+phase+' '))
    sent = [(t,i) for t,i,k in events if k=='submit']
    first = [next(t for t,j,k in events if k=='turn' and i==j) for i in range(3)]
    waits = sum(k=='lease429' for _,_,k in events)
    assert sorted(i for _,i in sent) == [0,1,2] and max(first) < min(t for t,_ in sent)
    assert sum(k=='lease200' for _,_,k in events) == 3 and waits >= 1
    timing[phase] = dict(first_turn_ms=first, submit_ms=[t for t,i in sorted(sent,key=lambda x:x[1])],
                         start_spread_ms=max(first)-min(first), busy_replies=waits)

wallets = []
for i in range(3):
    info = dict(wallet=i, port=8871+i%2)
    for kind in ('request','intent'):
        height, rid, tx, root = only('ONCE %d %s '%(i,kind)).split()
        row = rows[int(height)-1]
        assert (tx,root) == (row['tx'],row['root'])
        assert rid == (row['request'] if kind=='request' else tx)
        assert lines.count('POST %d %s 200 %s'%(i,kind,rid)) == 2
        info[kind] = dict(height=int(height), id=rid, known_retry=True)
    info['balance'] = int(only('VERIFIED %d '%i).split()[0])
    assert info['balance'] == 86-i
    wallets.append(info)

files = {}
for row in rows:
    m = check(row['root'])
    assert m['schema']=='join-native-history-1'
    check(m['profile'])
    for part in ('seals','checkpoints','receipts'):
        keys = m[part]
        assert len(keys) == row['height']
        check(keys[-1])
assert len(files) == 29
pins = json.loads((public/'pins').read_bytes())
assert pins['cid']==audit['first'] and pins['chain']==audit['chain']
assert set(pins)=={'chain','head','cid','height','pin','tip'}
dest.mkdir(mode=0o700)
for k,d in files.items():
    (dest/k).write_bytes(d)
(dest/'pins').write_bytes((public/'pins').read_bytes())
(dest/'root').write_text(audit['root']+'\n')
evidence.mkdir(exist_ok=True)
(evidence/'ledger.json').write_bytes((run/'audit.json').read_bytes())
data = dict(scope='Three fresh Chromium contexts, one Linux host, valueless TEST',
    room=only('ROOM '), chain=audit['chain'], first=audit['first'], last=audit['root'],
    trust=sha(run/'trust.json'), directory=sha(run/'routes.json'), signer_shutdown='sealed',
    native_audit=sha(run/'audit.json'), public_objects=len(files),
    public_bytes=sum(len(d) for d in files.values()), ports=[8871,8872], ingress_down=[503,503],
    front_posts=[dict(port=p,action=op,status=status,count=n)
                 for (p,op,status),n in sorted(fronts.items())],
    wallets=wallets, overlap=timing)
(evidence/'observations.json').write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')
