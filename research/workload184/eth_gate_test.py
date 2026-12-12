"""Unit checks for the independent private EL/CL checkpoint reader."""
import unittest
from unittest.mock import patch
import eth_gate as gate


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.sync = dict(is_syncing=False,is_optimistic=False,el_offline=False,head_slot='128')
        self.final = dict(epoch='2',root='0x'+'12'*32)
        self.checkpoints = dict(execution_optimistic=False,data=dict(finalized=self.final))
        h, s, r = ('0x'+v*32 for v in ('22','33','44'))
        payload = dict(block_number='64',block_hash=h,state_root=s,receipts_root=r)
        self.block = dict(execution_optimistic=False,finalized=True,version='fulu',
                          data=dict(message=dict(slot='64',body=dict(execution_payload=payload))))
        self.execution = dict(hash=h,stateRoot=s,receiptsRoot=r,number='0x40')
        self.canonical = self.execution.copy()
        self.head = dict(number='0x80',timestamp='0x100')
        self.cl = {'v1/node/syncing':dict(data=self.sync),
                   'v1/beacon/states/head/finality_checkpoints':self.checkpoints,
                   'v2/beacon/blocks/'+self.final['root']:self.block}
        self.el = {'finalized':self.execution,'0x40':self.canonical,'latest':self.head}

    def read(self):
        def read_el(method, tag, full):
            self.assertEqual(method, 'eth_getBlockByNumber')
            self.assertIs(full,False)
            return self.el[tag]
        with patch.object(gate,'el',read_el), patch.object(gate,'cl',self.cl.__getitem__), \
                patch.object(gate.time,'time',return_value=256):
            return gate.checkpoint()

    def test_aligned(self):
        self.assertEqual(self.read()['height'],64)

    def test_zero_finality(self):
        self.final['epoch']='0'
        self.assertRaises(gate.Pending,self.read)

    def test_stale(self):
        self.head['timestamp']='0x80'
        self.assertRaises(gate.Pending,self.read)

    def test_optimistic(self):
        self.block['execution_optimistic']=True
        self.assertRaises(ValueError,self.read)

    def test_wrong_canonical_hash(self):
        self.canonical['hash']='0x'+'aa'*32
        self.assertRaises(ValueError,self.read)

    def test_unfinalized(self):
        self.block['finalized']=False
        self.assertRaises(ValueError,self.read)

    def test_bad_root(self):
        self.execution['stateRoot']='0x'+'aa'*32
        self.assertRaises(ValueError,self.read)

    def test_not_synced(self):
        self.sync['is_syncing']=True
        self.assertRaises(gate.Pending,self.read)

    def test_el_lag(self):
        self.el['finalized']=None
        self.assertRaises(gate.Pending,self.read)


if __name__ == '__main__':
    unittest.main()
