"""Use actual cold proofs, including expired checkpoints and the offline progression."""
import json,unittest
import test_report
from test_report import read,root
from continuity import read_raw,inspect
from pathlib import Path

class Continuity(test_report.Report):
    def test_expiration_and_return(self):
        folder=self.raw/'overlap'
        data=read_raw(folder,self.m['root'])
        old=read_raw(folder,read(root/'phone2/identical.json')[2]['root'])
        earlier=inspect(old,self.a)
        end=data['checkpoints'][-1]['statement']['valid_until']
        within=inspect(data,self.a,prior=earlier['anchor'],now=end-1)
        after=inspect(data,self.a,prior=earlier['anchor'],now=end)
        self.assertEqual(within['freshness'],'within signed validity interval')
        self.assertEqual(within['anchor'],after['anchor'])
        self.assertEqual(after['freshness'],'expired')
        self.assertEqual(after['compute'],'absent')
        self.assertEqual(after['action'],'read only')
        with self.assertRaises(ValueError):inspect(old,self.a,prior=after['anchor'])
        with self.assertRaises(ValueError):inspect(data,self.a,prior={**earlier['anchor'],'block_id':'wrong'})
        with self.assertRaises(ValueError):inspect(read_raw(self.raw/'prior',read(root/'verified.json')['root']),read(root/'bootstrap.json'),prior=after['anchor'])
    def test_stages_offline(self):
        data=read(self.raw/'offline/eleven.json')['history']
        ref=read(root/'candidate/control.json')
        trusted=dict(chain=ref['chain'],pin=ref['pin'],head=ref['checkpoint1'],height=1,tip=data['checkpoints'][0]['statement']['block_id'])
        last=None
        for k,stage,activated,held in ((1,'staged',[],0),(5,'active',['compute'],40),
                                       (6,'active',['compute','commerce'],40),(11,'active',['compute','commerce'],0)):
            view=inspect({**data,'seals':data['seals'][:k],'checkpoints':data['checkpoints'][:k]},trusted,prior=last)
            self.assertEqual((view['compute'],view['activated'],view['outstanding_escrow']),(stage,activated,held))
            last=view['anchor']
if __name__=='__main__':unittest.main(verbosity=2)
