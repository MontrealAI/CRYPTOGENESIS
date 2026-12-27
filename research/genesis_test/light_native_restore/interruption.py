"""Reproduce pre-publication crashes on temporary LIGHT fixtures only."""
from importlib.util import spec_from_file_location, module_from_spec
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import restore as r
from restore import need


def original(path):
    spec = spec_from_file_location("previous_restore",path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def die(root,meta,key,when,old):
    module = original(old) if when=="baseline" else r
    save = module.exclusive
    def interrupt(path,raw):
        if path.name==r.FILES[0]:
            save(path,raw[:len(raw)//2] if when=="middle" else raw)
            os._exit(70)
        return save(path,raw)
    rename = Path.rename
    def lost_ack(path,dest):
        result = rename(path,dest)
        if dest==root/"restored":
            os._exit(71)
        return result
    with patch.object(module,"exclusive",interrupt if when!="published" else save), patch.object(Path,"rename",lost_ack):
        module.restore_files(root,meta,key)
    raise RuntimeError("fault point missing")


def crash(root,meta,key,when,old):
    worker = r.CTX.Process(target=die,args=(root,meta,key,when,old))
    with patch.dict(os.environ,{"TMPDIR":str(root/"scratch")}):
        worker.start()
    worker.join(45)
    if worker.is_alive():
        worker.kill()
        worker.join()
        raise AssertionError("timed out")
    need(worker.exitcode==(71 if when=="published" else 70),when)


def attempt(root,meta,key,event,send):
    need(event.wait(15),"barrier")
    value = r.restore_files(root,meta,key)
    send.send((r.sha(r.pack(value)),(root/"restored").stat().st_ino))


def race(root,meta,key):
    start = r.CTX.Event()
    workers = []
    try:
        for _ in range(3):
            recv,send = r.CTX.Pipe(False)
            p = r.CTX.Process(target=attempt,args=(root,meta,key,start,send))
            p.start()
            send.close()
            workers.append((p,recv))
        start.set()
        replies = []
        for p,pipe in workers:
            need(pipe.poll(60),"no reader result")
            replies.append(pipe.recv())
            p.join(10)
            need(p.exitcode==0,"reader failed")
        need(replies==[(meta["public"],(root/"restored").stat().st_ino)]*3,"conflicting publications")
    finally:
        for p,pipe in workers:
            if p.is_alive():
                p.kill()
                p.join()
            pipe.close()


def refuse(fn,reason):
    try:
        fn()
    except ValueError as error:
        need(str(error)==reason, str(error))
        return
    raise AssertionError("unexpected success: "+reason)


def run(build,old,root):
    need(r.assemble(build,root/"overlay")==r.PIN,"inputs")
    stop = int(time.time())+240
    keys = {n:r.AESGCM.generate_key(bit_length=256) for n in (*r.W,"records")}
    for name in ("backup","scratch"):
        (root/name).mkdir(mode=0o700)
    r.exclusive(root/"guard",b"")
    r.exclusive(root/"epoch",b"0")
    meta = r.run_one(r.create,root,keys,stop)
    key = keys["records"]
    r.exclusive(root/"anchor",r.sha(r.pack(meta)).encode())
    refuse(lambda:r.restore_files(root,meta,key),"source retained")
    need(not (root/"restore-pending").exists() and not (root/"restored").exists(),"premature copy")
    shutil.rmtree(root/"source")
    final,stage = root/"restored",root/"restore-pending"
    crash(root,meta,key,"baseline",old)
    need([p.name for p in final.iterdir()]==[r.FILES[0]],"original partial publication")
    try:
        original(old).restore_files(root,meta,key)
    except FileExistsError:
        pass
    else:
        raise AssertionError("original retry unexpectedly succeeded")
    final.rename(root/"baseline-partial")
    print("REPRODUCED original one-file result and blocked second restore")
    def recover():
        return r.restore_files(root,meta,key)
    def corrupt():
        path = root/"backup"/r.FILES[-1]
        saved = path.read_bytes()
        path.write_bytes(saved[:-1]+bytes([saved[-1]^1]))
        try:
            recover()
        except r.InvalidTag:
            pass
        else:
            raise AssertionError("altered backup accepted")
        finally:
            path.write_bytes(saved)
    corrupt()
    need(not final.exists() and not stage.exists(),"published damaged backup")
    crash(root,meta,key,"middle",old)
    need(not final.exists() and stage.is_dir(),"published partial")
    part = stage/r.FILES[0]
    before = part.read_bytes()
    part.write_bytes(bytes([before[0]^1])+before[1:])
    refuse(recover,"different partial record")
    part.write_bytes(before)
    with patch.object(r.time,"time",return_value=stop):
        refuse(recover,"stopped")
    need(not final.exists() and part.read_bytes()==before,"changed after expiry")
    race(root,meta,key)
    need(not stage.exists(),"staging remains")
    print("PASS three competing readers resumed one partial write and observed one directory")
    final.rename(root/"first-result")
    crash(root,meta,key,"first",old)
    need(not final.exists() and (stage/r.FILES[0]).is_file(),"early publication")
    crash(root,meta,key,"published",old)
    number = final.stat().st_ino
    payload = recover()
    need(number==final.stat().st_ino and r.sha(r.pack(payload))==meta["public"],"republication")
    corrupt()
    extra = final/"public.sqlite-wal"
    r.exclusive(extra,b"")
    refuse(recover,"unexpected files")
    extra.unlink()
    claim = final/r.FILES[-1]
    original_claim = claim.read_bytes()
    claim.write_bytes(original_claim+b"x")
    refuse(recover,"store changed")
    claim.write_bytes(original_claim)
    moved = root/"retained-claim"
    claim.rename(moved)
    claim.symlink_to(moved)
    refuse(recover,"private file required")
    claim.unlink()
    moved.rename(claim)
    os.link(claim,moved)
    refuse(recover,"private file required")
    moved.unlink()
    claim.chmod(0o640)
    refuse(recover,"not private")
    claim.chmod(0o600)
    print("PASS lost acknowledgement returned identical H7. Corrupt backup, expiry, sidecar, wrong claim and link refused")
    root.chmod(0o750)
    try:
        refuse(lambda:r.advance(root,meta,payload),"not private")
    finally:
        root.chmod(0o700)
    r.exclusive(root/"incoming",b"1")
    r.advance(root,meta,payload)
    refuse(recover,"stale restore")
    refuse(lambda:r.advance(root,meta,payload),"stale restore")
    need((root/"epoch").read_bytes()==b"1" and not (root/"incoming").exists(),"epoch")
    need(not list(root.glob("spent-*")) and time.time()<stop,"late or signed")
    # Attempt witness recovery after the wrapping file became shared.
    name = r.W[0]
    def vote():
        r.witness(root,meta,name,keys[name],1,payload,int(time.time()),None)
    wrapped = root/"backup"/name
    os.link(wrapped,root/"extra-link")
    refuse(vote,"private file required")
    (root/"extra-link").unlink()
    need(not list(root.glob("spent-*")),"bad path consumed a claim")
    print("PASS retained source, shared root and linked witness backup refused before use")
    # Keep a real guard locked. Inject STOP only after the other open file
    # description has actually attempted the non-blocking acquisition.
    guard = root/"guard"
    number = guard.stat().st_ino
    with guard.open("rb") as holder:
        r.fcntl.flock(holder,r.fcntl.LOCK_EX)
        def request_stop(_):
            r.exclusive(root/"STOP",b"")
        with patch.object(r.time,"sleep",side_effect=request_stop) as wait:
            refuse(recover,"stopped")
            wait.assert_called_once_with(.05)
        refuse(lambda:r.advance(root,meta,payload),"stopped")
        need(r.run_one(r.witness,root,meta,name,keys[name],1,payload,int(time.time()))=="stopped",
             "waiting witness ignored STOP")
        need(guard.stat().st_ino==number and not list(root.glob("spent-*")),"guard bypass")
    print("PASS STOP interrupted a live guard wait without replacing the guard or claiming a vote")
    refuse(recover,"stopped")
    print("PASS retained epoch transition consumed once. STOP closed. No replacement signatures or live data")


if __name__=="__main__":
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(sys.argv[1]).resolve(strict=True),Path(sys.argv[2]).resolve(strict=True),Path(tmp))
