import tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from fresh_h45_records import prepare,GENESIS,digest,fingerprint
from fresh_h45_launch import start,checked
import test_fresh_h45_live_plan as fixture

class Records(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name).resolve()
        f=fixture.Plan()
        f.setUp()
        live=f.kw
        gate=live['cfg']['gateway']
        live['snapshot']['hosts'][gate]['private']='10.0.0.1'
        folder={k:str(root) for k in 'source inputs index_path wal_path archive_path guest templates claims'.split()}
        recipe=dict(walletFloor={},readerPins={},genesisSha256=GENESIS,sponsorTTLBlocks=1,
                    room='1'*64,recipient='alice')
        inputs=dict(archive=dict(prior=dict(readerPins={})),expected=live.pop('expected'),
                    expected_pin=live['expected_pin'],funded=dict(live.pop('funded'),grant_account='original'))
        cfg=dict(instance=gate)
        self.kw=dict(folder=root,inputs=inputs,floor={},live=live,mac_proof=dict(verdict_pin='a'*64),
            readback=dict(public_ipv4='1.1.1.1',origin='https://1.1.1.1',build=fingerprint(b'fixture')),
            challenge='3'*64,earliest=900,room=recipe['room'],paths=folder,gateway_cfg=cfg,
            gateway_pin=digest(cfg),access='4'*64,source_pins={},guest_pin='5'*64,
            independent_build=fingerprint(b'fixture'),independent_recipe=digest(recipe),independent_mac='a'*64)

    @patch('fresh_h45_live_plan.sponsor',return_value={})
    @patch('fresh_h45_records.Page',return_value=SimpleNamespace(raw=b'fixture'))
    @patch('fresh_h45_records.bind',return_value=dict(plan={}))
    def test_roles(self,*_):
        records,_,_=prepare(**self.kw)
        a,b=[checked(*r) for r in records]
        self.assertNotIn('claims',a)
        self.assertNotIn('access',a)
        self.assertNotEqual(a['output'],b['output'])
        with patch('fresh_h45_launch.run') as run:
            start(None,None,None,*records)
            self.assertEqual(run.call_args.kwargs['closeout'],b['closeout'])
    @patch('fresh_h45_live_plan.sponsor',return_value={})
    def test_wrong_mac(self,_):
        self.kw['independent_mac']='b'*64
        self.assertRaises(ValueError,prepare,**self.kw)
        self.assertFalse(list(self.kw['folder'].iterdir()))
