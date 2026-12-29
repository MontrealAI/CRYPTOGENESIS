"""Direct unchanged v2 Factory.createPair on a dedicated TEST leaf after v3.

Invoke from the clean, pinned experimental worktree with PYTHONPATH set to
the checkout root. The only writes are local disposable fixture files.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output

from eth_hash.auto import keccak

from cryptogenesis import ledger, sdk, submission, wallet
from cryptogenesis.codec import digest
from qualification.native_history import NativeHistory, seal_reader
from qualification.prague.developer.extended.successor import plan, call, word
from qualification.prague.developer.rpc import (NativeCampaign, StandardCrypto, state_head,
    OWNER, SECOND, account_alias, need, put)
from sovereign_compute import evm, evm_review, native, native_sdk, prague
from sovereign_compute import prague_call_lab as lab, prague_resources, prague_resource_execution as v3


SOURCE = 'a697dce09cce5a0539d406af9fe4c4a29bc56248'


def actions(owner, recipient, addresses):
    # Reuse the exact existing market fixtures up to and including the failed v3 call.
    old = plan(owner, recipient, True)(addresses)
    for _ in range(6):
        yield next(old)
    yield 'direct after vote', addresses[2], call('createPair(address,address)', addresses[0], addresses[1])
    pair = addresses[5]
    first, second = sorted(addresses[:2])
    for i, token in enumerate([first, second]):
        yield 'fund ' + str(i), token, call('transfer(address,uint256)', pair, 10000)
    yield 'mint', pair, call('mint(address)', owner)
    yield 'input', first, call('transfer(address,uint256)', pair, 1000)
    yield 'swap', pair, call('swap(uint256,uint256,address,bytes)', 0, 906, recipient, 128, 0)


def execute(root, pin):
    need(check_output(['git','rev-parse','HEAD'], text=True).strip() == SOURCE, 'source')
    need(not check_output(['git','status','--porcelain','--untracked-files=no']), 'modified source')
    if pin:
        raw = (root/'pin.json').read_bytes()
        need(sha256(raw).hexdigest() == pin, 'anchor digest')
        expected_head = json.loads(raw)
        read = seal_reader(root/'seals')
        history = NativeHistory(wallet.read_json(root/'genesis.json'),expected_head['chain_id'],read)
        chain = history.ledger
    else:
        cfg = lab.registration(SOURCE)
        campaign = NativeCampaign(root, cfg, digest('direct-call-lab-v1',cfg), StandardCrypto(
            memory_library='/lib/x86_64-linux-gnu/libcrypto.so.3'))
        chain = campaign.chain

    need('financial_authority' not in chain.genesis, 'TEST only')
    supply = sdk.native_supply(chain)['total']
    owner, recipient = [int(account_alias(chain,x),16) for x in (OWNER,SECOND)]
    addresses, records = [], []

    def advance():
        h = chain.height + 1
        return history.advance(h,ledger.block_id(read(h)['native_block']['body']))[0]

    def govern(profile, spec):
        if pin:
            new = advance()
        else:
            campaign.activate(profile,spec)
            new = campaign.chain
        successor = new.state['evolution_registry']['active']['evm']
        need(new.compute_config()['evm']==profile and successor['source']==SOURCE and
             successor['specification']==spec and sdk.native_supply(new)['total']==supply, 'governance')
        return new

    chain = govern(evm.PROFILE,evm.specification())
    chain = govern(prague.PROFILE,prague.specification())
    for i,(name,to,data) in enumerate(actions(owner,recipient,addresses)):
        if i==1:
            chain = govern(prague_resources.PROFILE,v3.specification())
        if i==6:
            chain = govern(lab.PROFILE,lab.specification())
        profile = chain.compute_config()['evm']
        gas = lab.MAX_CALL_GAS if i==6 else 6_000_000 if to is None and i else 2_000_000
        message = dict(data=data,value=0,gas=gas)
        action = 'evm_create' if to is None else 'evm_call'
        if to is not None:
            target = f'{to:040x}'
            message.update(to=target,code=evm.code_commitment(chain.state['compute']['evm'][target]['code']))
        proposal = native_sdk.proposal(chain,OWNER,action,message)
        payload = native_sdk.read_proposal(chain,OWNER,proposal)
        expected = chain.transaction('compute',OWNER,payload,valid_for=1)
        need(expected['nonce']==i and payload['fee']<=6_100_000 and (native.declared_fuel(payload) if i else evm.declared(action,prague.inputs(profile,payload['input'])))==gas,'scope')
        review = evm_review.signing_review(chain,payload)
        need(review['evm_runtime']==profile and review['evm_gas']==str(gas) and
             review['evm_native_debit']==str(payload['fee']), 'review')
        if i==6:
            need(records[5]['data']==data and records[5]['target']==message['to'] and
                 review['evm_selector']==data[:8] and review['evm_code']==message['code'], 'direct replay')
        prior = chain.state['accounts'][OWNER]['balance']
        if pin:
            packet, = read(chain.height+1)['native_block']['body']['transactions']
            chain = advance()
        else:
            packet = campaign.sign(OWNER,action,message)
            need(packet['body']==expected,'changed proposal')
            campaign.include(packet)
            chain = campaign.chain
        need(packet['body']==expected and set(packet['signatures'])==set(ledger.PQ_ONLY_ALGORITHMS),'authority')
        key = submission.transaction_id(packet)
        proof = native_sdk.record_proof(chain,'receipts',key)
        receipt = native_sdk.verify_record_proof(proof,chain.state_commitment(),'receipts',key)
        result = receipt['evm']
        need(prior-chain.state['accounts'][OWNER]['balance']==receipt['fee']==payload['fee'],'charge')
        need(sdk.native_supply(chain)['total']==supply,'supply')
        need((result['outcome']=='success')==(i!=5),'outcome for '+name)
        need(result['gas_used']<=gas and (i==0 or receipt['evm_profile']==profile),'profile')
        native.validate_snapshot(chain,chain.state,chain.height)
        deployed = None
        if to is None:
            addresses.append(int(result['address'],16))
            deployed = chain.state['compute']['evm'][result['address']]['code']
            if i:
                need(result['creation']['code_commitment']==evm.code_commitment(deployed),'runtime')
        if i==5:
            need(not result['logs'] and result['gas_used']<=2_000_000,'failed call effects')
            a = message['to']
            answer = v3.query(chain,OWNER,a,message['code'],call('allPairsLength()'))
            need(answer['outcome']=='success' and answer['output']==word(0),'unchanged factory')
        if i==6:
            event, = [e for e in result['logs'] if e['address']==message['to'] and
                      e['topics'][0]==keccak(b'PairCreated(address,address,address,uint256)').hex()]
            pair = event['data'][24:64]
            addresses.append(int(pair,16))
            need(chain.state['compute']['evm'][pair]['code']==records[3]['runtime'],'pair runtime')
            need(result['gas_used']>2_000_000 and receipt['fee']==3_000_003,'changed budget')
        records.append(dict(name=name,id=key,height=chain.height,profile=profile,reserved=gas,
                            gas=result['gas_used'],fee=receipt['fee'],logs=result['logs'],
                            status=result['outcome'],target=message.get('to'),data=data,runtime=deployed,
                            address=result['address'],output=result['output']))
        print(chain.height, name, result['outcome'], result['gas_used'], key, flush=True)
    def read_word(address,sig,*args):
        addr=f'{address:040x}'
        commitment=evm.code_commitment(chain.state['compute']['evm'][addr]['code'])
        result=lab.query(chain,OWNER,addr,commitment,call(sig,*args))
        need(result['outcome']=='success','query')
        return result['output']
    pair=addresses[5]
    need(read_word(pair,'balanceOf(address)',owner)==word(9000),'LP ownership')
    need(read_word(addresses[2],'getPair(address,address)',*addresses[:2])==word(pair),'registry')
    need(read_word(pair,'getReserves()')[:128]==word(11000)+word(9094),'reserves')
    need(read_word(max(addresses[:2]),'balanceOf(address)',recipient)==word(906),'recipient')
    need(read_word(addresses[2],'allPairsLength()')==word(1),'pair count')
    prior = chain.state['compute']['receipts'][records[5]['id']]
    need(prior['status']=='reverted' and prior['evm_profile']==prague_resources.PROFILE,'preserve v3')
    head = state_head(chain)
    report = dict(head=head,fromAddress=f'0x{owner:040x}',recipient=f'0x{recipient:040x}',
                  records=records,supply=supply,source=SOURCE,prior=v3.specification(),specification=lab.specification(),
                  liquidity=9000,reserves=[11000,9094],outputAmount=906,pair=f'{pair:040x}')
    if pin:
        need(expected_head==head and wallet.read_json(root/'report.json')==report,'pinned report')
        history.close()
    else:
        put(root,'pin.json',head)
        put(root,'report.json',report)
    print('PASS',head['height'],sha256((root/'pin.json').read_bytes()).hexdigest())


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('root',type=Path)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--fresh',action='store_true',help='generate one unrelated disposable fixture')
    mode.add_argument('--pin',help='replay only against the independently supplied SHA-256')
    args=parser.parse_args()
    if args.pin is not None and (len(args.pin)!=64 or any(ch not in '0123456789abcdef' for ch in args.pin)):
        parser.error('a lowercase SHA-256 pin is required for replay')
    execute(args.root,args.pin)
