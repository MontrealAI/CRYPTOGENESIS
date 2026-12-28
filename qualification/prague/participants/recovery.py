"""Replay the certified A → B packet via two local admission servers, without keys."""
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from cryptogenesis import ledger, submission, wallet, wallet_sdk
from cryptogenesis.codec import canonical
from cryptogenesis.wallet_app import WalletApplication
from qualification.ethereum_wallet_handoff import serving
from qualification.native_history import NativeHistory, seal_reader
from .sdk import reconcile
from .verify import check


class View:
    def __init__(self, history):
        self.history = history

    def ledger(self):
        return self.history.ledger

    def receipt(self, key):
        return wallet_sdk.certify(self.history.blocks, key)


def retry(root, pin, work):
    raw = (root/"pin.json").read_bytes()
    check(sha256(raw).hexdigest() == pin, "pin mismatch")
    head = wallet.read_json(root/"pin.json")
    genesis = wallet.read_json(root/"genesis.json")
    check("financial_authority" not in genesis, "TEST only")
    seals = seal_reader(root/"seals")
    chain_id = head["chain_id"]
    history = NativeHistory(genesis, chain_id, seals)
    try:
        # Authenticate the source before using an intermediate head.
        history.advance(head["height"], head["block_id"])
        check(history.ledger.state_commitment() == head["state_root"], "root")
        parent = history.blocks[5]["body"]
        packet, = history.blocks[6]["body"]["transactions"]
        key = submission.transaction_id(packet)
    finally:
        history.close()
    replay = NativeHistory(genesis, chain_id, seals)
    try:
        replay.advance(6, ledger.block_id(parent))
        view = View(replay)
        source = SimpleNamespace(current=view.ledger)
        pool = submission.TransactionPool(work/"pool", chain_id)
        vault = wallet_sdk.Vault(work/"empty")

        class LostReply(wallet_sdk.Gateway):
            def submit(self, item):
                super().submit(item)
                raise OSError("simulate lost response after admission")

        with serving(submission.AdmissionServer(0, source, pool)) as url:
            app = WalletApplication(view, vault, LostReply(url, allow_loopback=True))
            response = app.submit({"envelope": canonical(packet).decode("ascii")})
            check(response["delivery"] == "unknown" and pool.receipt(key)["state"] == "queued", "lost reply")
        pool = submission.TransactionPool(work/"pool", chain_id)
        with serving(submission.AdmissionServer(0, source, pool)) as url:
            app = WalletApplication(view, vault, wallet_sdk.Gateway(url, allow_loopback=True))
            check(app.retry({"id": key})["gateway_report"] == "queued", "retry")
            plans = pool._plans(view.ledger(), replay.blocks, reserve=False, count=2)
            check(len(plans) == 1 and plans[0][0] == key, "duplicate plan")
            replay.advance(head["height"], head["block_id"])
            pool._plans(view.ledger(), replay.blocks, reserve=False, count=1)
            check(app.retry({"id": key})["delivery"] == "verified", "retry after recovery")
            check(reconcile(view, chain_id, key)["status"] == "committed", "execution proof")
            print("verified once", key)
    finally:
        replay.close()


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        retry(Path(sys.argv[1]), sys.argv[2], Path(directory))
