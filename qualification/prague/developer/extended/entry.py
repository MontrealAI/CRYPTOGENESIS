"""Simulate the unmodified v0.7 EntryPoint on disposable sparse Prague and Anvil."""
from hashlib import sha256
from tempfile import TemporaryDirectory
from pathlib import Path
from subprocess import Popen
from time import sleep
from urllib.request import Request, urlopen
import json,shutil,socket
from qualification.prague.developer.rpc import open_test, OWNER, intent, native_sdk, state_head

if __name__ == '__main__':
    art = json.loads((Path(__file__).parent/'node_modules/@account-abstraction/contracts/artifacts/EntryPoint.json').read_bytes())
    init = art['bytecode']
    size = len(bytes.fromhex(art['deployedBytecode'][2:]))
    with TemporaryDirectory() as temp:
        with open_test(Path(temp)/'chain','/lib/x86_64-linux-gnu/libcrypto.so.3',
                       {'calls':{},'deploy':[]},review_only=True) as (_,lab):
            chain=lab.history.ledger()
            opening=state_head(chain)
            message={'from':lab.account,'gas':hex(2000000),'nonce':'0x0','data':init}
            _,body=intent.prepare(chain,OWNER,message,chain_id=chain.chain_id,max_fee=2100000)
            result=native_sdk.simulate(chain,body)['execution']
            if result['evm']['outcome']!='reverted' or state_head(chain)!=opening or lab.used:
                raise ValueError('unexpected deployment result')
    binary=Path(shutil.which('anvil'))
    if sha256(binary.read_bytes()).hexdigest()!='9c2a7370a788ea175e37f7958f164991c9eae612f6c965dd85d1b5392eef6ac2':
        raise ValueError('wrong reference')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    def rpc(name,*params):
        payload=json.dumps(dict(jsonrpc='2.0',id=1,method=name,params=params)).encode()
        req=Request(f'http://127.0.0.1:{port}',payload,{'Content-Type':'application/json'})
        with urlopen(req,timeout=10) as f:
            return json.load(f)['result']
    def mined(h):
        for _ in range(100):
            receipt=rpc('eth_getTransactionReceipt',h)
            if receipt is not None: return receipt
            sleep(.03)
        raise ValueError('transaction pending')
    p=Popen([binary,'--host','127.0.0.1','--port',str(port),'--accounts','0','--silent','--hardfork','prague'])
    try:
        for _ in range(100):
            try:
                if rpc('eth_chainId')=='0x7a69': break
            except OSError: sleep(.05)
        else: raise ValueError('reference unavailable')
        rpc('anvil_setBalance',lab.account,hex(10**18))
        rpc('anvil_impersonateAccount',lab.account)
        h=rpc('eth_sendTransaction',{**message,'gas':hex(6000000)})
        r=mined(h)
        code=rpc('eth_getCode',r['contractAddress'],'latest')
        if r['status']!='0x1' or len(bytes.fromhex(code[2:]))!=size: raise ValueError('unexpected reference')
        print(json.dumps(dict(component='@account-abstraction/contracts 0.7.0 EntryPoint',
           init_sha256=sha256(bytes.fromhex(init[2:])).hexdigest(),runtime_bytes=size,deposit_gas=size*200,
           native_limit=2000000,native_simulation=result['evm'],reference_total_gas=int(r['gasUsed'],16),
           reference_status=r['status'],scope='disposable simulation and independent Anvil deployment'),indent=2))
    finally:
        p.terminate()
        p.wait()
