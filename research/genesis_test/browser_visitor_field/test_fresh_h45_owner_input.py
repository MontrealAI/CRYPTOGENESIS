import hashlib,os,pty,select,subprocess,sys,tempfile,unittest
from pathlib import Path
from fresh_h45_terminal import ready_paths

class OwnerInput(unittest.TestCase):
    def test_paths(self):
        with tempfile.TemporaryDirectory() as root:
            home=Path(root)
            stage=home/'stage'
            stage.mkdir()
            src=home/'module.py'
            src.write_bytes(b'auth')
            expected=hashlib.sha256(b'auth').hexdigest()
            vault=home/'community-00001-private-test-vault.gpg'
            vault.write_bytes(b'test')
            vault.chmod(0o600)
            def read(p,*a,**k):
                self.assertEqual(p,src)
            paths=lambda:ready_paths(home,stage,read,expected)
            self.assertEqual(paths()[:2],(src,vault))
            (stage/'other.py').write_bytes(b'auth')
            with self.assertRaises(ValueError):paths()
            (stage/'other.py').unlink()
            vault.chmod(0o644)
            with self.assertRaises(ValueError):paths()
            vault.chmod(0o600)
            (stage/'h45-claims').mkdir()
            (stage/'h45-claims/fresh-owner-renew-x.claim').touch()
            with self.assertRaises(ValueError):paths()

    def check_input(self,response,authorized):
        a,b=pty.openpty()
        try:
            os.write(a,b'RENEW\n')
            script="import sys;sys.path.insert(0,'.');from fresh_h45_terminal import authorize;authorize(lambda:None);print('OK')"
            with subprocess.Popen([sys.executable,'-ISB','-c',script],stdin=b,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as p:
                try:
                    self.assertTrue(select.select([p.stdout],[],[],4)[0])
                    self.assertIn(b'Type RENEW',os.read(p.stdout.fileno(),1024))
                    self.assertIsNone(p.poll())
                    os.write(a,response)
                    out,_=p.communicate(timeout=3)
                    self.assertEqual(p.returncode==0,authorized)
                    self.assertEqual(b'OK' in out,authorized)
                finally:
                    if p.poll() is None:p.kill()
        finally:
            os.close(a)
            os.close(b)
    def test_blank_then_explicit(self):self.check_input(b'\nRENEW\n',True)
    def test_cancel_after_queued_renew(self):self.check_input(b'STOP\n',False)
    def test_wrong(self):self.check_input(b'renew\n',False)
