"""Four disposable loopback TLS endpoints. No validator or ledger is opened."""
import ast
import hashlib
import io
import itertools
import socket
import sys
import tempfile
import threading
import unittest
from contextlib import ExitStack
from dataclasses import asdict, replace
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(sys.argv.pop(1)).resolve()
PATH = ROOT/'candidate'
if hashlib.sha256((PATH/'service.py').read_bytes()).hexdigest() != 'cd051da665979c78d3082a6af13cbdd4b6a0b4965adfb3b015931e9a18cc863e':
    raise RuntimeError('service pin')
sys.path[:0] = [str(PATH/'baseline'), str(Path(__file__).resolve().parent)]
from cryptogenesis.codec import canonical, loads, MAX_BYTES
from cryptogenesis.peer_tls import PeerClient
from qualification.peer_tls_fixture import lab_transport, OBSERVER, UNLISTED
import progress as p

# Only the shipped parser and its assertion helper. No service main or signing.
ledger = SimpleNamespace(MAX_BYTES=MAX_BYTES)
for filename, fn in [('guard.py', 'require'), ('service.py', 'request')]:
    tree = ast.parse((PATH/filename).read_bytes())
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == fn]
    exec(compile(tree, filename, 'exec'))
actor = SimpleNamespace(chain=SimpleNamespace(round_envelope_budget=p.LIMIT))
chain = '0'*96 + ':' + '1'*96
anchor = dict(chain_id=chain, height=1, parent='fixture', epoch=0, roster='fixture')
frame = dict(anchor=anchor, timeout=[], announcement=None, prevote=None, prior=None,
             decision=None, messages=[])
data = canonical(frame)


class Test(unittest.TestCase):
    def test_mesh(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            sockets = {}
            for seat in sorted(p.SEATS):
                sock = stack.enter_context(socket.socket())
                sock.bind(('127.0.0.1', 0))
                sockets[seat] = sock
            lab = lab_transport(Path(directory)/'fixture',
                                {k: s.getsockname() for k, s in sockets.items()})
            peers = {k: asdict(lab.endpoints[k]) for k in sockets}
            for entry in peers.values():
                del entry['alternate_pins']
            topo = Path(directory)/'topology.json'
            topo.write_bytes(canonical(dict(format='cryptogenesis.peer-topology.v1',
                                            chain_id=chain, peers=peers, observer_pins=[])))
            pin = hashlib.sha256(topo.read_bytes()).hexdigest()
            mesh = {}
            for seat, sock in sockets.items():
                creds = lab.credentials[seat]
                bridge = mesh[seat] = p.Progress(seat, topo, pin, chain, creds.ca,
                                               creds.certificate, creds.key)
                server = stack.enter_context(bridge.server(sock))
                worker = threading.Thread(target=server.serve_forever, args=(0.02,))
                worker.start()
                stack.callback(worker.join)
                stack.callback(server.shutdown)
                bridge.publish(data.decode(), anchor)
            for a, b in itertools.permutations(mesh, 2):
                line = mesh[a].poll(b, anchor)
                self.assertEqual(request(io.BytesIO(line), actor), ('poll', [[data.decode()]]))
            a, b = mesh['seat-a'], mesh['seat-b']
            for outsider in (OBSERVER, UNLISTED):
                self.assertIsNone(PeerClient(lab.credentials[outsider]).fetch(b.endpoint, p.PATH))
            self.assertIsNone(a.client.fetch(replace(b.endpoint, pin=a.endpoint.pin), p.PATH))
            self.assertIsNone(a.client.fetch(b.endpoint, '/measure'))
            with self.assertRaises(ValueError):
                a.poll('seat-b', dict(anchor, height=2))
            b.clear()
            self.assertIsNone(a.poll('seat-b', anchor))
            expanded = dict(frame, decision=['x'*250000]*12+[''])
            expanded['decision'][-1] = 'x'*(p.LIMIT-len(canonical(expanded, max_bytes=p.LIMIT)))
            full = canonical(expanded, max_bytes=p.LIMIT)
            self.assertEqual(len(full), p.LIMIT)
            b.publish(full.decode(), anchor)
            self.assertIsNone(a.client.fetch(b.endpoint, p.PATH))
            line = a.poll('seat-b', anchor)
            self.assertEqual(request(io.BytesIO(line), actor), ('poll', [[full.decode()]]))
            with self.assertRaises(ValueError):
                b.publish(full+b' ', anchor)
            with self.assertRaises(ValueError):
                b.publish(b'{"timeout":[],'+data[1:], anchor)

    def test_refuse(self):
        for bad in [['open', {}], ['admit', {}], ['accept', {}, []], ['restore'],
                    dict(frame, messages=[{}]*7), dict(frame, anchor=dict(anchor, height=2)),
                    dict(frame, op='poll')]:
            with self.assertRaises(ValueError):
                p.checked(bad, anchor)


if __name__ == '__main__':
    unittest.main()
