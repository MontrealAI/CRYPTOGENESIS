import errno,os,stat,sys,unittest
from pathlib import Path
from types import SimpleNamespace as T
from unittest.mock import Mock,patch
import scratch_mount_diagnostic as s
class Cases(unittest.TestCase):
 def test_matching_and_baseline_exclusion(self):
  node=Mock();node.name='loop17';path=Mock()
  d=T(st_mode=stat.S_IFBLK,st_dev=4,st_ino=42,st_rdev=os.makedev(7,17));b=T(st_mode=stat.S_IFREG,st_dev=99,st_ino=33,st_nlink=1)
  node.lstat.return_value=d;path.lstat.return_value=b
  with patch('os.fstat',return_value=d),patch.object(Path,'read_text',return_value='7:17'),patch.object(s,'status',return_value=(99,33,0,0,0)) as q:
   self.assertEqual(s.identity(1,node,b,path,{}),'7:17')
   with self.assertRaises(s.Hold):s.identity(1,node,b,path,{'old':'7:17'})
   q.return_value=(99,34,0,0,0)
   with self.assertRaises(s.Hold):s.identity(1,node,b,path,{})
 def test_detach_requires_identity_and_enxio(self):
  with patch('os.open',return_value=4),patch('os.close'),patch('fcntl.ioctl') as i,patch.object(s,'status',side_effect=OSError(errno.ENXIO,'detached')):
   g=Mock();s.detach(3,Path('/dev/loop17'),g);g.assert_called_once();i.assert_called_once()
   g.side_effect=s.Hold('foreign');i.reset_mock()
   with self.assertRaises(s.Hold):s.detach(3,Path('/dev/loop17'),g)
   i.assert_not_called()
 def test_reject_external_device_argument(self):
  with patch.object(sys,'argv',['scratch.py','/dev/sda']),patch.object(s,'run') as r:
   with self.assertRaises(SystemExit):s.main()
   r.assert_not_called()
if __name__=='__main__':unittest.main()
