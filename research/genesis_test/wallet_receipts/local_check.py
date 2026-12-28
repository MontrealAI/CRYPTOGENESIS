"""Exercise a temporary installed wallet with no configured endpoint or user data."""
import base64, json, secrets, re, sys, subprocess, http.client
from pathlib import Path
from hashlib import sha256
from contextlib import contextmanager
from tempfile import TemporaryDirectory
from cryptogenesis import wallet_app
from cryptogenesis.wallet_sdk import Vault
from cryptogenesis.codec import canonical,loads

def check(ok, msg):
    if not ok: raise ValueError(msg)

@contextmanager
def managed(path, assets):
    proc=subprocess.Popen([sys.executable,"-IB","-m","cryptogenesis.wallet_app","--data-dir",str(path)], stdout=subprocess.PIPE, text=True)
    try:
        address=proc.stdout.readline().strip()
        match=re.fullmatch(r"http://127\.0\.0\.1:(\d+)/#([a-zA-Z0-9_-]{43})",address)
        check(match, 'wallet launch')
        def request(route, data=None, expect=200):
            conn=http.client.HTTPConnection('127.0.0.1',int(match[1]),timeout=45)
            try:
                if data is None: conn.request("GET",route)
                else: conn.request("POST","/api/"+route,canonical(data),{"Authorization":"Bearer "+match[2],"Content-Type":"application/json"})
                result=conn.getresponse()
                raw=result.read()
                check(result.status==expect, f"unexpected {result.status} for {route}")
                check(result.getheader("Cache-Control")=="no-store" and result.getheader("Content-Security-Policy")==wallet_app.CSP,"unexpected wallet headers")
                if data is not None: return loads(raw)
                filename=wallet_app.ASSETS[route][0]
                check(raw==(Path(wallet_app.__file__).parent/'wallet_web'/filename).read_bytes(),"asset differs")
                assets[filename]=sha256(raw).hexdigest()
            finally: conn.close()
        for route in wallet_app.ASSETS: request(route)
        state=request('overview',{'account':None})
        check(not state['verified'] and not state['gateway'] and not state['network']['configured'] and state['height'] is None,"unconfigured session")
        yield request
    finally:
        proc.terminate()
        proc.wait(timeout=10)

def test():
    check(sys.flags.isolated and sys.prefix!=sys.base_prefix and Path(wallet_app.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()),"use installed venv -IB")
    with TemporaryDirectory() as tmp:
        a,b=Path(tmp)/'one',Path(tmp)/'two'
        key=secrets.token_urlsafe(32)
        encode=lambda s: base64.b64encode(s.encode()).decode()
        name='temporary'
        assets={}
        with managed(a,assets) as app:
            app("create",{"name":name,"password":encode(key)})
            backup=app("backup",{"name":name})
            packed=canonical(backup).decode()
            check(key not in packed and encode(key) not in packed,"confidential material in export")
            original=Vault(a/'vault').check_backup(backup,key)
        with managed(b,assets) as app:
            data={"name":name,"backup":packed,"password":encode(key)}
            app("restore",{**data,"password":encode(secrets.token_urlsafe(32))},400)
            check(not app("overview",{'account':None})['vaults'],"failed recovery left a vault")
            app("restore",data)
            check(app("overview",{'account':None})['vaults']==[name],"restore")
            check(app("backup",{'name':name})==backup,"ciphertext")
        restored=Vault(b/'vault').check_backup(backup,key)
        check(restored==original and len(original)==2,"different public keys")
        print(json.dumps(dict(assets=assets,routes_served=len(assets),privileged_access=False,endpoint_configured=False,accounts_on_chain=0,processes=2,physical_devices=0,restored_same_public_keys=sorted(original),bad_password_refused=True,encrypted_backup_identical=True,scope="local HTTP and SDK, temporary TEST vaults only"),indent=2))

if __name__=='__main__':test()
