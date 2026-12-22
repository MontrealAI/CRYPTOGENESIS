"""Produce exact uncompressed host-only boot archives from reviewed private files."""
import argparse,io,os,stat,sys,tarfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from cloudshell_host_bridge import (Scope,BOOT_PATHS,REVIEWED_INSTALLER_SHA,boot_archive,canonical,exact,h,need,
                                   pin,pinned_json,private_path,load_boot_index)

def read_file(path,want=None):
    f=private_path(path,0o600,stat.S_ISREG)
    fd=os.open(f,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        def tick(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
        st=os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and st.st_uid==os.geteuid() and stat.S_IMODE(st.st_mode)==0o600
             and 0<st.st_size<=16*1024*1024)
        with os.fdopen(os.dup(fd),"rb") as stream:b=stream.read(st.st_size+1)
        need(len(b)==st.st_size and tick(st)==tick(os.fstat(fd))==tick(f.lstat())
             and (want is None or (pin(want) and h(b)==want)))
        return b
    finally:os.close(fd)

def make_tar(src):
    src=dict(src)
    src["deps.sha"]="".join(h(src[n])+"  "+n+"\n" for n in sorted(src)).encode()
    with io.BytesIO() as out:
        with tarfile.open(fileobj=out,mode="w:",format=tarfile.USTAR_FORMAT) as arc:
            for n,var in sorted(src.items()):
                i=tarfile.TarInfo(n);i.size=len(var);i.mode=0o600
                arc.addfile(i,io.BytesIO(var))
        return out.getvalue()

def write_exclusive(p,b):
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())

def main():
    p=argparse.ArgumentParser()
    for name in ("config-dir","code-only-bundle","installer","installer-sha","broker-sha","output"):
        p.add_argument("--"+name,required=True)
    a=p.parse_args()
    try:
        configs=private_path(a.config_dir,0o700,stat.S_ISDIR)
        bundle=private_path(a.code_only_bundle,0o700,stat.S_ISDIR)
        out=Path(a.output)
        private_path(out.parent,0o700,stat.S_ISDIR)
        need(out.is_absolute() and out!=out.parent and not out.is_relative_to("/run")
             and set(z.name for z in bundle.iterdir())==set(BOOT_PATHS))
        scope=Scope(pinned_json(configs/"host_broker.json",a.broker_sha))
        need(a.installer_sha==REVIEWED_INSTALLER_SHA)
        installer=read_file(a.installer,a.installer_sha)
        files={}
        for group,names in BOOT_PATHS.items():
            d=private_path(bundle/group,0o700,stat.S_ISDIR)
            need(set(z.name for z in d.iterdir())==names)
            for n in names:files["bundle/"+group+"/"+n]=read_file(d/n)
        samples={}
        index=dict(run=scope.c["run"],plan_sha=scope.c["plan_sha"],installer_sha=a.installer_sha,seats={})
        for seat in sorted(scope.c["instances"]):
            manifest=read_file(configs/(seat+"-install.json"))
            data=make_tar(dict(files,**{"install.json":manifest,"pending_boot_installer.py":installer}))
            boot_archive(data,scope,seat,a.installer_sha)
            location=out/(seat+".tar")
            samples[location]=data
            index["seats"][seat]=dict(path=str(location),sha=h(data))
        os.mkdir(out,0o700)
        for p_,b in samples.items():write_exclusive(p_,b)
        raw=canonical(index)+b"\n"
        write_exclusive(out/"boot-index.json",raw)
        load_boot_index(scope,out/"boot-index.json",h(raw))
        fd=os.open(out,os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(fd)
        finally:os.close(fd)
        print(h(raw))
    except Exception:
        raise SystemExit("HOLD: private boot archive input, exact inventory or destination did not validate") from None
if __name__=="__main__":main()
