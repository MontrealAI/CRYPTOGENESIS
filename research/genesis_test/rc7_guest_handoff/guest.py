"""Disposable guest. Only authenticated encrypted fixture bytes cross the disk."""
from base64 import b64decode,b64encode
import hashlib,io,json,multiprocessing,os,resource,subprocess,sys
from pathlib import Path
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parent))
import cold_restart as cold
from cold_restart import require
state=Path('/work/state')
app=Path('/work/app')
disk=Path('/dev/vda')
boot=Path('/proc/sys/kernel/random/boot_id')
limit=30000000

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def read_disk():
    with disk.open('rb') as src:
        size=int.from_bytes(src.read(8),'big')
        require(0<size<=limit,'disk header')
        data=src.read(size)
        require(len(data)==size,'short read')
        return data

def receipt():
    trial=json.loads((state/'trial.json').read_bytes())
    return dict(first=trial['payment'],waiting=trial['pending']['id'],queue=trial['queue'])

def source(ctx,password):
    cold.boot(ctx,cold.first,app,state)
    # No listeners, running signers or sidecar writers at this point.
    raw,files=cold.gather(state)
    folder=Path('/work/parts')
    hashes=cold.stash(raw,folder,password)
    require(cold.readback(folder,hashes,password)==raw,'seal check')
    data=json.dumps([b64encode((folder/str(i)).read_bytes()).decode('ascii')
                     for i in range(len(hashes))],separators=(',',':')).encode()
    require(len(data)<=limit,'sealed snapshot too large')
    with disk.open('r+b') as out:
        out.write(len(data).to_bytes(8,'big')+data)
        out.flush()
        os.fsync(out.fileno())
    require(read_disk()==data,'disk readback')
    return dict(**receipt(),parts=len(hashes),files=len(files),pin=sha(data),archive=sha(raw))

def restore(ctx,password,pin):
    data=read_disk()
    require(len(pin)==64 and sha(data)==pin,'separate snapshot commitment')
    folder=Path('/work/parts')
    folder.mkdir(mode=0o700)
    hashes=[]
    for i,part in enumerate(json.loads(data)):
        chunk=b64decode(part,validate=True)
        (folder/str(i)).write_bytes(chunk)
        hashes.append(sha(chunk))
    raw=cold.readback(folder,hashes,password)
    state.mkdir(mode=0o700)
    with ZipFile(io.BytesIO(raw)) as archive:
        entries=archive.namelist()
        require(entries and len(set(entries))==len(entries),'inventory')
        for entry in entries:
            dest=state/entry
            require(dest.resolve()==dest and dest.is_relative_to(state) and dest!=state,'member')
            dest.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
            with dest.open('xb') as f:
                f.write(archive.read(entry))
    require(sorted(cold.frozen(state))==sorted(entries),'restore set')
    result=dict(**receipt(),parts=len(hashes),files=len(entries),pin=pin,archive=sha(raw))
    cold.boot(ctx,cold.second,app,state)
    return result

def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    require(os.getuid()==1001 and sys.flags.isolated and sys.flags.no_site and
            sys.dont_write_bytecode and not sys.flags.optimize,'guest operator')
    mode=sys.argv[1]
    require(mode in ('first','second') and disk.is_block_device() and
            list(Path('/sys/class/net').iterdir())==[Path('/sys/class/net/lo')],'isolation')
    require((Path('/sys/block/vda/ro').read_text().strip()=='1')==(mode=='second'),'disk mode')
    require(not app.exists() and not state.exists(),'empty boot')
    kit=Path('/lab/installer.pyz')
    require(sha(kit.read_bytes())==cold.APPLICATION,'executable')
    subprocess.run([sys.executable,'-ISB',kit,app],check=True,timeout=60)
    cold.initialize(app)
    ctx=multiprocessing.get_context('spawn')
    password=Path('/unlock').read_text()
    require(len(password)==64,'temporary recovery factor')
    record=source(ctx,password) if mode=='first' else restore(ctx,password,Path('/pin').read_text())
    print('GUEST_OK '+json.dumps(dict(**record,boot=boot.read_text().strip(),stage=mode)),flush=True)
if __name__=='__main__':
    main()
