"""Read the original 1,953-block replay with pinned EVP instead of forking one CLI process per component."""
import verify_millennium_prefix as v,sys,json
from cryptogenesis.crypto import OpenSSLCrypto
from base64 import b64decode,b64encode
from pathlib import Path
from verify_native_round import SUITES,need
evp=OpenSSLCrypto()
def bundle(policy,bundle,msg,d):
    need(set(policy['keys'])==set(bundle)==SUITES and policy['threshold']==2,'suite mismatch')
    for suite,sig in bundle.items():
        key=policy['keys'][suite]
        need(evp.verify(suite,key,sig,msg),'original signature')
        raw=b64decode(sig,validate=True)
        mod=b64encode(bytes([raw[0]^1])+raw[1:]).decode('ascii')
        need(not evp.verify(suite,key,mod,msg),'altered signature')
    return 2
v.verify_bundle=bundle
root=Path(sys.argv[1])
result=v.verify(root,1000)
prior=json.loads(Path(sys.argv[2]).read_text())
need({k:prior[k] for k in result}==result,'millennium mismatch')
print(json.dumps(result,indent=2))
