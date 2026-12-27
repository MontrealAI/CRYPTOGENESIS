"""Synthetic publication boundary only. No live provider or signing."""
import unittest,tempfile
from unittest.mock import patch
from pathlib import Path
import fresh_h45_publication as pub
from fresh_h45_publication import encode,parse,fingerprint,install


def fixture(h,prev):
    floor=dict(height=3,chain='test',tip='3')
    latest=dict(floor,height=h,tip=str(h))
    obj=b'test object'
    cid='b'+pub.b32encode(bytes.fromhex('01551220')+pub.sha256(obj).digest()).decode().lower().rstrip('=')
    pins=dict(fresh=True,height=h,readerPins=dict(height=1,chain='test'),walletFloor=floor,
              latest=latest,witnessIssuedAt=1,witnessValidUntil=70)
    entry=dict(height=h,chain='test',tip=str(h),cid=cid,ids=['a'*64])
    data={'objects/'+cid:obj,'pins.json':encode(pins),'feed.json':encode(dict(entries=[entry]))}
    manifest=''.join(f'{fingerprint(v)}  {k}\n' for k,v in sorted(data.items())).encode()
    m=dict(height=h,previous=prev,stop=80,snapshot=fingerprint(manifest),run='d'*64,
           readerPins=pins['readerPins'],walletFloor=floor,tip=str(h),parent=str(h-1),
           id=None if h==3 else ('b' if h==4 else 'a')*64,tx=None if h==3 else 'a'*64)
    return m,manifest,data


class Test(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name).resolve()/('d'*64)
        self.status=self.root/'mailbox/status'
        self.status.mkdir(parents=True)
        (self.root/'proofs/snapshots').mkdir(parents=True)
        self.pointer=self.root/'proofs/current.json'
        # Non-root CI tests only the content and ordering checks.
        mock=patch.object(pub,'protected')
        mock.start()
        self.addCleanup(mock.stop)
        first=fixture(3,None)
        install(self.root,*first,clock=lambda:10)
        self.prev=first[0]['snapshot']

    def test_promote(self):
        for height in (4,5):
            packet=fixture(height,self.prev)
            install(self.root,*packet,clock=lambda:10)
            self.prev=packet[0]['snapshot']
            self.assertEqual(parse(self.pointer.read_bytes()),dict(snapshot=self.prev))
            self.assertEqual(parse((self.status/(packet[0]['id']+'.json')).read_bytes())['status'],'Finalized')
            with self.assertRaises(ValueError):install(self.root,*packet,clock=lambda:10)

    def test_reject(self):
        for case in ('bytes','parent','expired','membership'):
            m,manifest,data=fixture(4,self.prev)
            if case=='bytes':data['feed.json']+=b' '
            if case=='parent':m['parent']='other'
            if case=='membership':m['tx']='f'*64
            with self.assertRaises(ValueError):
                install(self.root,m,manifest,data,clock=lambda:70 if case=='expired' else 10)
            self.assertEqual(parse(self.pointer.read_bytes())['snapshot'],self.prev)
            self.assertFalse(list(self.status.iterdir()))

    def test_interrupted(self):
        with patch.object(pub.os,'link',side_effect=OSError),self.assertRaises(OSError):
            install(self.root,*fixture(4,self.prev),clock=lambda:10)
        self.assertFalse(list(self.status.iterdir()))
        with self.assertRaises(ValueError):install(self.root,*fixture(4,self.prev),clock=lambda:10)

    def test_frames(self):
        self.frames(False)

    def test_reserved_frames(self):
        import os
        if not os.geteuid():self.skipTest('requires unprivileged mailbox owner')
        self.frames(True)

    def frames(self,resuming):
        import socket,concurrent.futures
        from fresh_h45_link import Stream
        from types import SimpleNamespace
        a,b=socket.socketpair()
        window=SimpleNamespace(stop=80,left=lambda:3)
        client,guest=Stream(a,window),Stream(b,window)
        self.addCleanup(client.close)
        (self.root/'proofs/current.json').unlink()
        (self.root/'proofs/snapshots'/self.prev).rename(self.root/'first')
        with patch.object(pub,'install',side_effect=lambda *args:install(*args,clock=lambda:10)),concurrent.futures.ThreadPoolExecutor(1) as pool:
            task=pool.submit(pub.receive,guest,self.root)
            prev=None
            for h in (3,4,5):
                m,manifest,data=fixture(h,prev)
                raw=encode(m)
                client.write(raw)
                client.write(manifest)
                for n in pub.index(manifest,m['snapshot']):client.write(data[n])
                token=client.read(64)
                self.assertEqual(token,fingerprint(raw).encode())
                if h<5:
                    name='grant-request.json' if h==3 else 'payment.wire.json'
                    if resuming and h==3:
                        box=self.root/'mailbox'
                        box.chmod(0o700)
                        req=dict(body={},proof={})
                        saved=encode(dict(req,id=fingerprint(encode(req))))+bytes([10])
                        edge=pub.SettlementEdge.__new__(pub.SettlementEdge)
                        edge.page=window
                        edge.phase=name
                        edge.pub=SimpleNamespace(stream=client,token=token)
                        edge.reserved_raw=saved
                        self.assertEqual(edge.read_once(name,80),saved)
                        self.assertEqual(edge.phase,4)
                        self.assertRaises(ValueError,pub.restore_request,box,saved)
                        self.assertEqual((box/name).read_bytes(),saved)
                        prev=m['snapshot']
                        continue
                    (self.root/'mailbox'/name).write_bytes(name.encode())
                    client.write(token)
                    self.assertEqual(client.read(),name.encode())
                prev=m['snapshot']
            task.result(timeout=3)
