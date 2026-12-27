"""Isolated full-queue compatibility with native signed TEST payments on two networks."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import os

from cryptogenesis import ledger, wallet
from cryptogenesis.certified_time import preview_at_head
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet_app import desktop_instance
from cryptogenesis.wallet_sdk import Vault, certify
from qualification.wallet_journey import SealingFixture, StandardCrypto, StandardNativeLedger, verify_certified
from check_desktop import Recorder
from desktop import DesktopReview
from test_guard import signed, request


def fixture(count, size):
    crypto = StandardCrypto()
    seats = tuple(f"validator-{i}" for i in range(count))
    governors = tuple(f"gov-{i}" for i in range(count))
    actors = tuple(f"actor-{i}" for i in range(size))
    owners = actors + ("recipient", "treasury")
    keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in seats + governors + owners}

    def policy(name):
        return ledger.make_policy(keys[name].values())

    genesis = ledger.make_genesis(
        {n: dict(balance=50 if n in actors else (10000 - size * 50 if n == "treasury" else 0),
                 policy = policy(n)) for n in owners},
        {k: policy(k) for k in seats}, name=f"Disposable capacity TEST {count}", pq_only=True,
        validator_replacement = True, native_rounds=True, sustained_rounds=True,
        governors = {k: policy(k) for k in governors},
        native_fees = dict(collector="treasury", transfer=9, registration=14))
    initial = StandardNativeLedger(genesis, crypto)
    return initial, SealingFixture(initial, seats, keys)


def refused(call, data):
    try:
        call(data)
    except ValueError:
        return
    raise AssertionError("expected refusal")


def stamp(p):
    st = p.stat()
    return st.st_ino, st.st_nlink, st.st_ctime_ns, sha256(p.read_bytes()).digest()


def exercise(root):
    primary, a = fixture(4, 130)
    other, b = fixture(7, 10)
    assert primary.chain_id != other.chain_id
    sink = Recorder()
    vault = Vault(root / "vault", primary.crypto)

    def open_wallet(net):
        history = SimpleNamespace(chain_id=net.ledger.chain_id, ledger=lambda: net.ledger,
            receipt = lambda i: certify([s["native_block"] for s in net.seals], i))
        return DesktopReview(history, vault, sink)

    with desktop_instance(vault.root):
        app = open_wallet(a)
        items = []
        folder = app.local._network(primary.chain_id) / "pending"
        for i in range(128):
            item = signed(a, f"actor-{i}")
            preview_at_head(primary, [item])
            items.append(item)
            if i % 3 == 1:
                wallet.write_json(folder / f".cryptogenesis-{i:08d}", item)
            else:
                ident = app.local.stage(primary.chain_id, item)
                if i % 3 == 2:
                    os.link(folder / (ident + ".json"), folder / f".cryptogenesis-{i:08d}")
        ids = list(map(transaction_id, items))
        assert len(set(ids)) == 128
        snapshot = {path: stamp(path) for path in folder.iterdir()}
        assert len(snapshot) == 170
        print("PASS 128 distinct signed and previewed TEST transfers, 43 named, 43 staged, 42 linked pairs")
    with desktop_instance(vault.root):
        app = open_wallet(a)
        report = app.overview({"account": ""})
        assert report["pending"] == sorted(ids)
        assert len(report["outbox_review"]["interrupted"]) == 85
        extra = signed(a, "actor-128")
        preview_at_head(primary, [extra])
        refused(app.submit, request(extra))
        assert not sink.calls
        # Identical account labels and nonces on a second pinned chain.
        secondary = open_wallet(b)
        fresh = signed(b, "actor-0")
        refused(secondary.submit, request(items[0]))
        refused(secondary.verify, {"id": ids[0], "chain_id": primary.chain_id})
        assert secondary.overview({"account": ""})["pending"] == []
        assert secondary.submit(request(fresh))["delivery"] == "unknown"
        b.include(fresh)
        assert secondary.retry({"id": transaction_id(fresh)})["delivery"] == "verified"
        assert {path: stamp(path) for path in folder.iterdir()} == snapshot
        print("PASS queue full, separate 7-seat chain with same actor and nonce still certified, wrong chain held")
        # Explicitly resolve the ordinary first ID, with no cleanup of other files.
        clear = {"id": ids[0], "chain_id": primary.chain_id}
        refused(app.forget, clear)
        a.include(items[0])
        assert app.verify(clear)["removable"]
        refused(app.submit, request(extra))
        assert app.forget(clear) == {"id": ids[0]}
        refused(app.retry, {"id": ids[0]})
        refused(app.submit, request(items[0]))
        refused(app.submit, request(signed(a, "actor-1", 8)))
        assert app.submit(request(extra))["delivery"] == "unknown"
        refused(app.submit, request(signed(a, "actor-129")))
        a.include(extra)
        assert app.retry({"id": transaction_id(extra)})["delivery"] == "verified"
        assert app.overview({"account": ""})["pending"] == sorted(ids[1:] + [transaction_id(extra)])
        assert secondary.overview({"account": ""})["pending"] == [transaction_id(fresh)]
        assert sink.calls == [transaction_id(fresh), transaction_id(extra)] and not sink.queries
        snapshot.pop(folder / (ids[0] + ".json"))
        assert len(snapshot) == 169
        assert all(stamp(path) == value for path, value in snapshot.items())
        for initial, net in ((primary, a), (other, b)):
            replay = initial
            for seal in net.seals:
                replay = verify_certified(replay, seal)
            assert replay.tip == net.ledger.tip
            assert sum(x['balance'] for x in replay.state['accounts'].values()) == 10000
        print("PASS one certified removal opened one slot, 169 preserved file names, 3 native receipts, 10000 TEST on each chain")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    os.umask(0o022)
    with TemporaryDirectory() as d:
        exercise(Path(d))
