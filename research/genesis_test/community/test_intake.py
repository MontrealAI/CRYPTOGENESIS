"""Synthetic endpoint tests. One signed fixture head, no validators or live finality."""
import argparse
import os
from pathlib import Path
import tempfile
import time
from unittest.mock import patch

from cryptogenesis import archive, codec, custody, history, history_renewal, ledger, wallet, wallet_sdk, wallet_network
from qualification.sovereign_key_recovery.reference import candidate_account_id
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger

from test_edge import check, packet, servers
from worker import sha


def exercise(d, js, browser=None, daily=100):
    c = StandardCrypto()
    roles = ('a','b','c','d')
    governors = ('g1','g2','g3','g4')
    accounts = ('sponsor','recipient','fees','sender')
    keys = {n:wallet.new_keys(c,ledger.PQ_ONLY_ALGORITHMS)
            for n in (*roles,*governors,*accounts,'issuer','applicant')}

    def policy(n):
        return ledger.make_policy(keys[n].values())

    def transfer(chain, name, amount):
        body = chain.transaction('transfer',name,dict(to='recipient',amount=amount))
        return ledger.envelope(body,wallet.sign_message(c,keys[name],ledger.tx_message(body)))

    g = ledger.make_genesis({n:{'balance':{'sponsor':9900,'sender':100}.get(n,0),'policy':policy(n)} for n in accounts},
        {n:policy(n) for n in roles},name='Isolated adapter unit TEST',pq_only=True,
        validator_replacement=True,native_rounds=True,sustained_rounds=True,
        governors={n:policy(n) for n in governors},native_asset=dict(symbol='TEST',decimals=0),
        native_fees=dict(collector='fees',transfer=9,registration=14))
    chain = StandardNativeLedger(g,c)
    body = chain.prepare_block([transfer(chain,'sponsor',1)])
    first = dict(body=body,certificate={n:wallet.sign_message(c,keys[n],ledger.block_message(body)) for n in roles[:3]})
    chain.commit(first)
    feed = d/'feed'
    feed.mkdir()
    wp, witnesses = history_renewal._fixture_policy(chain.chain_id,1,ledger.PQ_ONLY_ALGORITHMS,c)
    profile = dict(schema=wallet_network.PROFILE,chain_id=chain.chain_id,genesis=g,
                   witness_policy=wp,witness_pin=history.policy_digest(wp),minimum_height=1)
    wallet.write_json(feed/'profile.json',profile)
    wallet.write_json(feed/'block-1.json',first)
    archive.write_archive(feed/'history.jsonl',g,[first])
    now = int(time.time())
    stmt = dict(schema=history.STATEMENT,chain_id=chain.chain_id,policy_digest=profile['witness_pin'],
        policy_version=1,height=1,block_id=chain.tip,state_root=chain.state_commitment(),
        issued_at=now,valid_until=now+3600)
    witness = history.assemble([history._sign(n,witnesses[n],stmt,wp,c) for n in list(witnesses)[:2]])
    for name in ('head.json','1.json'):
        wallet.write_json(feed/name,witness)
    for name in ('sponsor','issuer'):
        wallet.save_wallet(d/name,keys[name])
    issuer = sha(codec.canonical(policy('issuer')))
    with servers(d,feed,js,issuer,read_only=False,keys=d,daily=daily) as srv:
        local, _, site, gateway, _, leaf, _, _, restart = srv
        if browser:
            return browser(feed,chain,keys,roles,first,c,wp,witnesses,stmt,srv)
        def post(route, data, expected=200):
            code,raw = packet(gateway,leaf,route,method='POST',origin=site,data=codec.canonical(data))
            check(code==expected,(route,code,expected))
            return codec.loads(raw)
        who = candidate_account_id(chain.chain_id,keys['applicant'])
        card = wallet_sdk.receive_card(chain.chain_id,who,policy('applicant'))
        quote = post('/quote',dict(card=card))
        request = quote['request']
        approved = custody.inspect_request(chain,request)['request_id']
        proofs = [wallet_sdk._fragment(chain,request,approved,key,'proof') for key in keys['applicant'].values()]
        fund = dict(card=card,request=request,proofs=proofs)
        post('/fund',dict(fund,proofs=[]),400)
        receipt = post('/fund',fund)
        check(receipt['state']=='queued','grant falsely certified')
        signed = transfer(chain,'sender',7)
        payment = post('/send',signed)
        check(payment['state']=='queued','payment falsely certified')
        post('/send',dict(signed,signatures={}),400)
        post('/send',transfer(chain,'sender',8),409)
        post('/send',transfer(chain,'sponsor',8),400)
        check(post('/accounts',{'accounts':['sender']})['checkpoint']==witness,'account view')
        restart()
        check(receipt==post('/fund',fund)==post('/quote',dict(card=card)),'grant retry')
        check(payment==post('/send',signed),'transfer retry')
        for row in (payment,receipt):
            status,wire = packet(gateway,leaf,'/proof/'+row['id'])
            check(status==200 and codec.loads(wire)=={'state':'queued'},'no finality available')
        with local.backend.pool._connect() as db:
            check(db.execute('select count(*) from envelopes').fetchone()[0]==2,'duplicate admission')
        db = local.backend.broker._connect()
        try:
            check(tuple(db.execute('select count(*),sum(debit) from enrollment').fetchone())==(1,114),'grant reservation')
        finally:
            db.close()
        for count in range(3):
            post('/quote',dict(card=card))
        post('/quote',dict(card=card),429)
        from types import SimpleNamespace
        delivered = []
        def offer(tx):
            delivered.append(codec.canonical(tx))
            if len(delivered)==1:
                raise TimeoutError('simulated lost acknowledgment')
            return {'accepted':True}
        intake = SimpleNamespace(offer=offer)
        try:
            local.backend.pump(intake)
        except TimeoutError:
            pass
        restart()
        for _ in range(3):
            local.backend.pump(intake)
        # Native delivery rotates fairly between queued identities.
        check(len(delivered)==4 and len(set(delivered))==2 and delivered[:2]==delivered[2:]
              and codec.canonical(signed) in delivered,'same bytes after lost acknowledgment')
        with patch('time.time',return_value=now+3601):
            check(packet(gateway,leaf,'/head')[0]!=200,'expired head served')
            renewed = dict(stmt,issued_at=now+3601,valid_until=now+7201)
            refreshed = history.assemble([history._sign(n,witnesses[n],renewed,wp,c) for n in list(witnesses)[:2]])
            wallet.write_json(feed/'head.json',refreshed,replace=True)
            check(packet(gateway,leaf,'/head')[0]==200,'same-tip renewal')
            restart()
            check(codec.loads(packet(gateway,leaf,'/anchor')[1])==witness and
                  codec.loads(packet(gateway,leaf,'/head')[1])==refreshed,'renewal changed origin')
            print('PASS expired head refused, same-tip renewal at +3601s, original retained across restart')
        print('PASS one grant reservation (114), signed transfer, duplicate retries after restart, pending only, traffic limit')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('js',type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        exercise(Path(tmp),args.js)
