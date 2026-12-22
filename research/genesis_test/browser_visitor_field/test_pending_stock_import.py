"""Synthetic original stock and unprivileged root-namespace verification."""
import os,pwd,shutil,stat,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import pending_boot_installer as p

def create(root):
    root.mkdir(mode=0o700)
    executable="python/bin/python3.12"
    files={executable:b"fixture: never executed"}
    files.update({f"candidate/source/{i:04d}":f"public fixture {i}".encode() for i in range(1447)})
    for name,data in files.items():
        f=root/name;f.parent.mkdir(mode=0o700,parents=True,exist_ok=True);f.write_bytes(data)
        f.chmod(0o700 if name==executable else 0o600)
    for directory in (i for i in root.rglob("*") if i.is_dir()):directory.chmod(0o700)
    raw=p.canonical(dict(activation=False,authority=None,genesis=None,runtime=p.STOCK_RUNTIME,
                         files={rel:p.h(data) for rel,data in files.items()}))
    (root/"MANIFEST.json").write_bytes(raw)
    (root/"MANIFEST.json").chmod(0o600)
    return files,p.h(raw)

def boot_dev(path):
    d=path.stat().st_dev
    return f"{os.major(d)}:{os.minor(d)}"

def fence(at):
    def check_path(path,scope):
        assert scope=="boot" and path.is_relative_to(at)
    return SimpleNamespace(owns=check_path,locations=lambda :(boot_dev(at),"unused"),check=lambda:None)

class Case(unittest.TestCase):
    def test_full_manifest_import_preserves_source_and_owned_result(self):
        with tempfile.TemporaryDirectory(prefix="stock-import-fixture-") as d:
            root=Path(d);source=root/"source";target=root/"pending-kit"
            files,pin=create(source)
            # Production uses its root namespace effective UID to verify
            # the target. This fixture runs that exact verifier on Linux.
            original={str(i.relative_to(source)):p.stamp_stock(i.lstat()) for i in source.rglob("*")}
            with patch.object(p,"STOCK_MANIFEST",pin):
                measured,want=p.verify_stock_source(source,boot_dev(source))
                self.assertEqual(measured,source)
                self.assertEqual(len(want),1448)
                p.provision_kit(source,want,target,fence(root))
                actual,have=p.verify_stock(target)
                self.assertEqual(actual,target);self.assertEqual(have,want)
                self.assertEqual({i.lstat().st_uid for i in target.rglob("*")},{os.geteuid()})
                self.assertEqual((target/"python/bin/python3.12").stat().st_mode&0o777,0o555)
                self.assertEqual((target/"candidate/source/0000").stat().st_mode&0o777,0o444)
                self.assertEqual((target/"candidate/source/0000").read_bytes(),files["candidate/source/0000"])
                inode=target.lstat().st_ino
                p.provision_kit(source,want,target,fence(root))
                self.assertEqual(target.lstat().st_ino,inode)
                # Restore permissions only on the disposable test target,
                # never on the historical source.
                for i in reversed([target,*[i for i in target.rglob("*") if i.is_dir()]]):i.chmod(0o700)
            self.assertEqual({str(i.relative_to(source)):p.stamp_stock(i.lstat()) for i in source.rglob("*")},original)

    def test_only_fixed_path_selects_os_ubuntu_identity(self):
        with patch.object(pwd,"getpwnam",return_value=SimpleNamespace(pw_uid=1000,pw_name="ubuntu",pw_dir="/home/ubuntu")) as get:
            self.assertEqual(p.stock_source_uid(Path("/home/ubuntu/elsewhere")),os.geteuid())
            get.assert_not_called()
            self.assertEqual(p.stock_source_uid(p.UBUNTU_STOCK),1000)
            get.assert_called_once_with("ubuntu")
        for attrs in (dict(pw_uid=0,pw_name="ubuntu",pw_dir="/home/ubuntu"),
                      dict(pw_uid=1000,pw_name="ubuntu",pw_dir="/tmp/ubuntu")):
            with patch.object(pwd,"getpwnam",return_value=SimpleNamespace(**attrs)),self.assertRaises(p.Hold):
                p.stock_source_uid(p.UBUNTU_STOCK)

    def test_wrong_owner_writable_symlink_extra_hardlink_or_bytes_refuses(self):
        for what in ("wrong-owner","group-writable","world-writable-dir","symlink","symlink-ancestor","hardlink","extra","mismatch"):
            with self.subTest(what=what),tempfile.TemporaryDirectory(prefix="stock-refusal-") as d:
                root=Path(d);source=root/"source"
                _,pin=create(source)
                row=source/"candidate/source/0000"
                if what=="group-writable":row.chmod(0o620)
                if what=="world-writable-dir":row.parent.chmod(0o702)
                if what=="mismatch":row.write_bytes(b"different")
                if what=="symlink":
                    target=root/"public";target.write_bytes(row.read_bytes());row.unlink();row.symlink_to(target)
                if what=="symlink-ancestor":
                    (root/"alias").symlink_to(root);source=root/"alias/source"
                if what=="hardlink":os.link(row,root/"duplicate")
                if what=="extra":(source/"not-in-manifest").write_bytes(b"no")
                uid=os.geteuid()+(what=="wrong-owner")
                with patch.object(p,"STOCK_MANIFEST",pin),self.assertRaises((p.Hold,OSError)):
                    p.scan_stock(source,uid)

    def test_rebound_source_even_with_same_bytes_no_publication(self):
        with tempfile.TemporaryDirectory(prefix="stock-race-") as d:
            root=Path(d);source=root/"source";target=root/"pending-kit"
            _,pin=create(source)
            row=source/"candidate/source/0000"
            with patch.object(p,"STOCK_MANIFEST",pin):
                _,wanted=p.verify_stock_source(source,boot_dev(source))
                clone=root/"new-regular-inode";clone.write_bytes(row.read_bytes());clone.chmod(0o600)
                os.replace(clone,row)
                with self.assertRaises(p.Hold):p.provision_kit(source,wanted,target,fence(root))
                self.assertFalse(target.exists())
                self.assertFalse(list(root.glob(".pending-stock-copy-*")))

if __name__=="__main__":unittest.main(verbosity=2)
