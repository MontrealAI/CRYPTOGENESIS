"""Isolation and fail-closed behavior for the offline TEST restart probe."""
from concurrent.futures import Future
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/scale_test"))
import concurrent_restart as exp


class Checks(TestCase):
    def setUp(self):
        self.backend = Mock(verification_calls=0, verification_cache_hits=0,
                            verification_backend_cpu_ns=0)
        self.backend.verify.return_value = False
        self.key = ("suite","pub","sig",b"message")
        self.task = Future()
        self.checks = exp.Replies(self.backend, {self.key:self.task})

    def test_binding(self):
        self.task.set_result((True,0,45))
        for i in range(4):
            changed = list(self.key)
            changed[i] = "x" if i<3 else b"x"
            self.assertFalse(self.checks.verify(*changed))
        self.assertTrue(self.checks.verify(*self.key))
        self.assertEqual(self.backend.verification_backend_cpu_ns,45)
        self.assertFalse(self.checks.verify(*self.key))

    def test_error(self):
        self.task.set_exception(RuntimeError("provider"))
        self.assertRaises(RuntimeError,self.checks.verify,*self.key)

    def test_refused(self):
        self.task.set_result((False,0,4))
        self.assertFalse(self.checks.verify(*self.key))

    def test_validated_route(self):
        pair = {"ml-dsa-65":"aa","slh-dsa-sha2-128f":"bb"}
        state = dict(validators={i:dict(keys=pair,threshold=2) for i in "abcd"},
                     retired_families=["elliptic-curve"])
        votes = {i:pair.copy() for i in "abc"}
        self.assertEqual(len(exp.inputs(state,votes,b"message")),6)
        self.assertFalse(exp.inputs(state,{**votes, "d":pair},b"message"))
        self.assertFalse(exp.inputs(state,{"a":pair,"b":pair},b"message"))
        votes["a"].pop("ml-dsa-65")
        self.assertFalse(exp.inputs(state,votes,b"message"))
        state["retired_families"].append("postquantum")
        self.assertFalse(exp.inputs(state,{i:pair for i in "abc"},b"message"))

    def test_restore(self):
        before = exp.StandardNativeLedger._quorum
        with self.assertRaises(RuntimeError):
            with exp.overlap(None,2,{}):
                self.assertIsNot(exp.StandardNativeLedger._quorum,before)
                raise RuntimeError()
        self.assertIs(exp.StandardNativeLedger._quorum,before)
