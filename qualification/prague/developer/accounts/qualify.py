"""Two native PQ owners operate an unchanged legacy Gnosis smart account on a disposable ledger."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from subprocess import check_output
from tempfile import TemporaryDirectory

from cryptogenesis import ledger, sdk, submission, wallet
from cryptogenesis.codec import digest
from cryptogenesis.wallet import read_json
from qualification.native_history import NativeHistory
from ..rpc import (BASE, HERE, OWNER, SECOND, Index, NativeCampaign, StandardCrypto, account_alias,
                   evm, native_sdk, need, prague, put, seal_reader, state_head)

ROLES = [OWNER, SECOND, 'sponsor-2']


def compile_plan(chain, source):
    accounts = {account_alias(chain, actor): actor for actor in ROLES}
    result = check_output(['node','plan.cjs',source.resolve(),*accounts], cwd=HERE/'accounts', timeout=60)
    return accounts, json.loads(result)


def payload(chain, plan, step, actor, gas=evm.MAX_GAS):
    _, to, data, _ = step
    action = 'evm_create' if to is None else 'evm_call'
    args = {'data':data[2:], 'value':0, 'gas':gas}
    if to:
        args.update(to=to[2:],code=evm.code_commitment(plan['runtime'][to]))
    return native_sdk.proposal(chain, actor, action, args)['payload']


def sign(campaign, plan, step, actor, gas=evm.MAX_GAS):
    chain = campaign.chain
    body = chain.transaction('compute', actor, payload(chain,plan,step,actor,gas), valid_for=2)
    return ledger.envelope(body, wallet.sign_message(chain.crypto,campaign.keys[actor],ledger.tx_message(body)))


def produce(root, source, library):
    profile = {'native_actor_roles':dict(enumerate(ROLES)), 'base':BASE}
    campaign = NativeCampaign(root, profile, digest('disposable-multisig-v1',ROLES), StandardCrypto(memory_library=library))
    campaign.activate(evm.PROFILE,evm.specification())
    campaign.activate(prague.PROFILE,prague.specification())
    names, plan = compile_plan(campaign.chain,source)
    steps = plan['steps']
    first = [sign(campaign,plan,step,names[step[0]]) for step in steps[:2]]
    conflict = sign(campaign,plan,steps[0],OWNER,evm.MAX_GAS-1)
    with TemporaryDirectory() as directory:
        path = Path(directory)/'pool'
        pool = submission.TransactionPool(path,campaign.chain.chain_id)
        with ThreadPoolExecutor(max_workers=2) as executor:
            pending = [executor.submit(pool.submit,packet,campaign.chain.fork()) for packet in first]
            need(all(f.result()['state']=='queued' for f in pending),'concurrent admission failed')
        try:
            pool.submit(conflict,campaign.chain)
        except submission.ConflictingNonce:
            pass
        else:
            raise ValueError('conflicting sender nonce accepted')
        pool = submission.TransactionPool(path,campaign.chain.chain_id)
        for _ in first:
            chain = campaign.chain
            read = seal_reader(root/'seals')
            blocks = [read(n)['native_block'] for n in range(1,chain.height+1)]
            plans = pool._plans(chain,blocks,reserve=False,count=2)
            need(plans,'queue lost accepted operation')
            campaign.include(plans[0][1]['transactions'][0])
        pool._plans(campaign.chain,[read(n)['native_block'] for n in range(1,5)],reserve=False,count=1)
        need(all(pool.submit(p,campaign.chain)['state']=='certified' for p in first),'duplicate recovery failed')
    for step in steps[2:]:
        campaign.include(sign(campaign,plan,step,names[step[0]]))
    put(root,'head.json',state_head(campaign.chain))


def verify(root, source, head):
    read = seal_reader(root/'seals')
    genesis = read_json(root/'genesis.json')
    need('financial_authority' not in genesis,'TEST only')
    history = NativeHistory(genesis,head['chain_id'],read)
    chain = history.ledger
    supply = sdk.native_supply(chain)['total']
    names, plan = compile_plan(chain,source)
    index = Index()
    results = []
    deployments = {s[0]:s for s in plan['steps'][:2]}
    try:
        for height in range(1,10):
            seal = read(height)
            block = seal['native_block']['body']
            before = chain
            chain, _ = history.advance(height,ledger.block_id(block))
            need(sdk.native_supply(chain)['total']==supply,'native supply changed')
            if height<=2:
                continue
            packet, = block['transactions']
            body = packet['body']
            actor = body['actor']
            step = deployments.pop(account_alias(before,actor)) if height<=4 else plan['steps'][height-3]
            expected = payload(before,plan,step,names[step[0]])
            need(body==before.transaction('compute',names[step[0]],expected,valid_for=5-height if height<=4 else 2)
                 and set(packet['signatures'])==set(ledger.PQ_ONLY_ALGORITHMS),'unexpected authorization')
            index.add(chain,seal)
            key = '0x'+submission.transaction_id(packet)
            row = index.receipts[key]
            need(int(row['status'],16)==int(step[3]),f'incorrect status at {height}')
            target = row['contractAddress'] or row['to']
            code = chain._state['compute']['evm'][target[2:]]['code']
            need(code==plan['runtime'][target],'different runtime')
            if not step[3]:
                need(not row['logs'] and before.state['compute']['evm']==chain.state['compute']['evm'],'rollback failed')
            if height>=4:
                for address, data in plan['reads'].items():
                    value = prague.query(chain,OWNER,address[2:],evm.code_commitment(plan['runtime'][address]),
                                         data[2:],gas=evm.MAX_GAS)
                    wanted = (23 if height>=8 else 0) if address==plan['target'] else (2 if height>=8 else int(height>=6))
                    need(value['outcome']=='success' and int(value['output'],16)==wanted,f'wrong read at {height}')
            results.append({'transaction':index.transactions[key],'receipt':row,'contract':target[2:],'runtime':code})
        need(state_head(chain)==head and not deployments,'terminal pin mismatch')
        return {'scope':'disposable Gnosis contract account','pin':head,'records':results,
                'account':plan['account'],'target':plan['target'],'confirmations':2,'value':23}
    finally:
        history.close()


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('source',type=Path)
    parser.add_argument('--pin',type=Path)
    parser.add_argument('--library',default='/lib/x86_64-linux-gnu/libcrypto.so.3')
    opts = parser.parse_args()
    if opts.pin:
        print(json.dumps(verify(opts.root,opts.source,read_json(opts.pin)),indent=2))
    else:
        produce(opts.root,opts.source,opts.library)
