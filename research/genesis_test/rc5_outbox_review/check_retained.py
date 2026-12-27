"""Read four pinned RC5 TEST histories into disposable Linux wallet directories.

Use the original GitHub Actions artifact ZIPs. No archive extraction, online
requests, signing, original outbox access, or non-test payments.
"""
from contextlib import ExitStack
from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from zipfile import ZipFile
import json
import os
import sys

from cryptogenesis import history, wallet
from cryptogenesis.codec import loads
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet_app import desktop_instance
from cryptogenesis.wallet_sdk import Vault, certify
from qualification.native_history import NativeHistory, StandardCrypto
from check_desktop import Recorder
from desktop import DesktopReview

SOURCE = "d37e36e4130af21227073d7869d2114cdccaa4ed"
INPUTS = (
    ("macOS ARM", 17950971963, "45c3474db60534d9838c8e592b904eb123d8be0ac5240395a6b0f68130d055b1"),
    ("macOS Intel attempt 2", 17952931896, "e695057cbd05d79b17334e15397374d875909a395fbd976edca1c567cb4d31b9"),
    ("Windows x64", 17950647544, "dbd41f42ff931dfe43105ee0e48325956b37ced27556ca0f34462b9bd2b49f28"),
    ("macOS Intel diagnostics only", 17951328721, "a9b2ce0ee4217fa1e42fd8053fcc61d252e922e36ac6fe2c5c4a164261161d1b"),
)


def refused(operation, request):
    try:
        operation(request)
    except ValueError:
        return
    raise AssertionError("expected a hold")


def exercise(root, directory):
    backend = StandardCrypto()
    vault = Vault(root / "vault", backend)
    sink = Recorder()
    chains, identifiers, snapshots = set(), set(), {}
    with desktop_instance(vault.root):
        for label, artifact, expected in INPUTS:
            with ExitStack() as resources:
                stream = resources.enter_context((directory / f"a{artifact}.zip").open("rb"))
                assert file_digest(stream, "sha256").hexdigest() == expected
                stream.seek(0)
                z = resources.enter_context(ZipFile(stream))
                assert len(z.namelist()) == len(set(z.namelist()))
                assert z.read("commit.txt").decode().strip() == SOURCE
                case = json.loads(z.read("journey/wallet-journey.json"))
                chain = case["source_chain"]
                assert chain not in chains
                chains.add(chain)

                def read(path):
                    return loads(z.read("journey/public/" + path))

                def seal(height):
                    return read(f"seals/{height:08d}.json")

                cp, policy = read("checkpoint.json"), read("witness-policy.json")
                anchor, keys = history.authenticate(policy, history.policy_digest(policy), cp,
                    at_unix=cp["statement"]["issued_at"], minimum_height=1, backend=backend)
                assert (anchor["height"], anchor["chain_id"]) == (1, chain)
                mirror = NativeHistory(read("genesis.json"), chain, seal, retain_blocks=False,
                                       backend=backend, witness_keys=keys)
                resources.callback(mirror.close)
                mirror.advance(1, anchor["block_id"], checkpoint=anchor)
                assert mirror.ledger.state_commitment() == anchor["state_root"]
                view = SimpleNamespace(chain_id=chain, ledger=lambda: mirror.ledger,
                                       receipt=lambda i: certify(mirror.blocks, i))
                app = DesktopReview(view, vault, sink)
                assert app.overview({"account": ""})["pending"] == []
                folder = app.local._network(chain) / "pending"
                ids = []
                for h in range(1, 7):
                    item, = seal(h)["native_block"]["body"]["transactions"]
                    identity = transaction_id(item)
                    ids.append(identity)
                    if h % 3 == 1:
                        wallet.write_json(folder / f".cryptogenesis-{h:08d}", item)
                    else:
                        app.local.stage(chain, item)
                        if h % 3 == 2:
                            os.link(folder / (identity + ".json"), folder / f".cryptogenesis-{h:08d}")
                assert ids[1:] == [case[k] for k in ("funded", "transferred", "rotated",
                                                       "recovery_prepared", "recovered")]
                assert len(set(ids)) == 6 and identifiers.isdisjoint(ids)
                assert app.overview({"account": ""})["pending"] == sorted(ids)
                snapshots.update({p: (p.stat().st_ino, p.stat().st_ctime_ns, p.read_bytes())
                                  for p in folder.iterdir()})
                for i in ids[1:]:
                    assert app.verify({"id": i, "chain_id": chain})["certificate"] is None
                    refused(app.retry, {"id": i})
                    refused(app.forget, {"id": i, "chain_id": chain})
                for other in identifiers:
                    assert app.verify({"id": other, "chain_id": chain})["certificate"] is None
                    refused(app.retry, {"id": other})
                mirror.advance(6, case["checkpoint"], checkpoint=anchor)
                for h, i in enumerate(ids, 1):
                    report = app.verify({"id": i, "chain_id": chain})
                    assert report["certificate"]["height"] == h
                    assert report["certificate"]["block_id"] == mirror.tip_at(h)
                    assert report["removable"] == (h % 3 == 0)
                    assert app.retry({"id": i}) == {"id": i, "delivery": "verified"}
                identifiers.update(ids)
                assert not sink.calls and not sink.queries
                print("PASS", label, artifact, "H1 held five unverified IDs, H6 matched all six receipts")
    assert len(chains) == 4 and len(identifiers) == 24 and len(snapshots) == 32
    assert all((p.stat().st_ino, p.stat().st_ctime_ns, p.read_bytes()) == before
               for p, before in snapshots.items())
    print("PASS four separate histories, 24 IDs, 32 unchanged names and no outbound calls")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    with TemporaryDirectory() as temp:
        exercise(Path(temp), Path(sys.argv[1]))
