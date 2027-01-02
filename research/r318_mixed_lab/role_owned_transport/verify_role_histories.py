"""Detached keyless replay plus OpenSSL CLI mutations, no network or signing."""
import sys,base64,json
from pathlib import Path
from cryptogenesis import codec,crypto,ledger as L
from cryptogenesis.submission import transaction_id
from transport_lab import MixedLab,m,e,need,verify_roster,verify_checkpoint,CHECKPOINT
from sovereign_compute import native
def main(root,source):
    s=e.read(root/'summary.json');env=e.read(root/'origin');roster=e.read(root/'witness-roster')
    m.opening.compare_prior(env,e.read(root/'opening-prior'))
    ledger=MixedLab(env,s['origin'],e.manifest(source))
    pin=verify_roster(ledger,roster);need(pin==s['roster_pin'],'ROSTER_PIN')
    cli=crypto.OpenSSLCrypto(binary="openssl")
    n=0;ids={}
    def check(policy,proof,msg):
        nonlocal n
        need(set(proof)==set(L.PQ_ONLY_ALGORITHMS),'FAMILIES')
        for alg,sig in proof.items():
            pub=policy['keys'][alg];need(cli.verify(alg,pub,sig,msg),'ORIGINAL_SIG')
            mutated=bytearray(base64.b64decode(sig,validate=True));mutated[0]^=1
            need(not cli.verify(alg,pub,base64.b64encode(mutated).decode('ascii'),msg),'ALTERED_ACCEPTED')
            n+=1
    for h in range(1,19):
        row=e.read(root/str(h));w=e.read(root/('witness-'+str(h)));b=row['block'];msg=ledger.finality_message(b['body'])
        need(len(b['certificate'])==3 and len(w['proof'])==2,'QUORUM')
        for name,sig in b['certificate'].items():
            check(ledger.state['validators'][name],sig,msg)
        receipt=ledger.commit(b)
        need(receipt==row['receipt'] and ledger.state==row['state'],'REPLAY_STATE')
        verify_checkpoint(ledger,w,roster,pin)
        for name,sig in w['proof'].items():
            check(roster['instrument']['policies'][name],sig,CHECKPOINT+codec.canonical(w['claim']))
        need(sum(a['balance'] for a in ledger.state['accounts'].values())+native.locked_supply(ledger.state)==10**18,'SUPPLY')
        for tx in b['body']['transactions']:
            if tx['body']['kind']=='transfer':
                i=transaction_id(tx);need(i not in ids,'DUPLICATE_RECEIPT');ids[i]=h
    need(ledger.tip==s['tip'] and ledger.height==18,'TERMINAL')
    need(ledger.state['operating']['first']==ledger.state['operating']['retired']==16,'HANDOFF')
    need(ids[s['day_one']['match']['transaction_id']]==4 and ids[s['day_two_new']['match']['transaction_id']]==18,'RECEIPTS')
    need(s['day_one']['match']==s['day_two_original']['match'],'RECEIPT_CHANGED')
    need(n==180,'SIGNATURE_COUNT')
    print(json.dumps(dict(origin=s['origin'],tip=s['tip'],height=18,original_native_components=n,altered_refused=n,receipt_heights=ids,conserved_atoms=str(10**18),native_scope='keyless exact installed wheel replay; independent CLI signature checks; no field or next-day claim'),indent=2))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
