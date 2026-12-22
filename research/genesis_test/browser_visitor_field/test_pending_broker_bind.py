"""Smoke the real stdlib AF_UNIX broker CLI with a fixture-only executable."""
import array,json,os,socket,subprocess,sys,tempfile,time,unittest
from pathlib import Path
import cloudshell_host_bridge as b
import test_cloudshell_host_bridge as old

class Case(unittest.TestCase):
    def test_broker_cli_binds_and_serves_exact_read(self):
        with tempfile.TemporaryDirectory(prefix="eice-br-") as d:
            root=Path(d).resolve()
            c=old.cfg()
            known=root/"known";private=root/"identity";public=root/"identity.pub"
            for f,blob in ((known,b"synthetic known hosts\n"),(private,b"fixture-only\n"),(public,old.PUBLIC)):
                f.write_bytes(blob);f.chmod(0o600)
            aws=root/"aws"
            aws.write_bytes(b"#!/bin/sh\nprintf '%s\\n' '{\"fixture\": true}'\n")
            aws.chmod(0o700)
            c.update(host_identity=str(private),host_hosts=str(known),host_hosts_sha=b.h(known.read_bytes()),
                     host_public_key=str(public),host_aws=str(aws),host_aws_sha=b.h(aws.read_bytes()))
            scope=root/"config.json";raw=b.canonical(c);scope.write_bytes(raw);scope.chmod(0o600)
            loc=root/"control.sock"
            args=[sys.executable,"-ISB",str(Path(b.__file__).resolve()),"broker","--scope",str(scope),
                  "--scope-sha",b.h(raw),"--socket",str(loc),"--claims",str(root)]
            proc=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            rd,wr=os.pipe()
            null=os.open("/dev/null",os.O_RDWR)
            try:
                with socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as client:
                    client.settimeout(5)
                    limit=time.monotonic()+5
                    while True:
                        try:client.connect(os.fspath(loc));break
                        except (FileNotFoundError,ConnectionRefusedError):
                            if proc.poll() is not None:
                                self.fail("broker CLI failed: "+proc.communicate()[1].decode())
                            self.assertLess(time.monotonic(),limit,"broker did not bind")
                            time.sleep(.01)
                    call=b.Scope(c).aws_request("us-east-2","sts","get-caller-identity")
                    client.sendmsg([b.canonical(old.packet(c,"aws",call))],
                                   [(socket.SOL_SOCKET,socket.SCM_RIGHTS,array.array("i",[null,wr,null]))])
                    os.close(wr);wr=None
                    self.assertEqual(client.recv(8),b"0")
                    self.assertEqual(json.loads(os.read(rd,8192)),{"fixture":True})
            finally:
                if wr is not None:os.close(wr)
                os.close(rd);os.close(null)
                if proc.poll() is None:proc.terminate()
                proc.communicate(timeout=5)
if __name__=="__main__":unittest.main()
