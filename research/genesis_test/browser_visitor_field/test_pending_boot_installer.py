"""Mock host device/process scope; actual disposable file staging and durability."""
import copy,json,os,stat,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
import pending_boot_installer as p

def b(v):return p.canonical(v)+b"\n"
def make(base):
    parents=[base/"opt",base/"run",base/"var"]
    for q in parents:q.mkdir(mode=0o700)
    l=p.Layout(opt=parents[0]/"sovereign",run=parents[1]/"sovereign-pending",var=parents[2]/"sovereign-pending")
    volume="vol-00000000000000001"
    case=dict(seat="seat-a",run="1"*64,runtime=p.STOCK_RUNTIME,stop=1800000500,frame_bytes=250000,
              identity=dict(host="2"*64,volume=p.h(p.canonical({"volume":volume})),
                            host_fingerprint="3"*64,binding="4"*64,journal="5"*64),
              observation_sha="6"*64,review_sha="7"*64,approval_sha="8"*64,provider_plan_sha="9"*64,
              node="/dev/nvme1n1",volume=volume,root_volume="vol-00000000000000002")
    files={group:{name:(group+"/"+name).encode() for name in names} for group,names in p.GROUPS.items()}
    files["launcher"]=dict(p.LAUNCH_BYTES)
    names=(("h1_raw_sha256","h1-seal.json"),("h2_raw_sha256","h2-seal.json"),
           ("h2_retained_sha256","retained.json"))
    obs=dict(h3=None,renewed_sha256=None,h2_pins={k:p.h(files["prerequisites"][f]) for k,f in names})
    files["prerequisites"]["plan.json"]=b(obs)
    case["observation_sha"]=p.h(b(obs))
    case["review_sha"]=p.h(files["prerequisites"]["review.zip"])
    bundle=base/"code";bundle.mkdir(mode=0o700)
    for group,entries in files.items():
        d=bundle/group;d.mkdir(mode=0o700)
        for filename,raw in entries.items():
            x=d/filename;x.write_bytes(raw);x.chmod(0o600)
    m=dict(schema="community-00001-root-only-guest-stage/1",case=case,installed_kit=str(base/"existing-kit"),
           inventory={g:{n:p.h(raw) for n,raw in d.items()} for g,d in files.items()})
    return l,m,files,bundle

def check_data(l,m,files,bundle):
    with patch.object(p,"STRICT304",p.h(files["proof"]["guarded_h2_round.py"])),\
         patch.object(p,"WAL",p.h(files["proof"]["reconcile.py"])),\
         patch.object(p,"CONTROLLER_PINS",{n:p.h(raw) for n,raw in files["controller"].items()}):
        return p.verify_manifest(b(m),bundle,l,1800000000)

def host(base):
    f=Mock()
    def owns(path,where):
        name={"boot":("opt","var","existing-kit"),"run":("run",)}[where]
        assert path.relative_to(base).parts[0] in name
    f.owns.side_effect=owns
    f.locations.return_value=("boot-fixture","run-fixture")
    f.resolved_node.return_value="/dev/nvme1n1"
    return f

