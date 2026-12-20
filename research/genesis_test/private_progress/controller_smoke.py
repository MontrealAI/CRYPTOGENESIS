"""Local TEST-only mTLS-to-stdio wiring: no approval, keys or ledger authority."""
from contextlib import ExitStack
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
import json, socket, subprocess, sys, tempfile, threading, unittest

ROOT = Path(sys.argv.pop(1)).resolve()
PIN = sys.argv.pop(1)
KIT = ROOT / 'candidate'
if sha256((KIT/'runtime.json').read_bytes()).hexdigest() != PIN:
    raise SystemExit('unexpected runtime manifest')
sys.path[:0] = [str(KIT/'baseline'), str(Path(__file__).resolve().parent)]
from cryptogenesis.codec import loads, canonical
from qualification.peer_tls_fixture import lab_transport
from progress import Progress, SEATS, LIMIT

def poll_args(data, active_anchor):
    if not data or not data.endswith(b'\n') or b'\n' in data[:-1]:
        raise ValueError('exactly one framed poll required')
    op, frame = loads(data[:-1], max_bytes=LIMIT+128)
    if op != 'poll' or canonical(frame['anchor']) != canonical(active_anchor):
        raise ValueError('wrong service command or active anchor')
    if data != canonical([op,frame], max_bytes=LIMIT+128)+b'\n':
        raise ValueError('noncanonical poll')
    return data

def execute(args, work, data=None, timeout=8):
    try:
        return subprocess.run(args,cwd=work,env={'HOME':str(work),'PATH':'/usr/bin:/bin'},
                              input=data,capture_output=True,timeout=timeout)
    except subprocess.TimeoutExpired as e:
        raise TimeoutError('stdio child timed out and was terminated') from e

class Smoke(unittest.TestCase):
    def test_transport_and_service_refuse_without_authority(self):
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            root = Path(tmp)
            chain = '0'*96+':'+'1'*96
            anchor=dict(chain_id=chain,height=1,parent='fixture',epoch=0,roster='fixture')
            frame=dict(anchor=anchor,timeout=[],announcement=None,prevote=None,prior=None,decision=None,messages=[])
            socks={}
            for s in sorted(SEATS):
                sock=socks[s]=stack.enter_context(socket.socket())
                sock.bind(('127.0.0.1',0))
            bundle=lab_transport(root/'transport-certs',{k:s.getsockname() for k,s in socks.items()})
            peers={k:asdict(bundle.endpoints[k]) for k in socks}
            for value in peers.values():
                del value['alternate_pins']
            topo=root/'topology.json'
            topo.write_bytes(canonical(dict(format='cryptogenesis.peer-topology.v1',
                 chain_id=chain,peers=peers,observer_pins=[])))
            bridges={}
            for name in ('seat-a','seat-b'):
                cred=bundle.credentials[name]
                bridges[name]=Progress(name,topo,sha256(topo.read_bytes()).hexdigest(),chain,
                                        cred.ca,cred.certificate,cred.key)
            server=stack.enter_context(bridges['seat-b'].server(socks['seat-b']))
            thread=threading.Thread(target=server.serve_forever,args=(.02,))
            thread.start()
            stack.callback(thread.join)
            stack.callback(server.shutdown)
            bridges['seat-b'].publish(canonical(frame).decode(),anchor)
            line=poll_args(bridges['seat-a'].poll('seat-b',anchor),anchor)
            self.assertEqual(line,canonical(['poll',frame])+b'\n')
            with self.assertRaises(ValueError): poll_args(line+line,anchor)
            with self.assertRaises(ValueError): poll_args(line,dict(anchor,height=2))
            with self.assertRaises(ValueError): poll_args(canonical(['open',frame])+b'\n',anchor)

            work=root/'native'
            work.mkdir(mode=0o700)
            run=[str(ROOT/'python/bin/python3.12'),'-ISB',str(KIT/'service.py'),PIN]
            disabled=execute([*run,'check','disabled'],work)
            self.assertEqual(disabled.returncode,0,disabled.stderr)
            self.assertIs(json.loads(disabled.stdout)['authority'],False)
            refused=execute([*run,'seat-a','1'*64],work,line)
            self.assertNotEqual(refused.returncode,0)
            self.assertIn(b'external authorization pin required',refused.stderr)
            self.assertFalse(refused.stdout)
            self.assertEqual(list(work.iterdir()),[])
            bridges['seat-b'].clear()
            self.assertIsNone(bridges['seat-a'].poll('seat-b',anchor))

    def test_subprocess_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(TimeoutError):
                execute([sys.executable,'-I','-c','import time; time.sleep(30)'],tmp,timeout=.1)
if __name__=='__main__':
    unittest.main()
