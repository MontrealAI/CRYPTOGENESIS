"""Local control ordering. No real systemd unit, network port or privilege."""
import os,struct,subprocess,tempfile,time,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,MagicMock
from contextlib import ExitStack
from fresh_h45_link import Window
from fresh_h45_conduit import connect_once


class Ordering(unittest.TestCase):
    def check(self,fail):
        events=[]
        with ExitStack() as stack:
            base=Path(stack.enter_context(tempfile.TemporaryDirectory(dir='/tmp')))
            root=base/('a'*64)
            root.mkdir()
            path=root/'control.sock'
            listener=MagicMock()
            listener.__enter__.return_value=listener
            listener.bind.side_effect=lambda name:Path(name).touch()
            conn=MagicMock()
            conn.getsockopt.return_value=struct.pack("3i",1,1000,1000)
            listener.accept.return_value=(conn,None)
            stack.enter_context(patch("socket.socket",return_value=listener))
            def ctl(argv,**kw):
                self.assertTrue(path.exists())
                listener.listen.assert_called_once_with(1)
                self.assertTrue(kw['check'])
                events.append(argv[1])
                if len(events)==fail:raise subprocess.CalledProcessError(1,argv)
            def ready(raw):
                self.assertEqual(raw,('listening:'+root.name).encode())
                self.assertEqual(events,['is-active','start','is-active','is-active'])
                events.append('ready')
            me=SimpleNamespace(pw_uid=1000,pw_gid=1000)
            # Do not claim to test deployment identity. Substitute only local test credentials.
            for name,value in [('fresh_h45_supervisor.ROOT',base),('fresh_h45_supervisor.trusted',lambda *a:None),
                    ('os.geteuid',lambda:0),('pwd.getpwnam',lambda n:me),('os.chown',lambda *a:None),
                    ('subprocess.run',ctl),('fresh_h45_conduit.forward',lambda *a:events.append('connected'))]:
                stack.enter_context(patch(name,value))
            ssh=SimpleNamespace(window=Window(int(time.time())+5,lambda:True),write=ready)
            if fail:
                self.assertRaises(subprocess.CalledProcessError,connect_once,root,ssh)
                self.assertNotIn('ready',events)
            else:
                connect_once(root,ssh)
                self.assertEqual(events[-1],'connected')
            self.assertFalse(path.exists())

    def test_announce_after_listener(self):
        self.check(0)

    def test_control_failure(self):
        for i in range(1,5):self.check(i)
