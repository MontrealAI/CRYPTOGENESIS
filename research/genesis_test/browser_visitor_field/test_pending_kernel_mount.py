"""Disposable command sequencing/fail-closed tests, no actual mount."""
import struct,unittest
from pathlib import Path
from unittest.mock import Mock, patch
import pending_kernel_mount as m

class MountTests(unittest.TestCase):
    def setup_session(self):
        s=m.MountSession.__new__(m.MountSession)
        s.node,s.target=Path("/dev/test"),Path("/private-test")
        s.pin,s.mode,s.touched,s.used,s.fd="a"*64,"empty",False,False,9
        for n in ("_check_device","_check_mount","runner","ext4"):
            setattr(s,n,Mock())
        return s
    def test_exact_readonly_unmount_and_writable_argv(self):
        s=self.setup_session()
        b,r,o=Mock(),Mock(),Mock()
        s.diagnostic_readonly()
        self.assertIs(s.open_pending(consume_barrier=b,recheck_ro=r,open_fixed_stock=o),o.return_value)
        s.runner.assert_has_calls([
            unittest.mock.call([m.MOUNT,"--internal-only","--no-mtab","-t","ext4","-o",m.RO,"--","/dev/test","/private-test"]),
            unittest.mock.call([m.UMOUNT,"--internal-only","--no-mtab","--","/private-test"]),
            unittest.mock.call([m.MOUNT,"--internal-only","--no-mtab","-t","ext4","-o",m.RW,"--","/dev/test","/private-test"])
        ])
        self.assertEqual(s.ext4.call_count,2)
        with self.assertRaises(m.Hold):
            s.open_pending(consume_barrier=b,recheck_ro=r,open_fixed_stock=o)
    def test_partial_barrier_or_changed_ro_never_unmounts(self):
        for early in ("barrier","report","unclean"):
            s=self.setup_session()
            s.diagnostic_readonly()
            b,r,o=Mock(),Mock(),Mock()
            {"barrier":b,"report":r,"unclean":s.ext4}[early].side_effect=m.Hold(early)
            with self.assertRaises(m.Hold):
                s.open_pending(consume_barrier=b,recheck_ro=r,open_fixed_stock=o)
            self.assertEqual(s.runner.call_count,1)
            o.assert_not_called()
    def test_changed_identity_after_unmount_never_mounts_writable(self):
        s=self.setup_session()
        s.diagnostic_readonly()
        s._check_device.side_effect=[None,None,None,m.Hold("device-changed")]
        with self.assertRaises(m.Hold):
            s.open_pending(consume_barrier=Mock(),recheck_ro=Mock(),open_fixed_stock=Mock())
        self.assertEqual(s.runner.call_count,2)
    def test_uncertain_cleanup_keeps_fd_and_no_lazy_unmount(self):
        s=self.setup_session()
        s.diagnostic_readonly()
        s.runner.side_effect=m.Hold("busy")
        with patch("os.close") as close:
            with self.assertRaises(m.Hold):s.close()
            close.assert_not_called()
        self.assertEqual(s.fd,9)
        self.assertEqual(s.runner.call_args.args[0],[m.UMOUNT,"--internal-only","--no-mtab","--","/private-test"])
    def test_kernel_readback_rejects_shared_and_multiple_mounts(self):
        s=self.setup_session();s.dev="8:3"
        parent="36 25 0:34 / / rw - overlay none rw"
        child="37 36 8:3 / /private-test ro,nosuid,nodev,noexec - ext4 /dev/test ro,norecovery"
        s.table=lambda:parent+"\n"+child
        m.MountSession._check_mount(s,"ro")
        for rows in [parent.replace(" -"," shared:1 -")+"\n"+child.replace(" -"," shared:2 -"),
                     parent+"\n"+child+"\n"+child.replace("/private-test","/other"),
                     parent+"\n"+child.replace(",norecovery",""),
                     parent+"\n"+child.replace("8:3","8:4")]:
            s.table=lambda:rows
            with self.assertRaises(m.Hold):m.MountSession._check_mount(s,"ro")
    def test_ext4_dirty_or_external_journal_refused(self):
        def image(state=1,incompat=0,jdev=0):
            s=bytearray(1024)
            for fmt,off,v in [("<H",0x38,0xef53),("<H",0x3a,state),("<I",0x5c,4),
                              ("<I",0x60,incompat),("<I",0xe0,8),("<I",0xe4,jdev)]:
                struct.pack_into(fmt,s,off,v)
            return bytes(s)
        for i in (image(),image(state=3),image(incompat=4),image(incompat=8),image(jdev=4),b""):
            with patch("os.pread",return_value=i):
                if i==image():m.clean_ext4(9)
                else:
                    with self.assertRaises(m.Hold):m.clean_ext4(9)

if __name__=="__main__":unittest.main()
