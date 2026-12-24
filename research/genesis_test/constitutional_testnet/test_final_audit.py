"""Regression tests for the retained evidence audit (no signing, no network)."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import audit_final_testnet as qa

HERE=Path(__file__).resolve().parent
FIXTURES=HERE if (HERE/"profile.json").is_file() else HERE.parent/"candidate"

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        for filename in qa.PINS:
            shutil.copyfile(FIXTURES/filename,self.root/filename)

    def tearDown(self):
        self.temp.cleanup()

    def test_exact_snapshot_integrity_but_never_release(self):
        report=qa.audit(self.root)
        self.assertEqual(report["snapshot_integrity"],"PASS")
        self.assertEqual(report["fixture_evidence"]["clause_coverage"],158)
        self.assertEqual(report["fixture_evidence"]["fully_accepted_clauses"],0)
        self.assertEqual(report["public_testnet"],"HOLD")
        self.assertEqual(report["financial_deployment"],"HOLD")
        self.assertIs(report["deployment_authorized"],False)
        self.assertTrue(all(g["status"]=="OPEN" for g in report["release_gates"]))

    def test_every_retained_receipt_tamper_rejected(self):
        for filename in qa.PINS:
            with self.subTest(filename=filename):
                p=self.root/filename
                original=p.read_bytes()
                try:
                    p.write_bytes(original+b" ")
                    with self.assertRaisesRegex(qa.AuditError,"digest mismatch"):
                        qa.audit(self.root)
                finally:
                    p.write_bytes(original)

    def test_missing_receipt_rejected(self):
        (self.root/"profile.json").unlink()
        with self.assertRaisesRegex(qa.AuditError,"missing"):
            qa.audit(self.root)

    def test_symbolic_link_rejected(self):
        p=self.root/"profile.json"; p.unlink()
        p.symlink_to(FIXTURES/"profile.json")
        with self.assertRaisesRegex(qa.AuditError,"unsafe"):
            qa.audit(self.root)

    def test_unexpected_authority_flags_rejected_even_in_semantic_review(self):
        baseline={name:qa.read_pinned(self.root,name) for name in qa.PINS}
        mutations=[
          ("profile.json","deployment_authorized",True),
          ("profile.json","supply_atoms","1000000000000000001"),
          ("qualification-receipt.json","financial_activation",True),
          ("qualification-receipt.json","test_founder_with_disposable_pin","PASS"),
          ("stack-fixture-receipt.json","public_launch",True),
          ("productive-fixture-receipt.json","verified_native_job_settlements",True),
          ("productive-fixture-receipt.json","external_revenue",1),
          ("stock-governance-fixture-receipt.json","fully_accepted_clauses",1),
          ("constitution-parity-register.json","accepted_full_clauses",158),
        ]
        for name,key,value in mutations:
            with self.subTest(name=name,key=key):
                r=copy.deepcopy(baseline)
                r[name][key]=value
                with self.assertRaises(qa.AuditError):
                    qa.check_receipts(r)

    def test_duplicate_clause_rejected(self):
        r={n:qa.read_pinned(self.root,n) for n in qa.PINS}
        clauses=r["constitution-parity-register.json"]["clauses"]
        clauses[1]=copy.deepcopy(clauses[0])
        with self.assertRaisesRegex(qa.AuditError,"unique clause"):
            qa.check_receipts(r)

    def test_duplicate_json_rejected_with_independently_pinned_bytes(self):
        import hashlib
        raw=b'{"financial_activation":false,"financial_activation":true}'
        (self.root/"profile.json").write_bytes(raw)
        with patch.dict(qa.PINS,{"profile.json":hashlib.sha256(raw).hexdigest()}):
            with self.assertRaisesRegex(qa.AuditError,"duplicate JSON"):
                qa.read_pinned(self.root,"profile.json")

    def test_extra_files_cannot_grant_authority(self):
        (self.root/"GO.json").write_text('{"deployment_authorized":true}')
        self.assertEqual(qa.audit(self.root)["public_testnet"],"HOLD")

    def test_require_ready_fails_closed_in_normal_and_optimized_python(self):
        for flags in ([],["-O"]):
            r=subprocess.run([sys.executable,*flags,str(HERE/"audit_final_testnet.py"),
              "--receipts",str(self.root),"--require-ready"],capture_output=True,text=True)
            self.assertEqual(r.returncode,3,r.stderr)
            self.assertEqual(json.loads(r.stdout)["public_testnet"],"HOLD")

    def test_dependency_graph_order_and_completeness(self):
        visited=set()
        for gate,(_,_,deps) in qa.GATES.items():
            self.assertTrue(set(deps).issubset(visited))
            visited.add(gate)
        self.assertEqual(set(qa.GATES["A10"][2]),visited-{"A10"})

    def test_repeat_output_byte_identical(self):
        cmd=[sys.executable,str(HERE/"audit_final_testnet.py"),"--receipts",str(self.root)]
        self.assertEqual(subprocess.check_output(cmd),subprocess.check_output(cmd))

if __name__=="__main__":
    unittest.main()
