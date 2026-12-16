"""Local peer transport regression. Disposable mTLS only, no ledger keys or live enrollment."""
from contextlib import closing, redirect_stdout
from http.server import BaseHTTPRequestHandler
from io import StringIO
import os
from pathlib import Path
import shutil
import socket
import tempfile
import threading
from types import SimpleNamespace
from unittest.mock import patch

import control
from engine import Node, NoPeer, certificate_pin, connect, data, keyless, read, require, sha, wallet
from qualification.peer_tls_fixture import lab_transport, OBSERVER
from test_node import fail


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        h=int(self.path.split('/')[-1])
        self.server.heights.append(h)
        if self.server.mode=='offline':
            self.send_error(503)
            return
        raw=data(control.SAMPLE/f'seal-{h}.json') if self.server.mode=='valid' else b'{}'
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self,*args):
        pass


def exercise(root,server,second,tls):
    transport=root/'transport'
    transport.mkdir(mode=0o700)
    cred=tls.credentials[OBSERVER]
    for path,name in [(cred.ca,'ca.pem'),(cred.certificate,'observer.pem'),(cred.key,'observer-key.pem')]:
        shutil.copy(path,transport/name)
    feed=control.SAMPLE
    pins=read(feed/'pins.json')
    head=read(feed/'head.json')['statement']
    path=transport/'topology.json'
    wallet.write_json(path,dict(format='cryptogenesis.peer-topology.v1',chain_id=head['chain_id'],
        peers={key:dict(address=addr.address,port=addr.port,name=addr.name,pin=addr.pin)
               for key,addr in tls.endpoints.items()},
        observer_pins=[certificate_pin(cred.certificate)]))
    pair=[str(transport),sha(data(path))]
    a=SimpleNamespace(cmd='setup',source=feed,first=pins['first'],profile=pins['profile'],
                      head=pins['head'],peer=pair,file=root/'backup')
    home=root/'state'
    out=StringIO()
    # Historical checkpoint time only. OpenSSL checks the disposable CA at real time.
    with patch('time.time',return_value=head['issued_at']+1),patch.object(control,'HOME',home),\
            patch.object(control,'BASE',home/'verified.sqlite'):
        server.mode='conflict'
        second.mode='valid'
        fail('disagreeing peer on initial sync',lambda:control.install(a))
        require(not home.exists(),'published an unverified store')
        server.mode='valid'
        second.mode='offline'
        server.heights.clear()
        with redirect_stdout(out):
            control.install(a)
        require(server.heights==list(range(1,7)),'missing peer reads')
        with closing(connect(control.BASE)) as db:
            n=Node.load(db)
            a.floor=n.floor()
            require(n.identity.get('peer')==pair[1],'lost enrollment binding')
            fail('peer omitted on cold restart',lambda:n.sync(feed))
            server.mode='offline'
            second.mode='valid'
            alternate=control.transport(a,n)
            n.sync(feed,peers=alternate)
            require(alternate.health=={'seat-a':'no response','seat-b':'matched'},'fallback')
            print('PASS alternate outbound TLS peer after primary stopped serving')
            second.mode='offline'
            fail('unavailable peer',lambda:n.sync(feed,peers=control.transport(a,n)),(NoPeer,))
            server.mode='conflict'
            fail('conflict at retained tip',lambda:n.sync(feed,peers=control.transport(a,n)))
            require(Node.load(db).floor()==a.floor,'changed floor')
        with redirect_stdout(out):
            control.backup(a.file)
        a.sha256=sha(data(a.file,256*1024**2))
        target=root/'restored'
        with patch.object(control,'HOME',target),patch.object(control,'BASE',target/'verified.sqlite'):
            a.peer=None
            fail('omitted peer on restore',lambda:control.restore(a))
            a.peer=[pair[0],'0'*64]
            fail('changed topology on restore',lambda:control.restore(a))
            require(not target.exists(),'failed restore left state')
            a.peer=pair
            server.mode='offline'
            second.mode='valid'
            with redirect_stdout(out):
                control.restore(a)
            with closing(connect(control.BASE)) as db:
                n=Node.load(db)
                require(n.floor()==a.floor and n.receipt(pins['before'])==data(feed/'before.json'),'restore')
        print('PASS six mTLS peer reads, durable peer requirement, cold restore and original receipt')


if __name__=='__main__':
    keyless()
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp,socket.socket() as a,socket.socket() as b:
        a.bind(('127.0.0.1',0))
        b.bind(('127.0.0.1',0))
        tls=lab_transport(Path(tmp)/'tls',{'seat-a':a.getsockname()[1],'seat-b':b.getsockname()[1]})
        with tls.server('seat-a',a,Handler) as server,tls.server('seat-b',b,Handler) as second:
            threads=[]
            for peer in (server,second):
                peer.heights=[]
                thread=threading.Thread(target=peer.serve_forever,daemon=True)
                thread.start()
                threads.append(thread)
            try:
                exercise(Path(tmp),server,second,tls)
            finally:
                server.shutdown()
                second.shutdown()
                for thread in threads:
                    thread.join()
