"""Synthetic, isolated encrypted snapshot drill. No external input or live keys."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3, os, hashlib
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag

def drill():
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'original'
        db=sqlite3.connect(path)
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('CREATE TABLE grants(id TEXT PRIMARY KEY, receipt TEXT UNIQUE NOT NULL)')
        db.execute("INSERT INTO grants VALUES ('fixture','dummy')")
        db.commit()
        snapshot=sqlite3.connect(':memory:')
        db.backup(snapshot)
        db.close()
        data=snapshot.serialize()
        snapshot.close()
        key=AESGCM.generate_key(bit_length=256)
        nonce=os.urandom(12)
        context=b'synthetic-only/v1/community-00001'
        blob=AESGCM(key).encrypt(nonce,data,context)
        pin=hashlib.sha256(data).digest()
        path.unlink()
        for obj,aad in [(blob,context+b'other'),(blob[:-1]+bytes([blob[-1]^1]),context)]:
            try: AESGCM(key).decrypt(nonce,obj,aad)
            except InvalidTag: continue
            raise RuntimeError('invalid archive accepted')
        recovered=AESGCM(key).decrypt(nonce,blob,context)
        if hashlib.sha256(recovered).digest()!=pin: raise RuntimeError('restore')
        dest=Path(tmp)/'recovered'
        dest.write_bytes(recovered)
        db=sqlite3.connect(dest)
        try:
            if db.execute('pragma integrity_check').fetchone()!=('ok',): raise RuntimeError('integrity')
            if db.execute('select * from grants').fetchall()!=[('fixture','dummy')]: raise RuntimeError('receipt')
            try: db.execute("INSERT INTO grants VALUES ('fixture','other')")
            except sqlite3.IntegrityError: pass
            else: raise RuntimeError('duplicate')
        finally: db.close()

if __name__=='__main__':
    drill()
    print('SYNTHETIC ONLY | encrypted SQLite restore, context, tamper and duplicate checks passed')
