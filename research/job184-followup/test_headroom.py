"""Offline refusal cases for the resource supplement. No capacity or stage credit."""
from pathlib import Path
import sys
import unittest
from copy import deepcopy

sys.path.insert(0,str(Path(__file__).resolve().parent))
import headroom as h


class TestCapacity(unittest.TestCase):
    def setUp(self):
        self.groups = [dict(id=i,throttled_usec=2,**{'pids.max':str(80+i),
            'pids.current':str(72+2*i),'cpu.max':'200000 100000'}) for i in range(2)]
        self.a=dict(levels=self.groups,ns=4,affinity=[1,2],ticks={'cpu0':[0]*8,
            'cpu1':[0]*8,'cpu2':[0]*8},cgroup_v2_visible=True,free_inodes=32,fd_soft=256,
            workspace_bytes=200,pss_kib=32,cpu_millicores=2000)
        self.b=deepcopy(self.a)
        self.b.update(ns=10,workspace_bytes=190,ticks={'cpu0':[600]*8,
            'cpu1':[2,0,0,6,0,0,0,0],'cpu2':[0,0,0,8,0,0,0,0]})
        self.devices={'one':dict(free=110,reserve=20),'two':dict(free=95,reserve=15)}
        self.items=[dict(device='one',allocation='a'+str(i),kind=k,bytes=8,first=0,last=2)
                    for i,k in enumerate(sorted(h.CLASSES))]
        self.items.extend([dict(device='one',allocation='dup',kind='retained_archive',bytes=90,
                                first=2,last=3),dict(device='two',allocation='dl',kind='download',
                                bytes=80,first=0,last=4)])

    def test_selected_only(self):
        self.b['levels'][1]['throttled_usec']=6
        x=h.headroom(self.a,self.b)
        self.assertFalse(x['dispatch'])
        self.assertEqual(x['spare_tasks'],7)
        self.assertEqual(x['nonidle_fraction'],.125)
        self.assertEqual(x['low_readings']['workspace_bytes'],190)
        self.assertEqual(x['throttled_usec_by_level'],[[0,0],[1,4]])
        self.assertTrue(x['warnings'])

    def test_drift(self):
        self.b['levels'][1]['cpu.max']='100000 100000'
        self.assertRaises(ValueError,h.headroom,self.a,self.b)
        self.b['levels']=self.groups
        self.b['affinity']=[0,1]
        self.assertRaises(ValueError,h.headroom,self.a,self.b)

    def test_missing(self):
        self.a['levels']=self.b['levels']=[]
        self.assertTrue(h.headroom(self.a,self.b)['warnings'])
        self.b['ticks'].pop('cpu2')
        self.assertRaises(ValueError,h.headroom,self.a,self.b)

    def test_boundaries(self):
        r=h.storage(self.devices,self.items)
        self.assertFalse(r['shortfall'])
        self.assertFalse(r['dispatch'])
        self.assertEqual(r['devices']['one']['peak_bytes'],90)
        self.items[-2]['first']=1
        self.assertEqual(h.storage(self.devices,self.items)['devices']['one']['remaining'],-88)

    def test_storage(self):
        for items in ([x for x in self.items if x['kind']!='terminal'],self.items+[self.items[0]]):
            self.assertRaises(ValueError,h.storage,self.devices,items)
        self.items[0]['bytes']=0
        self.assertRaises(ValueError,h.storage,self.devices,self.items)
        self.items[0]['zero_reason']='fixture'
        self.items[-1]['bytes']+=1
        self.assertTrue(h.storage(self.devices,self.items)['shortfall'])
        self.items[-1]['bytes']=-1
        self.assertRaises(ValueError,h.storage,self.devices,self.items)


if __name__=='__main__':
    unittest.main()
