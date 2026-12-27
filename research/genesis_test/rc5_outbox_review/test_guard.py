"""Disposable Linux trial with native certificates and a local recording sink."""
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import multiprocessing as mp
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import unittest

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet_app import WalletApplication
from cryptogenesis.wallet_local import LocalWalletState
from cryptogenesis.wallet_sdk import certify
from cryptogenesis.wallet_storage import private_lock
from qualification.wallet_journey import StandardCrypto, StandardNativeLedger, SealingFixture, verify_certified
from cryptogenesis.wallet_outbox import slots


def crash(path, chain, item, after):
    with private_lock(path/"instance.lock"):
        link = os.link
        def interrupt(*args):
            if after:
                link(*args)
            os._exit(73)
        os.link = interrupt
        LocalWalletState(path/"local-state").stage(chain, item)


def network(n):
    crypto = StandardCrypto()
    seats = tuple("validator-"+str(i) for i in range(n))
    governors = tuple("gov-"+str(i) for i in range(n))
    accounts = ("treasury", "recipient", *("actor-"+str(i) for i in range(10)))
    keys = {k:wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for k in seats+governors+accounts}
    def policy(k):
        return ledger.make_policy(keys[k].values())
    g = ledger.make_genesis(
        {k:dict(balance=1000 if k.startswith("actor-") else 0, policy=policy(k)) for k in accounts},
        {k:policy(k) for k in seats}, name="Valueless TEST outbox "+str(n), pq_only=True,
        validator_replacement=True, native_rounds=True, sustained_rounds=True,
        governors={k:policy(k) for k in governors},
        native_fees=dict(collector="treasury", transfer=9, registration=14))
    head = StandardNativeLedger(g,crypto)
    return SealingFixture(head,seats,keys)


def signed(net, actor, amount=7):
    body = net.ledger.transaction("transfer",actor,dict(to="recipient",amount=amount))
    return ledger.envelope(body,signatures=wallet.sign_message(net.ledger.crypto,net.keys[actor],ledger.tx_message(body)))


def request(item):
    return {"envelope":canonical(item).decode("ascii")}


class Sink:
    def __init__(self):
        self.calls = []

    def submit(self,item):
        self.calls.append(transaction_id(item))
        raise OSError("disposable lost acknowledgement")


def application(root,net,sink):
    history = SimpleNamespace(ledger=lambda:net.ledger,
        receipt=lambda i:certify([s["native_block"] for s in net.seals],i))
    return WalletApplication(history,SimpleNamespace(root=root),sink)


