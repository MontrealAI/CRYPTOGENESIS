"""Exercise #385 with independently signed, competing fee reservations."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.certified_time import preview_at_head
from cryptogenesis.sdk import transfer_payload
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet_storage import private_lock
from qualification.wallet_journey import SealingFixture, StandardCrypto, StandardNativeLedger, verify_certified
from test_guard import application, Sink, request


def exercise(root, count):
    backend = StandardCrypto()
    seats = [f"seat-{i}" for i in range(count)]
    governors = [f"governor-{i}" for i in range(count)]
    actors = [f"visitor-{i}" for i in range(12)]
    accounts = actors + ["fees", "recipient", "sponsor", "second"]
    keys = {n: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for n in seats + governors + accounts}

    def policy(n):
        return ledger.make_policy(keys[n].values())

    balances = {a: 500 for a in actors}
    balances.update(sponsor=2000, second=2000)
    genesis = ledger.make_genesis(
        {n: dict(balance=balances.get(n, 0), policy=policy(n)) for n in accounts},
        {n: policy(n) for n in seats}, name="TEST shared fees", pq_only=True, native_rounds=True,
        validator_replacement=True, sustained_rounds=True, governors={n: policy(n) for n in governors},
        native_asset=dict(symbol="TEST", decimals=0),
        native_fees=dict(collector="fees", transfer=9, registration=14, sponsorship=ledger.FEE_SPONSORSHIP))
    initial = StandardNativeLedger(genesis, backend)
    net = SealingFixture(initial, seats, keys)

    def transfer(actor, payer):
        payload = transfer_payload(initial, "recipient", 7, fee_sponsor=payer)
        body = initial.transaction("transfer", actor, payload)
        item = ledger.envelope(body, wallet.sign_message(backend, keys[actor], ledger.tx_message(body)),
                               wallet.sign_message(backend, keys[payer], ledger.fee_sponsor_message(body)))
        preview_at_head(initial, [item])
        return item

    items = [transfer(n, "sponsor") for n in actors]
    sink = Sink()
    app = application(root, net, sink)
    gate = Barrier(len(items))

    def attempt(item):
        gate.wait(timeout=30)
        try:
            result = app.submit(request(item))
        except ValueError:
            return "held"
        assert result["id"] == transaction_id(item) and result["delivery"] == "unknown"
        return "dispatched"

    def refuse(client, item):
        try:
            client.submit(request(item))
        except ValueError:
            return
        raise AssertionError("competing sponsor or sender slot reached the sink")

    with private_lock(root / "instance.lock"):
        with ThreadPoolExecutor(max_workers=len(items)) as pool:
            results = list(pool.map(attempt, items))
        assert results.count("held") == 11 and results.count("dispatched") == len(sink.calls) == 1
        winner = results.index("dispatched")
        first, actor = items[winner], actors[winner]
        assert sink.calls == [transaction_id(first)]
        other = actors[(winner + 1) % len(actors)]
        # Model the two interruption layouts in a NEW, private copy. Keep the
        # original named evidence in place throughout the remainder of the trial.
        frozen = root / "complement"
        frozen.mkdir(mode=0o700)
        fresh = application(frozen, net, sink)
        folder = fresh.local._network(initial.chain_id) / "pending"
        folder.parent.mkdir(mode=0o700)
        folder.mkdir(mode=0o700)
        stage = folder / ".cryptogenesis-abc12345"
        wallet.write_json(stage, first)
        if count == 7:
            os.link(stage, folder / (transaction_id(first) + ".json"))
        # Retry after the race to distinguish a real reservation from lock contention.
        with private_lock(frozen / "instance.lock"):
            for held in (app, fresh):
                for item in items:
                    refuse(held, item)
                refuse(held, transfer("sponsor", "second"))
                refuse(held, transfer(other, actor))
                refuse(held, transfer(actor, "second"))
        assert stage.read_bytes() == canonical(first) + b"\n"
        assert len(sink.calls) == 1
        second = transfer(other, "second")
        assert app.submit(request(second))["delivery"] == "unknown"
        net.include(first)
        net.include(second)
        for item in (first, second):
            identity = transaction_id(item)
            assert app.submit(request(item)) == {"id": identity, "delivery": "verified"}
        assert len(sink.calls) == 2
        replay = initial
        for seal in net.seals:
            replay = verify_certified(replay, seal)
        assert replay.height == 2 and replay.tip == net.ledger.tip
        state = replay.state["accounts"]
        assert state["fees"]["balance"] == 18 and state["recipient"]["balance"] == 14
        assert all(state[p]["balance"] == 1991 and state[p]["nonce"] == 1 for p in ("sponsor", "second"))
        assert sum(entry["balance"] for entry in state.values()) == 10000
        print(f"PASS {count} validators, 12 senders, 1 race winner, 11 held, 30 follow-up refusals, "
              "disjoint second sponsor accepted, two exact verified replies, 10000 TEST")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        for n in (4, 7):
            root = Path(directory) / str(n)
            root.mkdir(mode=0o700)
            exercise(root, n)
