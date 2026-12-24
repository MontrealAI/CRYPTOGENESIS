"""First public window only. Transfer the fixed key-free H5 archive before OPEN."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from community_h5_policy import check, scope_for, validate_head
from community_owner_pipe import encode, parse
from recover_h5 import ARCHIVE, recover

CHUNK = 1 << 20


def manifest(window, size):
    check(type(size) is int and 0 < size < 8 << 20)
    return dict(schema="community-h5-bootstrap/1", run=window.run, stop=window.stop,
                length=size, sha256=ARCHIVE)


def send_floor(stream, window, path):
    window.guard()
    check(not path.is_symlink() and path.is_file() and path.stat().st_size < 8 << 20)
    raw=path.read_bytes()
    check(sha256(raw).hexdigest()==ARCHIVE)
    header=encode(manifest(window,len(raw)))
    stream.write(header)
    for pos in range(0,len(raw),CHUNK):
        window.guard()
        stream.write(raw[pos:pos+CHUNK])
    check(stream.read(64)==sha256(header+raw).hexdigest().encode())
    window.guard()


def receive_floor(stream, window, stage):
    window.guard()
    header=stream.read(512)
    size=parse(header)["length"]
    check(header==encode(manifest(window,size)))
    raw=bytearray()
    while len(raw)<size:
        window.guard()
        n=min(CHUNK,size-len(raw))
        chunk=stream.read(n)
        check(len(chunk)==n)
        raw.extend(chunk)
    check(sha256(raw).hexdigest()==ARCHIVE)
    with TemporaryDirectory(dir=stage) as tmp:
        path=Path(tmp)/"floor.tgz"
        with path.open("xb") as f:
            f.write(raw)
        profile,rows=recover(path)
    window.guard()
    stream.write(sha256(header+raw).hexdigest().encode())
    return profile,rows


def initial(stream, window, stage):
    from qualification.unified_rules import StandardNativeLedger
    from qualification.unified_network import verify_certified
    from cryptogenesis.crypto import OpenSSLCrypto
    profile,rows=receive_floor(stream,window,stage)
    backend=OpenSSLCrypto()
    head=StandardNativeLedger(profile["genesis"],backend)
    for seal,cp in rows:
        window.guard()
        head=verify_certified(head,seal)
        stmt=cp["statement"]
        check((head.height,head.tip,head.state_commitment())==
              (stmt["height"],stmt["block_id"],stmt["state_root"]))
    check(head.height==5 and head.state["accounts"]["sponsor"]["nonce"]==2)
    validate_head(head)
    window.guard()
    return dict(head=head,profile=profile,checkpoint=rows[-1][1],backend=backend,
                scope=scope_for(head.chain_id,head.tip,profile["pin"])),rows
