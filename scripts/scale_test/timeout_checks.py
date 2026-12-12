"""Keyless negative and roster-size controls on an adverse installed fixture."""
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from time import sleep
from types import SimpleNamespace as NS
from unittest.mock import patch
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import timeout_evidence as t


class Controls(unittest.TestCase):
    def test_partial(self):
        self.assertEqual(t.phase(dict(manifest_present=False),12,"tip",False),"no-target-manifest-observed")
        self.assertEqual(t.phase(dict(manifest_present=True),12,"tip",True),"manifest-before-durable-commit")
        self.assertEqual(t.phase(dict(manifest_present=True),12,"tip",False),"manifest-before-report")
        self.assertEqual(t.phase(dict(durable_target="tip"),12,"tip",True),"durable-before-report")
        self.assertEqual(t.phase(dict(height=12,tip="old"),12,"tip",True),"different-reported-tip")
        self.assertEqual(t.phase(dict(durable_target="old"),12,"tip",True),"different-durable-tip")

    def test_deadline(self):
        with self.assertRaises(t.Expired),t.limit(.02):
            sleep(1)
        with t.limit(.1):
            pass

    def test_rethrow(self):
        class Peer:
            def collect(self,item,label):
                self.wait(None,label)
            def wait(self,predicate,reason):
                raise ValueError("original")
        with patch.object(t,"diagnose",side_effect=OSError),t.capture(NS(Peers=Peer)):
            with self.assertRaisesRegex(ValueError,"original"):
                Peer().collect({},"rotate")

    def test_growth(self):
        for n in [250,256,512,1024,2048,4096]:
            with TemporaryDirectory() as tmp:
                roles = sorted(f"seat-{i}" for i in range(n))
                rows = {role:dict(manifest_present=True,height=12,tip="x"*193,phase="reported",
                                  durable_head=[12,"x"*193]) for role in roles}
                out = dict(samples=rows,scope=dict(height=12),proposal="x"*193,outgoing=[],
                           motion_members=[],expected_roles=roles,incomplete=[])
                t.save_rows(Path(tmp),out)
                self.assertEqual(t.load_rows(Path(tmp),out),rows)
                with (Path(tmp)/"roles.jsonl").open("ab") as stream:
                    stream.write((Path(tmp)/"roles.jsonl").read_bytes().splitlines(keepends=True)[0])
                with self.assertRaises(ValueError):
                    t.load_rows(Path(tmp),out)

    def test_missing_and_wrong_seal(self):
        from qualification import committee_rotation_campaign as c
        parent = c.StandardNativeLedger(c.wallet.read_json(root/"genesis.json"))
        for h in range(1,12):
            record = c.proof_components.load(root/"seals"/f"{h:08}","seal",t.components.anchor(parent))
            parent = t.verify_certified(parent,record["seal"])
        scope = t.components.anchor(parent)
        body = c.wallet.read_json(root/"adverse/00000012/proposal.json")
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            peers = NS(chain=parent,plan=None,state=folder,transport=NS(endpoints={"seat-0":None}),
                       observer=NS(packet=lambda *_:None))
            out = dict(probes=[],certificate=None)
            t.probe(peers,scope,body,out,folder,"seat-0",True)
            self.assertEqual(out["probes"][0]["result"],"unavailable")
            peers.observer.packet = lambda *_:record
            t.probe(peers,scope,body,out,folder,"seat-0",True)
            self.assertIsNone(out["certificate"])
            local = folder/"seat-0/seals/00000012"
            shutil.copytree(root/"adverse/00000012/observed",local)
            t.probe(peers,scope,body,out,folder,"seat-0",False)
            self.assertEqual(out["certificate"]["tip"],t.ledger.block_id(body))

    def test_changed_vote_and_role(self):
        self.assertEqual(t.replay(root,12)["status"],"HOLD")
        with TemporaryDirectory() as tmp:
            trial = Path(tmp)/"trial"
            shutil.copytree(root,trial)
            folder = trial/"adverse"/"00000012"
            vote = next((folder/"votes").glob("*.json"))
            original = vote.read_bytes()
            edited = json.loads(original)
            edited["signatures"].popitem()
            vote.write_bytes(t.codec.canonical(edited))
            with self.assertRaises(ValueError):
                t.replay(trial,12)
            vote.write_bytes(original)
            path = folder/"roles.jsonl"
            path.write_bytes(path.read_bytes().splitlines(keepends=True)[0])
            with self.assertRaises(ValueError):
                t.replay(trial,12)


if __name__ == "__main__":
    root = Path(sys.argv.pop(1))
    unittest.main()
