"""Linux mount adapter for pending_two_phase.PendingSeat, not an operator entrypoint.

The launch environment must already prove exclusive provider mapping and absence
of writers in other namespaces. These local checks do not imply either fact.
"""
from dataclasses import dataclass
from pathlib import Path
import os,re,stat,struct,subprocess

class Hold(RuntimeError): pass

def need(ok, reason):
    if not ok:
        raise Hold(reason)

MOUNT="/usr/bin/mount"
UMOUNT="/usr/bin/umount"
RO="ro,noload,nosuid,nodev,noexec"
RW="rw,nosuid,nodev,noexec"

def run_command(argv):
    try:
        subprocess.run(argv, check=True, capture_output=True, stdin=subprocess.DEVNULL,
                       timeout=20, env={"PATH":"/usr/bin:/bin","LC_ALL":"C"})
    except (OSError,subprocess.SubprocessError):
        raise Hold("mount-command-not-confirmed") from None

@dataclass(frozen=True)
class Row:
    dev:str
    target:str
    mount_opts:frozenset
    optional:tuple
    fs:str
    fs_opts:frozenset
    root:str

def mounts(text):
    rows=[]
    for line in text.splitlines():
        a, sep, b=line.partition(" - ")
        p,q=a.split(),b.split()
        need(sep and len(p)>=6 and len(q)==3,"mountinfo-invalid")
        def decode(s): return re.sub(r"\\([0-7]{3})",lambda m:chr(int(m[1],8)),s)
        rows.append(Row(p[2],decode(p[4]),frozenset(p[5].split(",")),tuple(p[6:]),
                        q[0],frozenset(q[2].split(",")),decode(p[3])))
    return rows

def clean_ext4(fd):
    s=os.pread(fd,1024,1024)
    need(len(s)==1024,"ext4-superblock-unreadable")
    u16=lambda off:struct.unpack_from("<H",s,off)[0]
    u32=lambda off:struct.unpack_from("<I",s,off)[0]
    # VALID_FS only, internal journal present, no needs_recovery or external
    # journal device. ext4 validity remains the kernel's responsibility.
    need(u16(0x38)==0xef53 and u16(0x3a)==1 and u32(0x5c)&4
         and not u32(0x60)&(4|8) and u32(0xe0)!=0 and u32(0xe4)==0,
         "ext4-not-clean-internal-journal")

class MountSession:
    def __init__(self,node,target,major_minor,physical_pin,*,identity,provider_fence,
                 lease,runner=run_command,table=None,ext4=clean_ext4):
        self.node,self.target=Path(node),Path(target)
        need(self.node.is_absolute() and self.node.resolve()==self.node and self.node.parent==Path("/dev"),
             "noncanonical-block-device")
        need(self.target.is_absolute() and self.target.resolve()==self.target and
             not re.search(r"[\s\\]",str(self.target)),"noncanonical-mount-point")
        s=self.target.stat()
        need(stat.S_ISDIR(s.st_mode) and s.st_uid==os.geteuid()
             and stat.S_IMODE(s.st_mode)==0o700 and not any(self.target.iterdir()),"mount-point-not-private-empty")
        need(re.fullmatch(r"[0-9]+:[0-9]+",major_minor) and re.fullmatch(r"[0-9a-f]{64}",physical_pin),
             "device-pin-missing")
        self.target_inode=(s.st_dev,s.st_ino)
        self.dev,self.pin=major_minor,physical_pin
        self.identity,self.fence,self.lease=identity,provider_fence,lease
        self.runner,self.ext4=runner,ext4
        self.table=table or (lambda:Path("/proc/self/mountinfo").read_text())
        self.fd=os.open(self.node,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK)
        self.used=False
        self.touched=False
        self.mode="empty"
        try:
            self._check_device()
            self._check_mount("empty")
        except BaseException:
            os.close(self.fd);self.fd=None
            raise

    def _check_device(self):
        self.lease()
        self.fence()
        a,b=os.fstat(self.fd),self.node.lstat()
        need(stat.S_ISBLK(a.st_mode) and stat.S_ISBLK(b.st_mode)
             and (a.st_dev,a.st_ino,a.st_rdev)==(b.st_dev,b.st_ino,b.st_rdev)
             and f"{os.major(a.st_rdev)}:{os.minor(a.st_rdev)}"==self.dev
             and self.identity()==self.pin,"physical-device-changed")

    def _check_mount(self,mode):
        rows=mounts(self.table())
        target=str(self.target)
        parents=[r for r in rows if target==r.target or target.startswith(r.target.rstrip("/")+"/")]
        need(parents,"mount-parent-unobserved")
        parent=max(parents,key=lambda r:len(r.target))
        need(not any(x.startswith(("shared:","master:","propagate_from:"))
                     for x in parent.optional),"mount-propagation-not-private")
        hits=[r for r in rows if r.dev==self.dev or r.target==target or r.target.startswith(target+"/")]
        if mode=="empty":
            s=self.target.lstat()
            need(not hits and stat.S_ISDIR(s.st_mode) and (s.st_dev,s.st_ino)==self.target_inode
                 and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700
                 and not any(self.target.iterdir()),"mount-or-directory-changed")
            return
        need(len(hits)==1,"mount-cardinality-changed")
        row=hits[0]
        need((row.dev,row.target,row.root,row.fs)==(self.dev,target,"/","ext4")
             and {mode,"nodev","nosuid","noexec"}<=row.mount_opts
             and mode in row.fs_opts and (mode!="ro" or row.fs_opts&{"noload","norecovery"}),
             "mount-readback-disagrees")

    def observe(self):
        self._check_device()
        self._check_mount(self.mode)
        return {"device":self.pin,"mode":self.mode}

    def _mount(self,mode):
        self._check_device()
        self._check_mount("empty")
        self.touched=True
        self.runner([MOUNT,"--internal-only","--no-mtab","-t","ext4","-o",
                     RO if mode=="ro" else RW,"--",str(self.node),str(self.target)])
        self.mode=mode
        self.observe()

    def diagnostic_readonly(self):
        need(not self.touched and self.mode=="empty","diagnostic-mount-already-attempted")
        self._mount("ro")

    def _unmount(self):
        self._check_device()
        self._check_mount(self.mode)
        self.runner([UMOUNT,"--internal-only","--no-mtab","--",str(self.target)])
        self.mode="empty"
        self._check_mount("empty")

    def open_pending(self,*,consume_barrier,recheck_ro,open_fixed_stock):
        """No raw command input. Plug only a fixed four-seat claim and stock opener."""
        need(not self.used and self.mode=="ro","pending-transition-not-available")
        self.used=True
        consume_barrier();self.observe();recheck_ro();self.observe()
        self.ext4(self.fd)
        self._unmount()
        self._check_device()
        self.ext4(self.fd)
        self._mount("rw")
        self.observe()
        return open_fixed_stock()

    def close(self):
        if self.fd is None:return
        # Caller first closes/stops the stock subprocess. Nonconfirmed cleanup
        # raises and retains the physical descriptor and externally owned lease.
        self._check_device()
        if self.touched:
            if self.mode=="empty":
                self._check_mount("empty")
            else:
                self._unmount()
        os.close(self.fd);self.fd=None
