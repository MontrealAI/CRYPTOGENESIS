"""Use the pinned RC7 three-node private Kubo transport on public TEST seals."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from cryptogenesis.codec import loads
from cryptogenesis.wallet_sdk import certify
from qualification.native_history import NativeHistory, seal_reader
from research.genesis_test.constitutional_testnet.native_ipfs import sha, transport
from .export import snapshot
from .observer import authenticate, read
from .routes import require


def replicate(db, profile, binary, receipt):
    with TemporaryDirectory() as d:
        root = Path(d)
        public, fetched = root / "public", root / "retrieved"
        snapshot(db, public)
        files = {str(path.relative_to(public)): (path.stat().st_size, sha(path))
                 for path in public.rglob("*.json")}
        cid, version = transport(SimpleNamespace(ipfs=binary, timeout=60), root, public, files, fetched)
        head = loads((fetched / "head.json").read_bytes())
        anchor, keys = authenticate(profile, head["checkpoint"], read(db, "checkpoint"))
        with closing(NativeHistory(profile["genesis"], profile["chain_id"], seal_reader(fetched / "seals"),
                                   witness_keys=keys)) as reader:
            reader.advance(anchor["height"], anchor["block_id"])
            require(reader.ledger.state_commitment() == anchor["state_root"], "witness state")
            reader.advance(head["height"], head["tip"])
            require(head["tip"] == read(db, "head")["tip"] and certify(reader.blocks, receipt), "IPFS replay")
            return dict(cid=cid, kubo=version, height=head["height"], origin_removed=not public.exists())
