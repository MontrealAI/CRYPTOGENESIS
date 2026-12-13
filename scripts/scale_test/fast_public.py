"""Worker-local TEST acceleration. No changes to signer or certificate policy."""
from contextlib import contextmanager
from copy import deepcopy
from functools import lru_cache
from hashlib import sha384, sha3_384, sha256
import importlib.util
from pathlib import Path
from subprocess import run
import sys
import sysconfig
from tempfile import TemporaryDirectory
from cryptogenesis import codec, ledger

SOURCE=Path(__file__).with_name("public_json.c")
CANON=codec.canonical
BLOCK=ledger.block_id


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def compile_local():
    require(sys.implementation.name=="cpython" and sys.version_info[:2]==(3,12)
            and (codec.MAX_DEPTH,codec.MAX_ITEMS,codec.MAX_STRING,codec.MAX_INT)==
            (24,20000,262144,2**63-1),"unsupported installed codec")
    # The module is built once before the private launcher forks, with no
    # input supplied by workers. Never import an existing binary from PATH.
    with TemporaryDirectory(dir="/tmp") as tmp:
        path=Path(tmp)/"_public_json.so"
        run(["/usr/bin/cc","-std=c11","-O3","-fPIC","-shared","-Wall","-Werror",
             "-I"+sysconfig.get_path("include"),str(SOURCE),"-o",str(path)],check=True)
        spec=importlib.util.spec_from_file_location("_public_json",path)
        native=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(native)
        native.build=sha256(path.read_bytes()).hexdigest()
        return native


@contextmanager
def installed(native,*,audit=False):
    stats=dict(canonical=0,clones=0,blocks=0)
    def encode(value,*,max_bytes=codec.MAX_BYTES):
        if type(max_bytes) is not int or not 0<max_bytes<=sys.maxsize:
            return CANON(value,max_bytes=max_bytes)
        raw=native.wire(value,max_bytes)
        if raw is NotImplemented:
            return CANON(value,max_bytes=max_bytes)
        if audit:
            require(raw==CANON(value,max_bytes=max_bytes),"canonical byte mismatch")
            stats["canonical"]+=1
        return raw

    def clone(value,*args,**kwargs):
        if args or kwargs:
            return deepcopy(value,*args,**kwargs)
        out=native.clone(value)
        if out is NotImplemented:
            return deepcopy(value)
        if audit:
            require(out==deepcopy(value),"copy mismatch")
            stats["clones"]+=1
        return out

    @lru_cache(maxsize=1)
    def digest(raw):
        # Same two domain-separated hashes. The key consists of the entire
        # revalidated immutable encoding. Never key on identity or height.
        payload=b"CRYPTOGENESIS/digest/v1\x00block\x00"+raw
        return sha384(payload).hexdigest()+":"+sha3_384(payload).hexdigest()

    def block(body):
        result=digest(encode(body))
        if audit:
            require(result==BLOCK(body),"block hash mismatch")
            stats["blocks"]+=1
        return result

    # Import paths in the application are both direct and module-qualified.
    # Patch only exact installed aliases and only for this worker lifetime.
    restore=[]
    try:
        for name,mod in tuple(sys.modules.items()):
            if mod is None or not name.startswith(("cryptogenesis.","qualification.")):
                continue
            for key,old,new in (("canonical",CANON,encode),("block_id",BLOCK,block),
                                ("deepcopy",deepcopy,clone)):
                if vars(mod).get(key) is old:
                    restore.append((mod,key,old))
                    setattr(mod,key,new)
        yield stats
    finally:
        for mod,key,old in reversed(restore):
            setattr(mod,key,old)
        digest.cache_clear()
