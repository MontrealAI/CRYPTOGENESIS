import os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from fresh_h45_launch import checked,encode,fingerprint,spawn,start,digest

class Launch(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name).resolve()
    def record(self,role,**fields):
        path=self.root/role
        raw=encode(dict(role=role,**fields))
        path.write_bytes(raw)
        path.chmod(0o600)
        return path,fingerprint(raw)
    def test_records(self):
        p,h=self.record('review')
        self.assertEqual(checked(p,h),dict(role='review'))
        self.assertRaises(ValueError,checked,p,'0'*64)
        p.chmod(0o644)
        self.assertRaises(ValueError,checked,p,h)
    def test_cross_window(self):
        with patch('fresh_h45_launch.run') as run:
            self.assertRaises(ValueError,start,None,None,None,
              self.record('review',scope={'run':'1'}),self.record('desk',scope={'run':'2'}))
            run.assert_not_called()
    def test_process(self):
        env=dict(PATH='/usr/bin:/bin',CRYPTOGENESIS_BUNDLED_LIBCRYPTO='test',
                 CRYPTOGENESIS_LIBSODIUM='test')
        for role,n in [('review',3),('desk',4)]:
            fds=[os.open(os.devnull,os.O_RDONLY) for _ in range(n+1)]
            try:
                os.set_inheritable(fds[-1],True)
                code="""import os,sys
assert sys.flags.isolated and 'AWS_ACCESS_KEY_ID' not in os.environ
for f in sys.argv[5:]: os.fstat(int(f))
try: os.fstat(int(sys.argv[1]))
except OSError: pass
else: raise AssertionError
"""
                with patch.dict(os.environ,AWS_ACCESS_KEY_ID='synthetic'):
                    p=spawn(role,[sys.executable,'-ISB','-c',code,str(fds[-1])],env,
                            *self.record(role),fds[:-1])
                    self.assertEqual(p.wait(timeout=5),0)
            finally:
                for fd in fds:os.close(fd)
