"""Finite TEST endurance control. Signed certificates, separate from live round tests."""
from pathlib import Path
import os
import sys
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import patch

from cryptogenesis import codec, custody, history, ledger, submission, wallet, wallet_sdk
from qualification.sovereign_key_recovery.reference import candidate_account_id
from test_edge import check, packet
from test_intake import exercise


def sustain(feed, chain, keys, roles, first, c, wp, witnesses, stmt, srv):
    local, _, site, gateway, _, leaf, _, _, restart = srv
    t = int(time.time())
    def checkpoint():
        s = dict(stmt,height=chain.height,block_id=chain.tip,state_root=chain.state_commitment(),
                 issued_at=t,valid_until=t+3600)
        return history.assemble([history._sign(n,witnesses[n],s,wp,c) for n in list(witnesses)[:2]])

    def append(tx):
        body = chain.prepare_block([tx])
        block = dict(body=body,certificate={n:wallet.sign_message(c,keys[n],ledger.block_message(body))
                                         for n in roles[:3]})
        chain.commit(block)
        cp = checkpoint()
        wallet.write_json(feed/f'block-{chain.height}.json',block)
        wallet.write_json(feed/f'{chain.height}.json',cp)
        wallet.write_json(feed/'head.json',cp,replace=True)

    def grant():
        user = wallet.new_keys(c,ledger.PQ_ONLY_ALGORITHMS)
        account = candidate_account_id(chain.chain_id,user)
        card = wallet_sdk.receive_card(chain.chain_id,account,ledger.make_policy(user.values()))
        request = local.backend.request('/quote',codec.canonical(dict(card=card)))['request']
        identifier = custody.inspect_request(chain,request)['request_id']
        proofs = [wallet_sdk._fragment(chain,request,identifier,k,'proof') for k in user.values()]
        data = codec.canonical(dict(card=card,request=request,proofs=proofs))
        return local.backend.request('/fund',data)['id'], data

    txid = submission.transaction_id(first['body']['transactions'][0])
    original = packet(gateway,leaf,'/proof/'+txid)
    offered = []
    def offer(tx):
        offered.append(tx)
        return {'accepted':True}
    intake = SimpleNamespace(offer=offer)
    with patch('time.time',side_effect=lambda:t):
        for i in range(17):
            ident,data = grant()
            local.backend.pump(intake)
            tx, = offered
            offered.clear()
            append(tx)
            local.backend.pump(intake)
            check(local.backend.request('/fund',data)['id']==ident and not offered,'grant duplicated')
        restart()
        try:
            grant()
        except submission.QueueFull:
            pass
        else:
            raise ValueError('budget exceeded')
        check(local.backend.request('/availability', b'')['faucet']=='limited', 'grant limit status')
        print('PASS 17 unique grants, durable daily allowance and identical retry',flush=True)
        while chain.height<101:
            tx = chain.transaction('transfer','sponsor',{'to':'recipient','amount':1})
            append(ledger.envelope(tx,wallet.sign_message(c,keys['sponsor'],ledger.tx_message(tx))))
            if chain.height%10==0:
                local.backend.refresh()
        local.backend.refresh()
        t+=3601
        check(packet(gateway,leaf,'/head')[0]!=200,'expired')
        wallet.write_json(feed/'head.json',checkpoint(),replace=True)
        restart()
        check(original[0]==200 and packet(gateway,leaf,'/proof/'+txid)==original,'original lost')
        check(packet(gateway,leaf,'/bodies/101/1?certified=1')[0]==200,'large height')
        check(local.backend.chain.height==101 and local.backend.chain.tip==chain.tip and
              local.backend.chain.state_commitment()==chain.state_commitment(),'restored tip')
        pause = local.backend.state/'PAUSE'
        pause.touch()
        tx = chain.transaction('transfer','sender',{'to':'recipient','amount':2})
        item = ledger.envelope(tx,wallet.sign_message(c,keys['sender'],ledger.tx_message(tx)))
        try:
            local.backend.request('/send',codec.canonical(item))
        except submission.StaleView:
            pass
        else:
            raise ValueError('intake not paused')
        check(packet(gateway,leaf,'/proof/'+txid)==original,'paused reads')
        pause.unlink()
        print('PASS h101, renewal at simulated +3601s, restart, paused reads, same h1 receipt',chain.tip)


if __name__=='__main__':
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        exercise(Path(tmp),Path(sys.argv[1]),sustain,daily=17)
