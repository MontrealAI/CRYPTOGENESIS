"""Read local fixture files only: never open a gateway or invoke a provider."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from payment_h4_mac_probe_cli import attempt,read_private

class TestPrivateMacCli(TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home=Path(self.tmp.name).resolve()
        self.args=SimpleNamespace(placement=self.add("placement",b"p"),
            readback=self.add("readback",b"r"),challenge=self.add("probe",b"a"*64+b"\n"),
            acknowledgement=self.add("ack",b"ready"),placement_pin="b"*64,readback_pin="c"*64,
            readback_earliest=123)
    def add(self,name,contents):
        dst=self.home/name
        dst.write_bytes(contents)
        dst.chmod(0o600)
        return dst
    @patch("payment_h4_mac_probe_cli.time.time",return_value=124)
    @patch("payment_h4_mac_probe_cli.check_mac_route")
    def test_only_redacted_verdict(self,check,clock):
        check.return_value={"qualified":True,"stage":"passed"}
        out=attempt(self.args)
        self.assertEqual(out["result"],check.return_value)
        check.assert_called_once_with(b"p","b"*64,b"r","c"*64,"a"*64,b"ready",123,124)
        self.assertNotIn("a"*64,str(out))
        self.assertNotIn(str(self.home),str(out))
    @patch("payment_h4_mac_probe_cli.check_mac_route")
    def test_unsafe_file_permissions_symlink_cap_or_alias_are_refused(self,check):
        p=self.args.challenge
        p.chmod(0o644)
        with self.assertRaises(ValueError):attempt(self.args)
        p.chmod(0o600)
        alias=self.home/"alias"
        alias.symlink_to(p)
        with self.assertRaises(ValueError):read_private(alias,128)
        alias.unlink()
        os.link(p,alias)
        with self.assertRaises(ValueError):read_private(p,128)
        alias.unlink()
        with self.assertRaises(ValueError):read_private(p,32)
        self.home.chmod(0o755)
        with self.assertRaises(ValueError):read_private(p,128)
        self.home.chmod(0o700)
        check.assert_not_called()
