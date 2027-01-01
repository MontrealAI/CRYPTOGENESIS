"""Local-only R3.18 exact-version read API proof of concept.

Requires the authenticated private bridge, exact manifest, and keyless archive.
No listener, no signer, no public admission, no transaction mutation.
"""
from copy import deepcopy
from pathlib import Path
import re
from cryptogenesis import codec
from cryptogenesis.submission import transaction_id
from sovereign_compute import native
from transport_lab import BoundLedger, verify_roster, verify_checkpoint, claim, m, e

ID = re.compile(r"[0-9a-f]{64}")
class Reject(ValueError): pass

def need(ok, why):
    if not ok: raise Reject(why)

def read(path): return codec.loads(path.read_bytes())

class VerifiedView:
    def __init__(self, profile, records, *, origin_pin, roster_pin, head_pin, height_pin, edition):
        need(set(profile)=={'bound','opening_prior','roster'}, 'PROFILE_FIELDS')
        bound=profile['bound']
        need(bound['origin']==origin_pin and bound['edition']==edition,'PROFILE_PIN')
        m.opening.compare_prior(bound['envelope'],profile['opening_prior'])
        ledger=BoundLedger(bound)
        need(verify_roster(ledger,profile['roster'])==roster_pin,'ROSTER_PIN')
        need(len(records)==height_pin,'PREFIX_LENGTH')
        self.receipts={}
        self.records=[]
        for h, r in enumerate(records,1):
            need(set(r)=={'row','checkpoint'},'RECORD_FIELDS')
            row=r['row']
            need(row['block']['body']['height']==h,'HEIGHT_ORDER')
            receipt=ledger.commit(row['block'])
            need(receipt==row['receipt'] and ledger.state==row['state'],'NATIVE_REPLAY_MISMATCH')
            verify_checkpoint(ledger,r['checkpoint'],profile['roster'],roster_pin)
            need(sum(a['balance'] for a in ledger.state['accounts'].values())+native.locked_supply(ledger.state)==10**18,'SUPPLY')
            for i, tx in enumerate(row['block']['body']['transactions']):
                if tx['body']['kind']=='transfer':
                    txid=transaction_id(tx)
                    need(txid not in self.receipts,'DUPLICATE_RECEIPT')
                    self.receipts[txid]={'transaction_id':txid,'height':h,'index':i,
                        'body':deepcopy(tx['body']),'receipt':deepcopy(receipt)}
            self.records.append(deepcopy(r))
        need(ledger.height==height_pin and ledger.tip==head_pin,'HEAD_PIN')
        self.head=claim(ledger,roster_pin)
        self.profile=deepcopy(profile)

    def route(self, method, path):
        """Pure route dispatcher; network publication intentionally absent."""
        if method!='GET': return 405, {'error':'READ_ONLY_FIXTURE','public_admission':False}
        if path=='/v1/profile':
            return 200, {'mode':'verified-local-archival-fixture','public_admission':False,
                         'profile':deepcopy(self.profile)}
        if path=='/v1/head':
            return 200, {'claim':deepcopy(self.head),'checkpoint':deepcopy(self.records[-1]['checkpoint'])}
        match=re.fullmatch(r'/v1/block/([1-9][0-9]*)',path)
        if match and len(match.group(1))<=len(str(len(self.records))):
            h=int(match.group(1))
            if 1<=h<=len(self.records): return 200,deepcopy(self.records[h-1])
        match=re.fullmatch(r'/v1/receipt/([0-9a-f]{64})',path)
        if match and match.group(1) in self.receipts:
            rec=self.receipts[match.group(1)]
            return 200, {'match':deepcopy(rec),'proof':deepcopy(self.records[rec['height']-1]),
                         'origin':self.head['origin'],'scope':'local archival fixture'}
        return 404,{'error':'NOT_FOUND_NOT_FINALIZED'}

def fixture(root, edition):
    profile={'bound':{'origin':read(root/'first.json')['origin'],'edition':edition,
                     'envelope':read(root/'origin')},
             'opening_prior':read(root/'opening-prior'),'roster':read(root/'witness-roster')}
    heights=sorted(int(p.name) for p in root.iterdir() if p.name.isdecimal() and p.is_file())
    need(heights==list(range(1,len(heights)+1)),'FIXTURE_HEIGHTS')
    records=[{'row':read(root/str(h)),'checkpoint':read(root/('witness-'+str(h)))} for h in heights]
    return profile,records

