import unittest
from types import SimpleNamespace
from fresh_h45_desk import phase
from fresh_h45_phase_read import request_ids,encode,h
from pathlib import Path
import os,tempfile
from unittest.mock import patch

class Desk(unittest.TestCase):
    def test_before_and_after_opening(self):
        desk=SimpleNamespace(cursor=-1,observed={'https-3':'h3','https-4':'h4','grant':'g','payment':'p'})
        for index,value in [(-1,('preview',None,None)),(2,('locked',None,None)),
                (4,('registration','h3','g')),(7,('payment','h4','p'))]:
            desk.cursor=index
            self.assertEqual(phase(desk),value)
        for desk.cursor in [0,1,3,5,6,8,9,None]:
            self.assertRaises(ValueError,phase,desk)

    def test_consumed_slot(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder).resolve()
            box=root/'mailbox'
            box.mkdir(mode=0o700)
            if os.getuid()==0:os.chown(box,65534,65534)
            self.assertEqual(request_ids(root,'locked'),{})
            self.assertRaises(ValueError,request_ids,root,'registration')
            grant=box/'grant-request.json'
            data=dict(body={},proof={})
            tag=h(encode(data))
            grant.write_bytes(encode(dict(data,id=tag)))
            if os.getuid()==0:os.chown(grant,65534,65534)
            self.assertEqual(request_ids(root,'registration'),dict(grant=tag))
            self.assertRaises(ValueError,request_ids,root,'locked')
            self.assertRaises(ValueError,request_ids,root,'payment')
            pay=box/'payment.wire.json'
            pay.write_bytes(b'{}')
            if os.getuid()==0:os.chown(pay,65534,65534)
            self.assertEqual(request_ids(root,'payment'),dict(grant=tag,payment=h(b'{}')))
            grant.write_bytes(encode(dict(data,id='0'*64)))
            self.assertRaises(ValueError,request_ids,root,'payment')