class TestRecovery(unittest.TestCase):
    def test_native(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            self.trial(root,4)
            self.trial(root,7)

    def trial(self,root,n):
        net = network(n)
        start = net.ledger
        chain = start.chain_id
        sink = Sink()
        app = application(root,net,sink)
        ctx = mp.get_context("spawn")
        folder = app.local._network(chain)/"pending"
        expected = {}
        for i in range(8):
            actor = "actor-"+str(i)
            item = signed(net,actor)
            after = bool(i%2)
            child = ctx.Process(target=crash,args=(root,chain,item,after))
            child.start()
            child.join(30)
            self.assertEqual(child.exitcode,73)
            identity = transaction_id(item)
            expected[identity] = ("linked" if after else "staged", item)
        self.assertEqual(len(app.local.pending(chain)),4)
        self.assertEqual(set(app._outbox_ids(chain)),set(expected))
        self.assertEqual(len(expected),8)
        before = {p.name:p.read_bytes() for p in folder.iterdir()}
        with private_lock(root/"instance.lock"):
            for ident,(location,item) in expected.items():
                self.assertEqual(app.inspect_original(ident).location,location)
                with self.assertRaises(ValueError):
                    app.routes["submit"](request(item))
                rival = signed(net,item["body"]["actor"],8)
                with self.assertRaises(ValueError):
                    app.submit(request(rival))
                for route in ("retry","forget"):
                    with self.assertRaises(ValueError):
                        app.routes[route]({"id":ident})
            self.assertEqual(sink.calls,[])
            self.assertEqual(before,{p.name:p.read_bytes() for p in folder.iterdir()})
            with self.assertRaises(ValueError):
                app.inspect_original("0"*64)
            # An unrelated actor remains usable. A lost response is not a receipt.
            fresh = signed(net,"actor-8")
            txid = transaction_id(fresh)
            self.assertEqual(app.submit(request(fresh)),{"id":txid,"delivery":"unknown"})
            with self.assertRaises(ValueError):
                app.retry({"id":txid})
            with self.assertRaises(ValueError):
                app.forget({"id":txid})
            # Neither a gateway response nor a different chain's receipt can release a hold.
            original = app.history.receipt
            for wrong in (dict(id=txid, chain_id="other", state="verified"),
                          dict(id="0"*64, chain_id=chain, state="verified"),
                          dict(id=txid, chain_id=chain, state="queued")):
                app.history.receipt = lambda identity: wrong
                for route in ("retry","forget"):
                    with self.assertRaises(ValueError):
                        app.routes[route]({"id":txid})
                self.assertEqual(sink.calls,[txid])
            app.history.receipt = original
            # The only admission is explicit and local to the disposable fixture.
            net.include(fresh)
            replay = verify_certified(start,net.seals[-1])
            self.assertEqual(replay.tip,net.ledger.tip)
            self.assertEqual(sum(a["balance"] for a in replay.state["accounts"].values()),10000)
            self.assertEqual(app.retry({"id":txid}),{"id":txid,"delivery":"verified"})
            self.assertEqual(sink.calls,[txid])
            self.assertEqual(app.inspect_original(txid).location,"pending")
            for name,raw in before.items():
                self.assertEqual((folder/name).read_bytes(),raw)
            print("PASS",n,"validators, 8 recovered, 16 submissions held, 1 delivery, 1 native receipt")
            self.refusals(root,app,folder,net,txid,sink)
            self.race(app,net,sink)
            self.full(net,app,folder,sink)
            self.assertEqual(app.forget({"id":txid}), {"id":txid})
            self.assertNotIn(txid,app._outbox_ids(chain))
            for name, raw in before.items():
                self.assertEqual((folder/name).read_bytes(),raw)

    def race(self,app,net,sink):
        # Both authentic intents have the same actor and nonce, different amounts.
        first, second = (signed(net,"actor-9",a) for a in (3,4))
        start = Barrier(12,timeout=20)
        def publish(item):
            start.wait()
            try:
                return app.routes["submit"](request(item))["delivery"]
            except ValueError:
                return "held"
        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(publish,[first,second]*6))
        self.assertEqual(sorted(results),["held"]*11+["unknown"])
        self.assertEqual(len(sink.calls),2)
        self.assertIn(sink.calls[-1],{transaction_id(first),transaction_id(second)})
        for item in (first,second):
            with self.assertRaises(ValueError):
                app.submit(request(item))
        self.assertEqual(len(sink.calls),2)
        print("PASS 12 contenders, 1 local delivery, 11 held, both repeats held")

    def full(self,net,app,folder,sink):
        # Additional local queue entries exercise the inventory limit only.
        # They are never presented as authentic signatures or payments.
        for i in range(118):
            item = ledger.envelope(dict(chain_id=net.ledger.chain_id,kind="transfer",
                                        actor="capacity-"+str(i),nonce=0,payload={}))
            wallet.write_json(folder/(".cryptogenesis-capacity"+str(i)),item)
        fresh = signed(net,"actor-8")
        from cryptogenesis.certified_time import preview_at_head
        preview_at_head(net.ledger,[fresh])
        with self.assertRaises(ValueError):
            app.submit(request(fresh))
        self.assertEqual(len(sink.calls),2)
        self.assertEqual(app.inspect_original(sink.calls[0]).location,"pending")
        print("PASS 128-slot capacity includes staged records and counts hard links once")

    def refusals(self,root,app,folder,net,txid,sink):
        proposal = request(signed(net,"actor-9"))
        path = folder/(txid+".json")
        test = folder/".cryptogenesis-test"
        def reject():
            with self.assertRaises((ValueError,OSError)):
                app.submit(proposal)
            self.assertEqual(sink.calls,[txid])
        with private_lock(app.local.root/"outbox.lock"):
            reject()
        test.symlink_to(path)
        reject()
        test.unlink()
        os.mkfifo(test,0o600)
        reject()
        test.unlink()
        outside = root/"outside"
        os.link(path,outside)
        reject()
        outside.unlink()
        for raw in (b"{",b"{}\n",path.read_bytes(),path.read_bytes()+b"\n"):
            test.write_bytes(raw)
            reject()
            test.unlink()
        path.chmod(0o644)
        reject()
        path.chmod(0o600)
        other = signed(net,"actor-9")
        other["body"]["chain_id"]="unrelated"
        wallet.write_json(test,other)
        reject()
        test.unlink()
        self.assertEqual(len(sink.calls),1)

    def test_sponsor_conflict(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            sink = Sink()
            ledger_view = SimpleNamespace(chain_id="fixture", genesis={})
            app = WalletApplication(SimpleNamespace(ledger=lambda:ledger_view),SimpleNamespace(root=root),sink)
            item = ledger.envelope(dict(chain_id="fixture",kind="transfer",actor="payer",nonce=1,
                                  payload=dict(fee_sponsor=dict(account="sponsor",nonce=3))))
            folder = app.local._network("fixture")/"pending"
            folder.mkdir(mode=0o700,parents=True)
            wallet.write_json(folder/".cryptogenesis-unknown",item)
            peer = ledger.envelope(dict(chain_id="fixture",kind="transfer",actor="sponsor",nonce=3,payload={}))
            with self.assertRaisesRegex(ValueError,"retained payment"):
                app.submit(request(peer))
            self.assertFalse(sink.calls)

    def test_sponsor_slot(self):
        item = ledger.envelope(dict(chain_id="fixture",kind="transfer",actor="payer",nonce=1,
                              payload=dict(fee_sponsor=dict(account="sponsor",nonce=3))))
        self.assertEqual(slots(item,"fixture"),{("payer",1),("sponsor",3)})


if __name__=="__main__":
    os.umask(0o077)
    unittest.main()
