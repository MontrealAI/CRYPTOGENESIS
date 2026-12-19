"""Export a closed public-only Archive copy with independent chain and tip pins."""
from pathlib import Path
import hashlib
import json
import os
import sqlite3
import sys
from contextlib import closing
sys.path.insert(0, str(Path(__file__).resolve().parent))
from observe import Archive, raw, require
from tempfile import TemporaryDirectory


def export(snapshot, expected, destination):
    require(snapshot.is_file() and not snapshot.is_symlink())
    require(not any(Path(str(snapshot)+s).exists() for s in ('-wal','-journal')))
    require(expected.is_file() and expected.stat().st_size < 4194304)
    document = expected.read_bytes()
    spec = json.loads(document)
    require(set(spec) == {'profile','pins','target'} and 1 <= spec['target']['height'] <= 4096)
    destination.mkdir(mode=0o700)
    with TemporaryDirectory(dir=destination) as temporary, closing(sqlite3.connect(
            snapshot.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
        db.execute('pragma trusted_schema=OFF')
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 9 << 20)
        with closing(Archive(Path(temporary)/'verify',spec['profile'],spec['pins'],None,
                             budget=512 << 20,reserve=1 << 30)) as verified:
            rows=Path(temporary)/'rows'
            rows.mkdir()
            for height,data in db.execute('select h,data from proofs where h <= ? order by h',
                                          (spec['target']['height'],)):
                require(height == verified.chain.height+1)
                verified.append(data)
                (rows/str(height)).write_bytes(data)
            require(verified.floor() == spec['target'])
            rows.rename(destination/'rows')
    (destination/'binding.json').write_bytes(document)
    print('Verified public export / Export public vérifié', hashlib.sha256(document).hexdigest())


if __name__ == '__main__':
    os.umask(0o077)
    export(*map(Path,sys.argv[1:]))
