"""No keys from a running room. Real loopback listener, closed projection, inert offers."""
from pathlib import Path
import json
import ssl
import subprocess as sp
import sys
import tempfile
import time
from urllib.request import build_opener, HTTPSHandler, ProxyHandler


def main(kit, app):
    here=Path(__file__).resolve().parent
    room=json.loads((here/'evidence/observations.json').read_bytes())['room']
    sys.path.insert(0,str(here.parent/'beacon'))
    import audit
    import lzma
    archive=here.parent/'beacon/evidence/h11.json.xz'
    assert audit.digest(archive)=='b76a2c72b78f316bb7a757aaaf0a5a5a21f2891833805738d070bb4f60e15974'
    doc=json.loads(lzma.decompress(archive.read_bytes()))
    with tempfile.TemporaryDirectory() as d:
        root=Path(d).resolve()
        for name in ('out','in','tls'):
            (root/name).mkdir()
        (root/'room').write_text(room)
        (root/'out/pins').write_bytes(audit.raw(doc['pins']))
        feed=root/'out/feed'
        feed.write_text(json.dumps(dict(closed=True,online=0,pending=None)))
        ca=root/'tls/test.pem'
        sp.run(['openssl','req','-x509','-newkey','rsa:3072','-nodes','-subj','/CN=localhost',
                '-addext','subjectAltName=DNS:localhost','-days','1','-keyout',root/'tls/test.key',
                '-out',ca],stderr=sp.DEVNULL,check=True)
        opener=build_opener(ProxyHandler({}),HTTPSHandler(context=ssl.create_default_context(cafile=ca)))
        cmd=[sys.executable,'-I','-B',here/'fence.py',kit,app,root,root,room]
        def start():
            p=sp.Popen(cmd,stdout=sp.DEVNULL)
            try:
                for _ in range(80):
                    assert p.poll() is None
                    try:
                        with opener.open('https://localhost:8765/current',timeout=1) as r:
                            assert json.load(r)['room']==room
                            return p
                    except OSError:
                        time.sleep(.1)
                raise TimeoutError('Closed loopback listener')
            except BaseException:
                if p.poll() is None:
                    p.terminate()
                p.wait(timeout=10)
                raise
        def reject(message):
            test=sp.run(cmd,capture_output=True,text=True,timeout=10)
            assert test.returncode==1 and test.stderr.strip()==message,test.stderr
        p=start()
        try:
            reject('Inbox already owned')
            print('PASS second allocator refused before binding')
            offer=root/'in/offer'
            offer.write_bytes(b'inert test item')
        finally:
            if p.poll() is None:
                p.kill()
            p.wait(timeout=10)
        reject('Reconcile original mailbox before restart')
        assert offer.read_bytes()==b'inert test item'
        print('PASS after abrupt process stop, unresolved item blocks restart and remains unchanged')
        # Remove only the inert sentinel in the isolated temporary directory.
        offer.unlink()
        original=feed.read_bytes()
        feed.write_text(json.dumps(dict(closed=True,online=0,pending='test')))
        reject('Reconcile original mailbox before restart')
        feed.write_bytes(original)
        print('PASS pending projection blocks restart with an empty inbox')
        p=start()
        p.terminate()
        assert p.wait(timeout=10)==0
        print('PASS same room, same inbox available after clean reconciliation, no signing or payments')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    main(*map(Path,sys.argv[1:]))
