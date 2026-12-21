"""Scratch-only ext4 diagnostic. No command-line options, raw device inputs or stock imports."""
import errno,fcntl,hashlib,os,re,stat,struct,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pending_kernel_mount import MountSession, Hold, need

BASE=Path("/var/tmp")
SYS=Path("/sys/class/block")
MARKER=b"community-00001 disposable filesystem marker\n"
GET=0x4c05
CLR=0x4c01
SIZE=64*1024*1024

def block_map():
    return {n.name:(n/"dev").read_text().strip() for n in SYS.iterdir()}

def status(fd):
    buf=bytearray(232)
    fcntl.ioctl(fd,GET,buf,True)
    return struct.unpack_from("=QQQQQ",buf)

def identity(fd,node,back,path,baseline):
    a,b,c=os.fstat(fd),node.lstat(),path.lstat()
    need(stat.S_ISBLK(a.st_mode) and (a.st_dev,a.st_ino,a.st_rdev)==(b.st_dev,b.st_ino,b.st_rdev)
         and stat.S_ISREG(c.st_mode) and (c.st_dev,c.st_ino)==(back.st_dev,back.st_ino) and c.st_nlink==1,
         "loop-or-scratch-inode-changed")
    d=f"{os.major(a.st_rdev)}:{os.minor(a.st_rdev)}"
    need(os.major(a.st_rdev)==7 and (SYS/node.name/"dev").read_text().strip()==d
         and d not in baseline.values(),"loop-not-distinct-from-preexisting-devices")
    need(status(fd)==(back.st_dev,back.st_ino,0,0,0),"loop-backing-identity-does-not-match")
    return d

def detach(fd,node,check):
    check()
    fcntl.ioctl(fd,CLR)
    os.close(fd)
    audit=os.open(node,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        try: status(audit)
        except OSError as e:
            if e.errno==errno.ENXIO:return
            raise
        raise Hold("scratch-loop-detach-not-confirmed")
    finally: os.close(audit)

def run():
    # A parent PID namespace is not evidence by itself. Must be launched by
    # the fixed unshare command, with private propagation checked by adapter.
    need(os.geteuid()==0 and os.stat("/proc/self/ns/mnt").st_ino!=os.stat("/proc/1/ns/mnt").st_ino,
         "isolated-privileged-host-diagnostic-required")
    need(BASE.resolve()==BASE and BASE.is_dir(),"scratch-parent-invalid")
    root=Path(tempfile.mkdtemp(prefix="omega-ext4-diagnostic-",dir=BASE))
    path=root/"own.img";target=root/"mnt";target.mkdir(mode=0o700)
    backing=os.open(path,os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_RDWR|os.O_CLOEXEC,0o600)
    fcntl.flock(backing,fcntl.LOCK_EX|fcntl.LOCK_NB)
    os.ftruncate(backing,SIZE);os.fsync(backing)
    back=os.fstat(backing)
    all_devices=block_map()
    bound={n for n in all_devices if (SYS/n/"loop").exists()}
    # Unconfigured kernel loop device numbers are not backing a disk.
    baseline={n:d for n,d in all_devices.items() if not n.startswith("loop") or n in bound}
    result=subprocess.run(["/usr/sbin/losetup","--find","--show","--nooverlap","--",str(path)],
        check=True,text=True,capture_output=True,timeout=15,stdin=subprocess.DEVNULL)
    name=result.stdout.strip()
    need(re.fullmatch(r"/dev/loop[0-9]+",name),"not-a-kernel-loop-name")
    node=Path(name)
    fd=os.open(node,os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK)
    # Safe cleanup is independent of the stricter proof for allowing format:
    # existing unused loop numbers can be safely detached only after proving
    # the exact new private scratch inode is their actual current backing.
    def owned():
        st=node.lstat();f=os.fstat(fd)
        need(node.name not in bound and stat.S_ISBLK(f.st_mode) and
             (st.st_dev,st.st_ino,st.st_rdev)==(f.st_dev,f.st_ino,f.st_rdev)
             and os.major(f.st_rdev)==7 and status(fd)==(back.st_dev,back.st_ino,0,0,0),
             "loop-ownership-not-proven")
    mount=None
    try:
        owned()
        d=identity(fd,node,back,path,baseline)
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        def check():
            owned()
            need(identity(fd,node,back,path,baseline)==d,"scratch-loop-changed")
        check()
        need(not any(row.split()[2]==d for row in Path("/proc/self/mountinfo").read_text().splitlines()),
             "scratch-device-already-mounted")
        # This uses the already-open, rechecked scratch-only block descriptor,
        # not a supplied device path. Never force formatting.
        subprocess.run(["/usr/sbin/mkfs.ext4","-q","-E","nodiscard,lazy_itable_init=0,lazy_journal_init=0",
                        f"/proc/self/fd/{fd}"],check=True,pass_fds=(fd,),stdin=subprocess.DEVNULL,
                       capture_output=True,timeout=30)
        check()
        pin=hashlib.sha256(f"scratch:{back.st_dev}:{back.st_ino}:{d}".encode()).hexdigest()
        def block_pin():
            check()
            return pin
        def lease():
            need(os.fstat(backing).st_ino==back.st_ino,"scratch-lease-lost")
        mount=MountSession(node,target,d,pin,identity=block_pin,provider_fence=check,lease=lease)
        mount.diagnostic_readonly()
        def empty():
            need(not (target/"marker").exists(),"scratch-marker-preexisted")
        def marker():
            f=os.open(target/"marker",os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
            try:
                need(os.write(f,MARKER)==len(MARKER),"short-scratch-marker")
                os.fsync(f)
            finally: os.close(f)
            f=os.open(target,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try: os.fsync(f)
            finally: os.close(f)
        mount.open_pending(consume_barrier=check,recheck_ro=empty,open_fixed_stock=marker)
        mount.close();mount=None
        mount=MountSession(node,target,d,pin,identity=block_pin,provider_fence=check,lease=lease)
        mount.diagnostic_readonly()
        need((target/"marker").read_bytes()==MARKER,"scratch-marker-reopen-disagrees")
    finally:
        if mount is not None:mount.close()
        detach(fd,node,owned)
        path.unlink()
        target.rmdir()
        root.rmdir()
        os.close(backing)
    print("PASS: separate scratch device, RO→RW→normal unmount→RO, durable marker, exact detach")

def main():
    if len(sys.argv)!=1:raise SystemExit("HOLD: this scratch diagnostic takes no arguments")
    try:run()
    except (Hold,OSError,ValueError,subprocess.SubprocessError):
        raise SystemExit("HOLD: scratch identity, mount, or cleanup not confirmed; do not reuse resources") from None

if __name__=="__main__":main()
