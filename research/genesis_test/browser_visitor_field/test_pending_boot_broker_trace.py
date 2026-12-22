"""Host boot phase categories: fixture stderr contains fake sensitive data."""
import json,os,shlex,subprocess,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import cloudshell_host_bridge as bridge
import test_cloudshell_host_bridge as old

N="seat-a"
FAKE_SECRET=b"do-not-persist-fake-secret-arn-proof"
def setup():
    c=old.cfg()
    s=bridge.Scope(c,old.authority(c),clock=lambda:old.NOW)
    s.boot={N:(b"fixture-unused-archive","1"*64,"2"*64)}
    return s

def logs(tmp):
    sources=sorted(Path(tmp).glob("cloudshell-bootdiag-*.json"))
    results=[json.loads(x.read_bytes()) for x in sources]
    assert all(FAKE_SECRET not in p.read_bytes() and p.stat().st_mode&0o777==0o600 for p in sources)
    return results

class Case(unittest.TestCase):
    def test_exact_open_ssh_options_parse_locally_without_connection(self):
        s=setup()
        a=s.ssh(N,bridge.GUEST,85,True)
        a[-1]=bridge.boot_command(s,N,"1"*64,"2"*64,"3"*64)
        code=shlex.split(a[-1])[6]
        compile(code,"fixed-bootstrap","exec")
        self.assertIn('note("root-wrapper-enter")',code)
        x=subprocess.run(["/usr/bin/ssh","-G",*a],capture_output=True,timeout=4)
        self.assertEqual(x.returncode,0)
        self.assertIn(b"hostkeyalias community-00001-seat-a",x.stdout)
        self.assertIn(b"stricthostkeychecking true",x.stdout)
        self.assertIn(b"ec2-instance-connect open-tunnel",x.stdout)

    def test_refusals_diagnosed_without_raw_transport_bytes(self):
        cases=[
         ("host-key-refused",b"Host key verification failed."),
         ("ssh-auth-refused",b"Permission denied (publickey)."),
         ("ssh-option-refused",b"Bad configuration option: fixture"),
         ("ssh-proxy-refused",b"An error occurred (AccessDeniedException) when calling the OpenTunnel operation"),
         ("ssh-connection-refused",b"kex_exchange_identification: Connection closed by remote host"),
         ("sudo-required",b"sudo: a password is required"),
         ("bootstrap-refused",b"omega-boot-stage:root-wrapper-enter"),
         ("installer-preflight-refused",b"omega-boot-stage:installer-preflight-enter"),
         ("installer-stage-refused",b"omega-boot-stage:installer-stage-enter"),
         ("remote-cleanup-unconfirmed",b"omega-boot-stage:installer-stage-pass"),
         ("unclassified",b"omega-boot-stage:fake-operator-marker")]
        for reason,msg in cases:
            with self.subTest(reason=reason),tempfile.TemporaryDirectory() as d:
                s=setup()
                a=Mock()
                api=Mock(side_effect=subprocess.CalledProcessError(255,["omitted"],stderr=msg+b"\n"+FAKE_SECRET))
                with self.assertRaises(subprocess.CalledProcessError):
                    bridge.boot_on_fixed_seat(s,N,Path(d),{},run=api,authorize=a)
                data=logs(d)
                self.assertEqual([r["phase"] for r in data[:5]],
                                 ["claim-persisted","eic-enter","eic-pass","fixed-command-built","ssh-enter"])
                self.assertEqual(data[-1]["phase"],"ssh-exit-nonzero")
                self.assertEqual(data[-1]["reason"],reason)
                self.assertEqual(data[-1]["exit_code"],255)
                self.assertTrue(all(set(x)=={"run","plan_sha","seat","sequence","phase","exit_code","reason"} for x in data))
                a.assert_called_once();api.assert_called_once()
                with self.assertRaises(FileExistsError):
                    bridge.boot_on_fixed_seat(s,N,Path(d),{},run=api,authorize=a)
                a.assert_called_once()

    def test_eic_failure_never_invokes_ssh(self):
        for exc,phase in ((bridge.BootRefused("eic-response-invalid"),"eic-response-invalid"),
                          (subprocess.CalledProcessError(2,["fixture"],stderr=FAKE_SECRET),"eic-exit-nonzero"),
                          (subprocess.TimeoutExpired(["fixture"],1,stderr=FAKE_SECRET),"eic-timeout")):
            with self.subTest(phase=phase),tempfile.TemporaryDirectory() as d:
                wire=Mock()
                with self.assertRaises(type(exc)):
                    bridge.boot_on_fixed_seat(setup(),N,Path(d),{},authorize=Mock(side_effect=exc),run=wire)
                self.assertEqual(logs(d)[-1]["phase"],phase)
                wire.assert_not_called()

    def test_valid_markers_do_not_bypass_exact_legacy_receipts(self):
        with tempfile.TemporaryDirectory() as d:
            wire=Mock(return_value=SimpleNamespace(stdout=b"{}",stderr=b"omega-boot-stage:installer-stage-pass\n"+FAKE_SECRET))
            with self.assertRaises(bridge.Hold):
                bridge.boot_on_fixed_seat(setup(),N,Path(d),{},authorize=Mock(),run=wire)
            self.assertEqual([x["phase"] for x in logs(d)[-3:]],["installer-stage-pass","ssh-pass","ssh-receipt-refused"])

if __name__=="__main__":unittest.main(verbosity=2)
