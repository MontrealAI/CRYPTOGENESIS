"""One installed public verifier + keyless store. No signer, launch, or qualification."""
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import process_time_ns
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import measure_observer_pairs as source
from measure_observer_pairs import PIN, require, digest
import restart_probe as rp
from qualification import unified_network as un, proof_components as parts
from qualification.unified_rules import StandardNativeLedger
from cryptogenesis.crypto import OpenSSLCrypto


def extract(root, groups, dest):
    raw = (root/"inventory.json").read_bytes()
    ix = source.public_segments.entries(raw, PIN)
    stream = iter(source.blocks(groups))
    pending = b""
    for name,(length,pin) in [("inventory.json",(len(raw),PIN)),*ix.items()]:
        target = name.removeprefix("stage-250/native/")
        keep = name.startswith("stage-250/native/") and (target.startswith("seals/") or target=="genesis.json")
        data = bytearray()
        h = sha256()
        while length:
            if not pending:
                pending = next(stream)
            chunk, pending = pending[:length],pending[length:]
            h.update(chunk)
            length -= len(chunk)
            if keep:
                data.extend(chunk)
        require(h.hexdigest()==pin, "wrong member")
        if keep:
            path = dest/target
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("xb") as f:
                f.write(data)
    require(not pending and next(stream,None) is None,"trailing data")
    return ix


def run(root, groups):
    require(sys.flags.isolated and __debug__, "isolated TEST only")
    source.rotation_readback.install(root)
    lib = Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    counts = Counter()
    native = OpenSSLCrypto.verify
    def count(provider, algorithm, *args, **kwargs):
        counts[algorithm] += 1
        return native(provider, algorithm, *args, **kwargs)
    with TemporaryDirectory(dir="/tmp") as tmp:
        directory = Path(tmp)
        ix = extract(root,groups,directory)
        g = rp.wallet.read_json(directory/"genesis.json")
        require(g["native_asset"]["symbol"]=="TEST" and "financial_authority" not in g, "wrong genesis")
        path = "stage-250/native/local-runtime-samples.jsonl"
        require(digest(root/path)==ix[path][1], "wrong runtime")
        expected = [json.loads(line)["tip"] for line in (root/path).read_bytes().splitlines()]
        require(len(expected)==706, "wrong prefix")
        crypto = rp.component.ComponentCrypto(lib)
        rows = []
        with source.fast_public.installed(source.fast_public.compile_local()), patch.object(OpenSSLCrypto,"verify",count), \
                closing(rp.component.ComponentBlockStore(directory/"native",g,crypto=crypto)) as store:
            ledger = StandardNativeLedger(g,crypto)
            for height,tip in enumerate(expected,1):
                start = process_time_ns()
                backend = crypto.verification_backend_cpu_ns
                record = parts.load(directory/"seals"/f"{height:08d}","seal",parts.anchor(ledger))
                seal = record["seal"]
                loaded = process_time_ns()
                advanced = un.verify_certified(ledger,seal)
                verified = process_time_ns()
                block = seal["native_block"]
                store.commit(block)
                committed = process_time_ns()
                require(store.block(height)==block,"index readback differs")
                compared = process_time_ns()
                require(advanced.height==store.ledger.height==height and advanced.tip==store.ledger.tip==tip
                        and store.keys is None and store.validator is None,"public replay mismatch")
                rows.append([height,loaded-start,verified-loaded,committed-verified,compared-committed,
                             crypto.verification_backend_cpu_ns-backend])
                ledger = advanced
            require(set(counts)==set(parts.SUITES) and sum(counts.values())==
                    crypto.verification_calls-crypto.verification_cache_hits,"wrong native calls")
            return dict(source=digest(Path(__file__)),inventory=PIN,provider=digest(lib),
                        tip=ledger.tip, calls=crypto.verification_calls,hits=crypto.verification_cache_hits,
                        backend_calls=counts, columns=["height","load_ns","verify_ns","commit_ns","readback_ns",
                            "backend_ns_included"], rows=rows,dispatch=False,qualification_credit=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),list(map(Path,sys.argv[2:]))),sort_keys=True,separators=(",",":")))
