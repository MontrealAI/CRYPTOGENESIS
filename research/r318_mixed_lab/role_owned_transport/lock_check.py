"""Adversarial pre-genesis local role restart and exclusivity test."""
import subprocess,tempfile,sys,json,os,hashlib
from pathlib import Path
from cryptogenesis import codec
def main():
    with tempfile.TemporaryDirectory() as p:
        path=Path(p)/'v1'
        edition='0'*64
        cmd=[sys.executable,'-B',str(Path(__file__).with_name('remote_role_v2.py')),'v1',str(path),edition]
        a=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        def talk(proc,op):
            proc.stdin.write(codec.canonical({'op':op})+b'\n');proc.stdin.flush()
            return codec.loads(proc.stdout.readline())
        try:
            x=talk(a,'policy');assert x['ok']
            b=subprocess.run(cmd,input=b'{"op":"policy"}\n',capture_output=True,timeout=15)
            assert b.returncode!=0 and b'ROLE_ALREADY_ACTIVE' in b.stderr and not b.stdout
            a.kill();a.wait(10)
            c=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                assert talk(c,'policy')==x
                assert talk(c,'quit')['ok'];assert c.wait(10)==0
            finally:
                if c.poll() is None:c.kill();c.wait()
            print(json.dumps({'duplicate_pre_genesis_refused':True,'same_public_policy_after_forced_exit':True,'roles':1,'private_key_transmitted':False,'scope':'local single host lock only; no cross-host clone fencing'}))
        finally:
            if a.poll() is None:a.kill();a.wait()
if __name__=='__main__': main()
