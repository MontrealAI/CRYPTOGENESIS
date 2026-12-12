"""Offline signature unit test, no validators, RPC servers, benchmark clocks or Compute."""
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parent))
import contract as c
import native


def rejection(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError('altered evidence was accepted')


def exercise(lib):
    from cryptogenesis import ledger,wallet
    from qualification.component_consensus import ComponentCrypto
    from qualification.distributed_peer import signed_message
    from qualification.unified_network import SUSTAINED_SEAL_FORMAT,verify_certified
    from qualification.unified_rules import Routes,StandardNativeLedger
    crypto=ComponentCrypto(lib)
    cfg=c.config()
    cell=next(c.programme(cfg))
    seats=native.names(cfg['n'])
    actors=('alice','bob','collector')
    governors=tuple(f'governor-{i}' for i in range(4))
    keys={k:wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS) for k in (*actors,*governors,*seats)}
    policies={k:ledger.make_policy(v.values()) for k,v in keys.items()}
    genesis=ledger.make_genesis({k:dict(balance=100000,policy=policies[k]) for k in actors},
        {k:policies[k] for k in seats},pq_only=True,validator_replacement=True,
        native_rounds=True,sustained_rounds=True,validator_capacity=ledger.COMPONENT_TEST_PROFILE,
        native_asset=dict(symbol='TEST',decimals=0),governors={k:policies[k] for k in governors},
        native_fees=dict(collector='collector',transfer=2,registration=5))
    chain=StandardNativeLedger(genesis,crypto)
    c.check(chain.validator_count==25 and chain.quorum==17,'unexpected installed quorum')
    args=chain.transaction('transfer','alice',dict(to='bob',amount=11))
    body=chain.prepare_block([ledger.envelope(args,wallet.sign_message(crypto,keys['alice'],ledger.tx_message(args)))])
    routes=Routes(chain,[body],prepared_timeouts=True)
    tip=ledger.block_id(body)
    packets={k:[] for k in seats}

    def packet(k,kind):
        p=dict(kind=kind,validator=k,proposal=tip)
        if kind=='application':
            p['signatures']=wallet.sign_message(crypto,keys[k],chain.finality_message(body))
        else:
            p.update(round=0)
            if kind=='proposal':
                p['prior']=-1
            p['signatures']=routes.sign_packet(keys[k],p,signed_message(routes,p))
        packets[k].append(p)
        return p

    def proof(kind):
        sigs={k:packet(k,kind)['signatures'] for k in seats}
        return {k:sigs[k] for k in seats[:chain.quorum]}

    def phase(kind):
        return dict(round=0,phase=kind,proposal=tip,signatures=proof(kind))

    seal=dict(format=SUSTAINED_SEAL_FORMAT,anchor=routes.anchor,candidates=[body],lock_observations=[],
              proposal=packet(seats[0],'proposal'),prevotes=phase('prevote'),precommits=phase('precommit'),
              prior_prevotes=None,timeouts=[],native_block=dict(body=body,certificate=proof('application')))
    del keys,chain,routes,crypto
    reader=StandardNativeLedger(genesis,ComponentCrypto(lib))
    advanced=verify_certified(reader,seal)
    c.check(advanced.tip==tip and advanced.state['accounts']['bob']['balance']==100011,'replay')
    counts,active=native.duties(reader,seal,packets)
    c.check(len(active)==len(seats) and counts['application']['included']==17,'coverage')
    for i in range(3):
        missing=deepcopy(packets)
        del missing[seats[-1]][i]
        rejection(lambda:native.duties(reader,seal,missing))
    wrong=deepcopy(seal)
    wrong['anchor']['roster']='substituted'
    rejection(lambda:verify_certified(reader,wrong))
    weak=deepcopy(seal)
    weak['native_block']['certificate'].pop(seats[0])
    rejection(lambda:verify_certified(reader,weak))
    altered=deepcopy(packets)
    altered[seats[-1]][-1]['signatures']=packets[seats[0]][-1]['signatures']
    rejection(lambda:native.duties(reader,seal,altered))
    rejection(lambda:native.inventory(reader,c.config(37),cell,list(range(1,26))))
    print('Offline TEST certificate verified. 25 roster entries, quorum 17, 7 negative checks passed.')
    print(c.encode(counts).decode())
    print('No peer processes, Compute, load or scale credit.')


if __name__=='__main__':
    wheel,lib=map(Path,sys.argv[1:])
    c.check(sys.flags.isolated and c.sha(wheel)==c.sovereign.WHEEL and c.sha(lib)==c.pilot.PROVIDER,
            'pinned wheel and provider required')
    with TemporaryDirectory() as tmp:
        with ZipFile(wheel) as archive:
            archive.extractall(tmp)
        sys.path.insert(0,tmp)
        exercise(lib)
