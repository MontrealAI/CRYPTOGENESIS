"""Offline authority, custody and accepted-range replay. No operational authority."""
from pathlib import Path
from hashlib import sha256
import csv, json, zipfile, io, sys
here=Path(__file__).resolve().parent
def digest(b):return sha256(b).hexdigest()
def dump(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def reader(data):return list(csv.DictReader(io.StringIO(data.decode('utf-8-sig'))))
def restore(v):
 i=lambda k:int(v[k])
 n=i('full');q=max(2*n//3+1,i('stricter'));struct=n-i('permanent')+i('alternates')
 short=max(0,q-struct);c=v['condition']
 reason=({'never':'no_prior_body','disproved':'reassess','first_G':'reassess','revive_B':'safeguard_hold',
          'pool_missing':'safeguard_hold','common_loss':'safeguard_hold','combined':'one_body_only'}.get(c)
          or ('no_trigger' if not short else 'wrong_count' if i('requested')!=short else 'repaired'))
 filled=short if reason=='repaired' else 0
 available=struct+filled-i('excluded')+i('return_after')
 vote='capacity_short' if available<q else 'votes_short' if i('fresh_yes')<q else 'votes_met'
 assert [q,struct,short,filled,available]==[i(k) for k in ('threshold','structural_before','shortfall','filled','available_now')]
 assert reason==v['disposition'] and vote==v['vote_test']
def bind(path):
 b=Path(path).read_bytes();assert digest(b)=='45ea0d04b54b3d5b508b0ac07260f0b73d0cc93fd9afdf2530a89aad5738810d'
 z=zipfile.ZipFile(io.BytesIO(b));src=json.loads(z.read('R3.18-review-identity.json'))
 for k,v in src['source_sha256'].items():assert digest(z.read('source/'+k))==v
 root='operations/R3.18-'
 holds=reader(z.read(root+'case-routes.csv'))
 assert len(holds)==len(set(x['case_id'] for x in holds))==163 and all(x['source_status']=='HOLD' for x in holds)
 stats=json.loads(z.read('source/R3.18-index-statistics.json'))
 assert [stats[k] for k in ('clauses','assurance_schedules','cases')]==[210,34,163]
 return dict(review=digest(b),sources=src['source_sha256'],stats=stats,holds={x['case_id']:x['source_status'] for x in holds},
             vectors=reader(z.read(root+'restoration-vectors.csv')))
def replay():
 pin=json.loads((here/'scope.json').read_bytes())
 if len(sys.argv)>1:assert bind(sys.argv[1])==pin
 for x in pin['vectors']:restore(x)
 rows=reader((here.parent/'data/fast.csv').read_bytes())
 # Business authorization is a stylized prior-contract predicate, not a signature.
 owners=['frontier','security','ecosystem','treasury','founder','buyer','seller','fees','duty']
 history=[];prior=digest(dump([pin['review'],owners]));end=0;first_payment=None
 for r in rows:
  t=int(r['t']);i=lambda k:int(r[k])
  accounts={k:i(k+'Atoms') for k in owners}
  assert sum(accounts.values())==10**18 and i('first')==end+1
  end=i('last');assert end-i('first')+1==i('attempts')
  assert not i('accepted') or (i('verified') and i('rights')>=i('attempts') and i('review')>=i('attempts') and i('budget')>=i('attempts')*i('price'))
  if i('onchain') and not first_payment:first_payment=(t,i('first'),i('unitAtoms'),i('feeAtoms'))
  if t==600:assert i('gov')==2
  if t==601:assert i('gov')==3 and i('available')==2
  if 'compatible-upgrade' in r['event']:assert i('verified') and i('available')>=3
  body=[prior,t,accounts,i('escrow'),i('cash'),i('first'),end,i('onchain'),i('admitted'),i('offchain'),first_payment,i('control'),r['event']]
  prior=digest(dump(body));history.append(dump(body))
 # Simulated loss. Restore the unique predecessor through a copy. No credits are applied twice.
 restored=history[:480].copy();wrong=bytearray(restored[-1]);wrong[8]^=1
 assert digest(wrong)!=json.loads(history[480])[0]
 assert all(digest(restored[j])==json.loads(history[j+1])[0] for j in range(len(restored)))
 assert json.loads(restored[-1])[2]==json.loads(history[480])[2]
 assert len({json.loads(x)[1] for x in history})==len(history)
 assert all(json.loads(x)[10]==list(first_payment) for x in history)
 return dict(fixture='conditional only',holds=len(pin['holds']),vectors=len(pin['vectors']),rows=len(rows),first=first_payment,
             tip=prior,recovered=owners,months_recovered=480,duplicate_ranges=0,changed_record_rejected=True)
if __name__=='__main__':
 print(json.dumps(replay(),indent=2))
