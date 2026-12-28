"""Independent TEST-only resource branch. No live input, pre-existing keys or network."""
from argparse import ArgumentParser
from pathlib import Path
from hashlib import sha256
from eth_hash.auto import keccak
import json
from cryptogenesis import ledger, sdk, submission
from cryptogenesis.codec import digest
from cryptogenesis.wallet import read_json
from qualification.prague.developer.rpc import (HERE, NativeCampaign, StandardCrypto, state_head,
    OWNER, SECOND, account_alias, native_sdk, evm, prague, seal_reader, put, need)
from qualification.native_history import NativeHistory
from sovereign_compute import prague_resources as policy, prague_resource_execution as resource

SOURCE='cd0d98d541f685d7b8c84759014378edc2dc2bce'
def word(n):
    return f'{n:064x}'
def call(sig,*args):
    return keccak(sig.encode()).hex()[:8]+''.join(word(n) for n in args)
def code(path):
    return json.loads(path.read_bytes())['bytecode'].removeprefix('0x')
def plan(owner,recipient,bootstrap):
    token=code(HERE/'artifacts/@openzeppelin/contracts/token/ERC20/presets/ERC20PresetFixedSupply.sol/ERC20PresetFixedSupply.json')
    def label(x):
        return word(len(x))+x.encode().hex().ljust(64,'0')
    def asset(x):
        return token+word(128)+word(192)+word(1000000)+word(owner)+label(x)+label(x)
    uni=HERE/'markets/node_modules/@uniswap/v2-core/build'
    entry=code(Path(__file__).parent/'node_modules/@account-abstraction/contracts/artifacts/EntryPoint.json')
    def step(a):
        yield 'LAB-A',None,asset('LAB-A')
        yield 'LAB-B',None,asset('LAB-B')
        yield 'Factory',None,code(uni/'UniswapV2Factory.json')+word(owner)
        yield 'Pair',None,code(uni/'UniswapV2Pair.json')
        yield 'EntryPoint',None,entry
        yield 'factory nested creation',a[2],call('createPair(address,address)',a[0],a[1])
        if bootstrap:
            from subprocess import check_output
            init=check_output(['node',Path(__file__).with_name('bootstrap.cjs'),HERE],text=True).strip()
            yield 'PairBootstrap',None,init+word(a[2])+word(a[0])+word(a[1])
            pair=a[6]
            first,second=sorted(a[:2])
            for i,t in enumerate([first,second]):
                yield 'fund '+str(i),t,call('transfer(address,uint256)',pair,10000)
            yield 'mint',pair,call('mint(address)',owner)
            yield 'input',first,call('transfer(address,uint256)',pair,1000)
            yield 'swap',pair,call('swap(uint256,uint256,address,bytes)',0,906,recipient,128,0)
            return
        yield 'initialize',a[3],call('initialize(address,address)',a[0],a[1])
        for i in range(2):
            yield 'fund '+str(i),a[i],call('transfer(address,uint256)',a[3],10000)
        yield 'sync',a[3],call('sync()')
        yield 'input',a[0],call('transfer(address,uint256)',a[3],1000)
        yield 'swap',a[3],call('swap(uint256,uint256,address,bytes)',0,906,recipient,128,0)
    return step

