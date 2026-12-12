"""Rejection cases for fresh TEST observations, native feeds and timing evidence."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from cryptogenesis.ledger import LedgerError
from scripts.scale_test import linked_firstuse_observe as journal
from scripts.scale_test import repeat_outcome, repeat_verify, repeat_witness


class NewEvidence(TestCase):
    def test_different_obligation_or_build_never_matches_an_observer(self):
        evidence = dict(role="user", root="a"*192, paid=1)
        token = "1"*64
        build, instructions = "2"*64, "3"*64
        ref = repeat_outcome.bind(evidence, build, instructions, "en")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            answers = ["d"]*7 + [ref["evidence_sha256"]]
            with patch("builtins.input", side_effect=answers), redirect_stdout(StringIO()):
                closed = journal.observe(root,token,"user","en",build,instructions,consent=True,first_use=True)
            good = repeat_outcome.bind(evidence,build,instructions,"en",root/token,closed)
            self.assertTrue(good["journal_checked"])
            self.assertFalse(good["human_acceptance"])
            for input_row in ((dict(evidence,paid=2),build,instructions,"en"),
                              (evidence,"4"*64,instructions,"en"),(evidence,build,"5"*64,"en"),
                              (evidence,build,instructions,"fr"),(dict(evidence,role="validator"),build,instructions,"en")):
                with self.assertRaises(LedgerError):
                    repeat_outcome.bind(*input_row,root/token,closed)

    def test_keyless_import_only(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("wallet.json", "../seals", "0-0.z", "2-1.z", "0-00001.z", "votes.db"):
                path = root/"case.zip"
                with ZipFile(path,"w") as archive:
                    archive.writestr(name,"{}")
                with self.assertRaises(LedgerError):
                    repeat_verify.unpack(path,root,histories=True)
            with self.assertRaises(LedgerError):
                repeat_witness.offline(path,root/"never.json")
            self.assertFalse((root/"never.json").exists())

    def test_measured_rows_bind_work_and_native_delivery(self):
        row = dict(slot=0, height=28, tip="tip", relay=dict(sha256="a"*64),
                   phase="job_settle", jobs=["one","two"])
        before = repeat_verify.trial.bind_rows([row])
        for k,v in (("slot",1),("height",29),("tip","b"),("relay",dict(sha256="b"*64)),
                    ("phase","job_accept"),("jobs",["one","other"])):
            self.assertNotEqual(before,repeat_verify.trial.bind_rows([{**row,k:v}]))
