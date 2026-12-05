"""Rehearse an interrupted RC.9 public backup and cold recovery."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
import os
import selectors
from subprocess import PIPE, Popen, run
import sys
from time import perf_counter

from cryptogenesis.ledger import block_id
from cryptogenesis.node import Store
from cryptogenesis.wallet import read_json
from qualification.testnet_history_ops import BACKUP_WORKSPACE, load_pin, snapshot
from qualification.unified_network import StandardCrypto

WORK = Path.cwd()
assert Path(sys.modules["qualification.testnet_history_ops"].__file__).is_relative_to(WORK/"installed")
OPS = str(WORK/"testnet_history_ops.py")
ABORT = """from pathlib import Path
import sys
from cryptogenesis.wallet import read_json
from qualification import testnet_history_ops as ops
from qualification.native_history import seal_reader
genesis, seals, pin, archive = map(Path, sys.argv[1:])
write = ops.write
def suspend(path, value):
    if path.name == '00000008.json':
        print('STAGED_PREFIX_BEFORE_PUBLICATION', flush=True)
        from time import sleep
        sleep(35)
    write(path, value)
ops.write = suspend
ops.backup(read_json(genesis), seal_reader(seals), ops.load_pin(pin), archive)
"""

def persist(path, payload):
    path.write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n")

def operation(action, arguments):
    began = perf_counter()
    result = run([sys.executable,"-B",OPS,action,*map(str,arguments)],check=True,capture_output=True,
                 text=True,timeout=85)
    return json.loads(result.stdout), round((perf_counter()-began)*1000)

def exercise(site):
    lab = WORK/site
    genesis, seals, archive = lab/"genesis/genesis.json", lab/"seals", lab/"archive"
    pub = read_json(lab/"report.json")
    terminal = {key:pub[key] for key in ("chain_id","height","tip")}
    head_file=lab/"head.json"
    persist(head_file, terminal)
    prefix = {**terminal, "height":7,
              "tip":block_id(read_json(seals/"00000007.json")["native_block"]["body"])}
    prefix_file=lab/"prefix.json"
    persist(prefix_file, prefix)
    arguments = ["--genesis",genesis,"--seals",seals,"--archive-root",archive]
    start, pre_ms=operation("backup",[*arguments,"--pin",prefix_file])
    assert start["verified_checkpoint"]==prefix
    first = snapshot(archive,prefix)/"seals/00000001.json"
    inode, original = first.stat().st_ino, sha256(first.read_bytes()).hexdigest()

    for _ in range(2):
        child = Popen([sys.executable,"-B","-c",ABORT,str(genesis),str(seals),str(head_file),str(archive)],
                      stdout=PIPE,stderr=PIPE,text=True)
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(child.stdout, selectors.EVENT_READ)
                if not selector.select(15):
                    raise RuntimeError("interruption barrier timed out")
                if child.stdout.readline().strip()!="STAGED_PREFIX_BEFORE_PUBLICATION":
                    raise RuntimeError("interruption barrier not reached")
            child.kill()
            assert child.wait(timeout=5)==-9
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)
            child.stdout.close()
            child.stderr.close()

        assert (archive/BACKUP_WORKSPACE).is_dir()
        assert not list(archive.glob("staging-*"))

    assert not snapshot(archive,terminal).exists()
    assert load_pin(snapshot(archive,prefix)/"checkpoint.json")==prefix
    orphaned = [archive/BACKUP_WORKSPACE] if (archive/BACKUP_WORKSPACE).is_dir() else []
    assert len(orphaned)==1

    verified, backup_ms = operation("backup",[*arguments,"--pin",head_file])
    assert verified["verified_checkpoint"]==terminal
    assert not (archive/BACKUP_WORKSPACE).exists()
    assert first.stat().st_ino==inode and sha256(first.read_bytes()).hexdigest()==original
    assert (snapshot(archive,terminal)/"seals/00000001.json").stat().st_ino==inode
    assert len([p for p in archive.glob("height-*")])==2
    cold_archive=lab/"cold-medium"
    from shutil import copytree
    copytree(snapshot(archive,terminal), cold_archive/snapshot(archive,terminal).name)
    cold_seal=snapshot(cold_archive,terminal)/"seals/00000001.json"
    assert cold_seal.stat().st_ino!=inode
    observer=lab/"cold-observer"
    receipt, recovery_ms = operation("recover",["--archive-root",cold_archive,"--pin",head_file,"--observer",observer])
    assert receipt["verified_checkpoint"]==terminal
    restored=Store(observer, read_json(genesis), crypto=StandardCrypto())
    try:
        assert restored.validator is None
        assert restored.ledger.height==terminal["height"] and restored.ledger.tip==terminal["tip"]
        total=sum(a["balance"] for a in restored.ledger.state["accounts"].values())
        assert total==5000
    finally:
        restored.close()
    return {"validators":pub["validators"],"checkpoint":terminal,"backup_prefix":prefix,
            "recovery_ms":recovery_ms,"first_backup_ms":pre_ms,"resume_backup_ms":backup_ms,
            "interruption_published_partial_checkpoint":False,"prefix_inode_and_hash_preserved":True,
            "fresh_archive_copy_has_separate_inode":True,"restored_total":total,"restored_store_has_signer":False,
            "remaining_unpublished_workspaces_after_success":0,"largest_interrupted_workspace_count":len(orphaned),"interrupted_processes":2}

with ThreadPoolExecutor(max_workers=2) as pool:
    result=list(pool.map(exercise,["four","seven"]))
receipt={"format":"sovereign.candidate.operator-interrupted-backup-readback.v1",
         "source":"55a7f83e281cb29c347ad57922b2d7c47cd85900","input_release_id":470385211,"results":result,
         "scope":"Candidate installed recovery against authenticated RC.9 fixtures on one Debian scratch filesystem. No systemd, live peer, separate administration or sustained-operation evidence."}
persist(WORK/"receipt.json",receipt)
print(json.dumps(receipt,sort_keys=True))