class Installer(unittest.TestCase):
    def test_mock_root_install_then_identical_readback_and_no_original_writes(self):
        with tempfile.TemporaryDirectory(prefix="boot-only-fake-") as d:
            base=Path(d);l,m,files,bundle=make(base);f=host(base)
            case,source,files=check_data(l,m,files,bundle)
            fake_original=base/"unmounted-original";fake_original.mkdir()
            immutable=fake_original/"journal";immutable.write_bytes(b"never writable")
            source.mkdir(mode=0o700)
            stock=Mock(return_value=(source,{"synthetic":"sha"}))
            def kit_install(src,manifest,target,fence):
                assert src==source
                if not target.exists():target.mkdir(mode=0o700)
            preview=p.install(case,source,files,l,f,True,stock,kit_install)
            self.assertFalse(preview["activation"]);self.assertFalse(l.boot.exists());self.assertFalse(l.opt.exists())
            old_umask=os.umask(0o077)
            try:sealed=p.install(case,source,files,l,f,False,stock,kit_install)
            finally:os.umask(old_umask)
            self.assertEqual(sealed["mode"],"root-only-staged")
            self.assertEqual(json.loads(l.boot.read_bytes()),case)
            self.assertEqual(stat.S_IMODE(l.boot.stat().st_mode),0o600)
            self.assertEqual(stat.S_IMODE((l.opt/"pending-recovery-guest").stat().st_mode),0o555)
            self.assertEqual(stat.S_IMODE(l.claim.stat().st_mode),0o700)
            self.assertFalse(any(l.mount.iterdir()))
            self.assertEqual(immutable.read_bytes(),b"never writable")
            before=l.boot.stat().st_ino
            p.install(case,source,files,l,f,False,stock,kit_install)
            self.assertEqual(l.boot.stat().st_ino,before)
    def test_exact_serial_discovery_pin_and_duplicates(self):
        with tempfile.TemporaryDirectory(prefix="fake-ebs-serial-") as d:
            b=Path(d)
            for n in ("class/block","dev/block","devices","dev"):
                (b/n).mkdir(parents=True,exist_ok=True)
            def device(name,serial,num):
                p_=b/"devices"/name
                (p_/"device").mkdir(parents=True)
                (p_/"device/serial").write_text(serial)
                (p_/"dev").write_text(f"259:{num}")
                (b/"class/block"/name).symlink_to(p_)
                (b/"dev/block"/f"259:{num}").symlink_to(p_)
                return p_
            state=device("nvme5n1","vol00000000000000001",0)
            root=device("nvme2n1","vol-00000000000000002",1)
            device("nvme0n1","EPHEMERAL123",2)
            nums={"nvme5n1":0,"nvme2n1":1}
            def fake_stat(path):
                return Mock(st_mode=stat.S_IFBLK,st_rdev=os.makedev(259,nums[path.name]))
            discover=lambda pin:p.discover_devices("vol-00000000000000001","vol-00000000000000002",
                                                   pin,sysfs=b,devfs=b/"dev",node_stat=fake_stat)
            self.assertEqual(discover(None),(Path("/dev/nvme5n1"),state,root))
            self.assertEqual(discover("/dev/nvme5n1"),discover(None))
            with self.assertRaises(p.Hold):discover("/dev/nvme1n1")
            (state/"dev").write_text("259:7")
            with self.assertRaises(p.Hold):discover(None)
            (state/"dev").write_text("259:0")
            duplicate=device("nvme4n1","vol00000000000000001",4)
            with self.assertRaises(p.Hold):discover(None)
            (duplicate/"device/serial").write_text("vol00000000000000002")
            with self.assertRaises(p.Hold):discover(None)

    def test_null_node_preview_then_materialized_exact_device(self):
        with tempfile.TemporaryDirectory(prefix="boot-only-auto-") as d:
            base=Path(d);l,m,files,bundle=make(base);f=host(base)
            m["case"]["node"]=None
            f.resolved_node.return_value="/dev/nvme5n1"
            case,src,files=check_data(l,m,files,bundle)
            src.mkdir(mode=0o700)
            stock=lambda s:(s,{})
            kit=lambda src,man,target,f:target.mkdir(mode=0o700)
            p.install(case,src,files,l,f,True,stock,kit)
            self.assertFalse(l.boot.exists())
            original=os.umask(0o077)
            try:p.install(case,src,files,l,f,False,stock,kit)
            finally:os.umask(original)
            self.assertIsNone(case["node"])
            self.assertEqual(json.loads(l.boot.read_bytes())["node"],"/dev/nvme5n1")

    def test_wrong_boot_or_conflicting_signer_refuses_before_any_write(self):
        for reason in ("root-device-mismatch","stock-signer-active","original-mounted-RW"):
            with tempfile.TemporaryDirectory(prefix="boot-only-fake-") as d:
                base=Path(d);l,m,files,bundle=make(base);f=host(base)
                f.check.side_effect=p.Hold(reason)
                case,source,files=check_data(l,m,files,bundle)
                with self.assertRaises(p.Hold):p.install(case,source,files,l,f,False,Mock(),Mock())
                self.assertFalse(l.opt.exists());self.assertFalse(l.boot.exists())
    def test_real_readback_parser_and_process_veto_are_not_mock_bypasses(self):
        def rows(vfs,sup):
            return p.fs_readback(f"23 1 200:0 / /data {vfs} - ext4 /dev/original {sup}")
        p.inactive_namespace(rows("ro,nosuid","ro,noload"),{"200:0"},b"/usr/bin/sleep\0",b"")
        for vfs,sup,proc in [("rw,nosuid","rw",b"sleep"),("ro","rw",b"sleep"),
                              ("ro","ro,noload",b"/opt/kit/candidate/service.py\0seat-d")]:
            with self.assertRaises(p.Hold):p.inactive_namespace(rows(vfs,sup),{"200:0"},proc,b"")
        with self.assertRaises(p.Hold):
            p.inactive_namespace(rows("ro","ro,noload"),{"200:0"},b"python\0",b"0::/system.slice/sovereign-validator.service\n")
    def test_packet_root_state_collision_or_unknown_file_refuses(self):
        with tempfile.TemporaryDirectory(prefix="boot-only-fake-") as d:
            base=Path(d);l,m,files,bundle=make(base)
            bad=copy.deepcopy(m);bad["case"]["root_volume"]=bad["case"]["volume"]
            with self.assertRaises(p.Hold):check_data(l,bad,files,bundle)
            (bundle/"field"/"unreviewed.py").write_text("not reviewed")
            with self.assertRaises(p.Hold):check_data(l,m,files,bundle)
    def test_source_symlink_rejected_and_late_fence_failure_never_publishes_marker(self):
        with tempfile.TemporaryDirectory(prefix="boot-only-fake-") as d:
            base=Path(d);l,m,files,bundle=make(base);f=host(base)
            leaf=bundle/"field"/"pinned_stock_bootstrap.py"
            outside=base/"outside";outside.write_bytes(leaf.read_bytes());leaf.unlink();leaf.symlink_to(outside)
            with self.assertRaises(OSError):check_data(l,m,files,bundle)
            leaf.unlink();leaf.write_bytes(outside.read_bytes());leaf.chmod(0o600)
            case,src,files=check_data(l,m,files,bundle)
            src.mkdir(mode=0o700)
            def switch(a,b,loc,f):
                fake=Mock(side_effect=p.Hold("observed replacement"))
                f.check=fake
            with self.assertRaises(p.Hold):
                p.install(case,src,files,l,f,False,lambda s:(s,{}),switch)
            self.assertFalse(l.boot.exists())
    def test_atomic_no_replace_even_for_identical_bytes(self):
        with tempfile.TemporaryDirectory(prefix="boot-only-fake-") as d:
            pth=Path(d)/"marker"
            p.regular_noreplace(pth,b"one",0o600)
            with self.assertRaises(FileExistsError):p.regular_noreplace(pth,b"two",0o600)
            self.assertEqual(pth.read_bytes(),b"one")
if __name__=="__main__":unittest.main()
