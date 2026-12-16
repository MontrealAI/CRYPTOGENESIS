"""Cold, private copies of the TEST worker volume. Never copies signer or faucet key directories."""
import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import tempfile

from cryptogenesis import history_renewal as renewal, wallet
from cryptogenesis.wallet_storage import private_directory, sync_directory
from qualification.unified_network import StandardCrypto


def check(ok, message):
    if not ok:
        raise ValueError(message)


def tree_digest(root):
    result = hashlib.sha256()
    for path in sorted(root.rglob('*')):
        info = path.lstat()
        check(info.st_uid==os.getuid() and not info.st_mode & 0o077,'private worker files only')
        if stat.S_ISDIR(info.st_mode):
            continue
        check(stat.S_ISREG(info.st_mode) and info.st_nlink==1,'regular files only')
        with path.open('rb') as stream:
            value = hashlib.file_digest(stream,'sha256').digest()
        result.update(path.relative_to(root).as_posix().encode()+b'\0'+value)
    return result.hexdigest()


def cold(source, destination, binding, tip, expected, payments_only=False):
    private_directory(source,'private volume',create=False)
    parent = destination.parent.resolve(strict=True)
    private_directory(parent,'private destination parent',create=False)
    check(not destination.exists() and not destination.is_symlink() and
          not parent.is_relative_to(source.resolve()),'use a new, separate destination')
    with (source/'lock').open('r') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        check((source/'PAUSE').is_file(),'pause intake before backup')
        check(wallet.read_json(source/'identity.json')=={'binding':binding,'read_only':False},'binding')
        record = renewal._read_state(source/'trust'/renewal.STATE_NAME,StandardCrypto())
        renewal._verify_record_evidence(source/'trust',record,record['last_verified_at'],StandardCrypto())
        check(record['anchor']['block_id']==tip,'unexpected tip')
        if payments_only:
            check(not (source/'faucet').exists(),'unexpected sponsor state')
        for name in (['pool/pool.sqlite'] if payments_only else ['pool/pool.sqlite','faucet/enrollment.sqlite']):
            db = sqlite3.connect((source/name).as_uri()+'?mode=ro',uri=True)
            try:
                check(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'database')
                if name.startswith('pool/'):
                    check(not db.execute("SELECT 1 FROM envelopes WHERE state='queued'").fetchone(),'drain pending')
                    check(db.execute('SELECT height,tip FROM cursor').fetchone()==(record['anchor']['height'],tip),
                          'pending reconciliation')
            finally:
                db.close()
        digest = tree_digest(source)
        check(expected is None or digest==expected,'wrong cold digest')
        with tempfile.TemporaryDirectory(dir=parent) as temp:
            staged = Path(temp)/'copy'
            shutil.copytree(source,staged)
            check(tree_digest(staged)==digest==tree_digest(source),'copy mismatch')
            for path in staged.rglob('*'):
                if path.is_file():
                    with path.open('rb') as f:
                        os.fsync(f.fileno())
                else:
                    sync_directory(path)
            sync_directory(staged)
            staged.rename(destination)
            sync_directory(parent)
    return digest


if __name__=='__main__':
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('operation',choices=('backup','restore'))
    p.add_argument('source',type=Path)
    p.add_argument('destination',type=Path)
    p.add_argument('binding')
    p.add_argument('tip')
    p.add_argument('--payments-only',action='store_true')
    p.add_argument('--expected')
    args = p.parse_args()
    check(os.getuid()!=0 and args.source.is_absolute() and args.destination.is_absolute(),'private user, absolute paths')
    check(bool(args.expected)==(args.operation=='restore'),'restore needs external cold digest')
    print(cold(args.source,args.destination,args.binding,args.tip,args.expected,args.payments_only))