def exercise(root,pin,bootstrap):
    if pin is None:
        cfg={'native_actor_roles':{'owner':OWNER,'receiver':SECOND},'base':SOURCE}
        c=NativeCampaign(root,cfg,digest('large-test-v1',cfg),StandardCrypto(memory_library='/lib/x86_64-linux-gnu/libcrypto.so.3'))
        chain=c.chain
    else:
        seals=seal_reader(root/'seals')
        history=NativeHistory(read_json(root/'genesis.json'),pin['chain_id'],seals)
        chain=history.ledger
    need('financial_authority' not in chain.genesis,'TEST only')
    supply=sdk.native_supply(chain)['total']
    owner,recipient=[int(account_alias(chain,x),16) for x in (OWNER,SECOND)]
    addresses,records=[],[]
    def advance():
        h=chain.height+1
        seal=seals(h)
        return history.advance(h,ledger.block_id(seal['native_block']['body']))[0]
    def govern(implementation,spec):
        if pin is None:
            c.activate(implementation,spec)
            new=c.chain
        else:
            new=advance()
        need(new.compute_config()['evm']==implementation and sdk.native_supply(new)['total']==supply,'governance')
        return new
    chain=govern(evm.PROFILE,evm.specification())
    chain=govern(prague.PROFILE,prague.specification())
    for i,(name,to,data) in enumerate(plan(owner,recipient,bootstrap)(addresses)):
        if i==1:
            chain=govern(policy.PROFILE,resource.specification())
        print(i,name,flush=True)
        msg=dict(data=data,value=0,gas=6000000 if to is None and i else 2000000)
        action='evm_create' if to is None else 'evm_call'
        if to is not None:
            target=f'{to:040x}'
            msg.update(to=target,code=evm.code_commitment(chain.state['compute']['evm'][target]['code']))
        payload=native_sdk.proposal(chain,OWNER,action,msg)['payload']
        expected=chain.transaction('compute',OWNER,payload,valid_for=1)
        need(expected['nonce']==i and payload['fee']<=6100000,'budget or nonce')
        prior=chain.state['accounts'][OWNER]['balance']
        if pin is None:
            packet=c.sign(OWNER,action,msg)
            need(packet['body']==expected,'changed proposal')
            c.include(packet)
            chain=c.chain
        else:
            packet,=seals(chain.height+1)['native_block']['body']['transactions']
            chain=advance()
        need(packet['body']==expected and set(packet['signatures'])==set(ledger.PQ_ONLY_ALGORITHMS),'authority')
        key=submission.transaction_id(packet)
        proof=native_sdk.record_proof(chain,'receipts',key)
        receipt=native_sdk.verify_record_proof(proof,chain.state_commitment(),'receipts',key)
        r=receipt['evm']
        need(prior-chain.state['accounts'][OWNER]['balance']==receipt['fee']==payload['fee'],'fee mismatch')
        need(sdk.native_supply(chain)['total']==supply,'supply')
        need((r['outcome']=='success')==(i!=5),'unexpected '+name+' outcome '+r['outcome'])
        deployed=None
        if to is None:
            addresses.append(int(r['address'],16))
            deployed=chain.state['compute']['evm'][r['address']]['code']
            if i:
                need(r['creation']['code_commitment']==evm.code_commitment(deployed),'runtime commitment')
        if name=='PairBootstrap':
            events=[e for e in r['logs'] if e['address']==f'{addresses[2]:040x}' and e['topics'][0]==keccak(b'PairCreated(address,address,address,uint256)').hex()]
            event,=events
            addresses.append(int(event['data'][:64],16))
            need(chain.state['compute']['evm'][f'{addresses[6]:040x}']['code']==records[3]['runtime'],'wrong nested code')
        records.append(dict(name=name,id=key,gas=r['gas_used'],fee=receipt['fee'],logs=r['logs'],
                            status=r['outcome'],target=msg.get('to'),data=data,runtime=deployed,address=r['address']))
    def read(address,sig,*args):
        addr=f'{address:040x}'
        commitment=evm.code_commitment(chain.state['compute']['evm'][addr]['code'])
        result=resource.query(chain,OWNER,addr,commitment,call(sig,*args))
        need(result['outcome']=='success','query')
        return bytes.fromhex(result['output'])
    if bootstrap:
        need(read(addresses[6],'balanceOf(address)',owner).hex()==word(9000),'wrong LP amount')
        need(read(addresses[2],'getPair(address,address)',addresses[0],addresses[1]).hex()==word(addresses[6]),'registry')
    reserve=read(addresses[6 if bootstrap else 3],'getReserves()')
    need(reserve[:64].hex()==word(11000)+word(9094),'wrong reserves')
    need(read(max(addresses[:2]) if bootstrap else addresses[1],'balanceOf(address)',recipient).hex()==word(906),'wrong recipient')
    need(read(addresses[2],'allPairsLength()').hex()==word(int(bootstrap)),'unexpected pair')
    need(chain.state['compute']['receipts'][records[0]['id']]['evm']['output']==records[0]['runtime'],'old receipt')
    head=state_head(chain)
    if pin is None:
        put(root,'pin.json',head)
    else:
        need(head==pin,'terminal pin mismatch')
        history.close()
    report=dict(head=head,fromAddress=f'0x{owner:040x}',recipient=f'0x{recipient:040x}',records=records,supply=supply)
    print('PASS',head['height'])
    return report

if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('--pin',type=Path)
    parser.add_argument('--bootstrap',action='store_true')
    args=parser.parse_args()
    report=exercise(args.root,read_json(args.pin) if args.pin else None,args.bootstrap)
    if args.pin:
        need(report==read_json(args.root/'report.json'),'different report')
    else:
        put(args.root,'report.json',report)
