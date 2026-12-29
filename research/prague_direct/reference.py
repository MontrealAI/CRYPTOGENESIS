"""Anvil Prague comparison derived from #420 extended/compare.py for the direct TEST leaf.
The caller is a synthetic account in a separate disposable loopback reference.
"""
from hashlib import sha256
from pathlib import Path
from time import sleep
from urllib.request import Request,urlopen
from subprocess import Popen
import json, shutil, socket, sys
from eth_hash.auto import keccak

if __name__ == '__main__':
    from argparse import ArgumentParser
    parser=ArgumentParser()
    parser.add_argument('report',type=Path)
    parser.add_argument('--mode',choices=('matched','nonzero-beneficiary','initial'),default='matched')
    args=parser.parse_args()
    report=json.loads(args.report.read_bytes())
    cid=int(report['head']['chain_id'][:16],16)
    account=report['fromAddress']
    binary=Path(shutil.which('anvil'))
    if sha256(binary.read_bytes()).hexdigest()!='9c2a7370a788ea175e37f7958f164991c9eae612f6c965dd85d1b5392eef6ac2':
        raise ValueError('wrong reference')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    def rpc(name,*params):
        payload=json.dumps(dict(jsonrpc='2.0',id=1,method=name,params=params)).encode()
        req=Request('http://127.0.0.1'+f':{port}',payload,{'Content-Type':'application/json'})
        with urlopen(req,timeout=10) as f:
            return json.load(f)['result']
    def mined(h):
        for _ in range(100):
            receipt=rpc('eth_getTransactionReceipt',h)
            if receipt is not None: return receipt
            sleep(.03)
        raise ValueError('transaction pending')
    p=Popen([binary,'--host','127.0.0.1','--port',str(port),'--accounts','0','--silent','--hardfork','prague','--chain-id',str(cid)])
    try:
        for _ in range(100):
            try:
                if rpc('eth_chainId')==hex(cid): break
            except OSError: sleep(.05)
        else: raise ValueError('reference unavailable')
        beneficiary='0x'+('99' if args.mode=='nonzero-beneficiary' else '00')*20
        rpc('anvil_setCoinbase',beneficiary)
        rpc('anvil_setBalance',account,hex(10**18))
        rpc('anvil_impersonateAccount',account)
        results=[]
        for i,row in enumerate(report['records']):
            gas=6_500_000
            if i in (5,6):
                raw=bytes.fromhex(row['data'])
                intrinsic=21_000+sum(16 if b else 4 for b in raw)
                gas=row['reserved']+(25_000 if args.mode=='initial' else intrinsic)
            req={'from':account,'data':'0x'+row['data'],'gas':hex(gas)}
            if row['target']: req['to']='0x'+row['target']
            h=rpc('eth_sendTransaction',req)
            receipt=mined(h)
            if rpc('eth_getBlockByNumber',receipt['blockNumber'],False)['miner'].lower()!=beneficiary:
                raise ValueError('beneficiary')
            if (receipt['status']=='0x1')!=(row['status']=='success'): raise ValueError(row['name']+' status')
            logs=[dict(address=x['address'][2:],topics=[t[2:] for t in x['topics']],data=x['data'][2:]) for x in receipt['logs']]
            if logs!=row['logs']: raise ValueError(row['name']+' logs')
            if not row['target']:
                if receipt['contractAddress']!='0x'+row['address']: raise ValueError('different address')
                if rpc('eth_getCode',receipt['contractAddress'],'latest')!='0x'+row['runtime']: raise ValueError('runtime')
            entry = dict(name=row['name'],hash=h,native=row['id'],status=receipt['status'],
                         nativeFee=row['fee'],executionGas=row['gas'],totalGas=int(receipt['gasUsed'],16))
            if i in (5,6):
                if i==6 and (row['data']!=report['records'][5]['data'] or row['target']!=report['records'][5]['target']):
                    raise ValueError('direct call changed')
                entry['intrinsicGas']=intrinsic
                entry['totalBudget']=gas
                delta=entry['totalGas']-entry['intrinsicGas']-row['gas']
                entry['referenceMinusNativeExecutionGas']=delta
                expected=0 if i==6 else {'matched':-2500,'nonzero-beneficiary':0,'initial':650}[args.mode]
                if delta!=expected:
                    raise ValueError('execution gas changed')
            results.append(entry)
        def read(i,sig,args=''):
            data='0x'+keccak(sig.encode()).hex()[:8]+args
            return rpc('eth_call',{'from':account,'to':'0x'+report['records'][i]['address'],'data':data},'latest')
        token=max(range(2),key=lambda x:report['records'][x]['address'])
        pair=read(2,'allPairs(uint256)','0'*64)[-40:]
        if pair!=report['pair'] or pair!=report['records'][9]['address']:
            raise ValueError('CREATE2 address')
        if rpc('eth_getCode','0x'+pair,'latest')!='0x'+report['records'][3]['runtime']:
            raise ValueError('pair runtime')
        if int(read(9,'balanceOf(address)',account[2:].zfill(64)),16)!=9000:
            raise ValueError('LP ownership')
        if read(9,'getReserves()')[2:130]!=f'{11000:064x}{9094:064x}':
            raise ValueError('reserves')
        if int(read(token,'balanceOf(address)',report['recipient'][2:].zfill(64)),16)!=906:
            raise ValueError('balance')
        if int(read(2,'allPairsLength()'),16)!=1:
            raise ValueError('factory state')
        print(json.dumps(dict(reference='Anvil 1.3.1 Prague',mode=args.mode,beneficiary=beneficiary,cases=results,
                         reserves=[11000,9094],recipient=906,pair=pair,liquidity=9000),indent=2))
    finally:
        p.terminate()
        p.wait()
