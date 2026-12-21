"""Disposable TEST adapter; no listeners, keys, or live configuration.

The supplied view must be independently verified and authoritative for the pinned
TEST chain. The submit callback is not an authority for finality. Receipt reads
must be verified locally, not taken from the gateway's status response.
"""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import re
import sqlite3

from cryptogenesis import ledger, submission
from cryptogenesis.codec import canonical, loads
from cryptogenesis.certified_time import preview_at_head
from trial_grants import FAMILIES, checked_message


class Journal:
    def __init__(self, path, chain_id, verified_view, native_submit, verify_receipt):
        self.path = Path(path)
        self.chain_id = chain_id
        self.view = verified_view
        self.submit = native_submit
        self.verify_receipt = verify_receipt
        with closing(self._connect()) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS journal (
                chain TEXT NOT NULL, slot TEXT NOT NULL, intent BLOB NOT NULL,
                txid TEXT NOT NULL, signed BLOB NOT NULL,
                PRIMARY KEY(chain,slot), UNIQUE(chain,txid))""")
            db.execute("""CREATE TABLE IF NOT EXISTS grant_nonce (
                chain TEXT NOT NULL, sponsor TEXT NOT NULL, nonce INTEGER NOT NULL,
                txid TEXT NOT NULL, PRIMARY KEY(chain,sponsor,nonce))""")

    def _connect(self):
        db = sqlite3.connect(self.path, isolation_level=None)
        db.execute("PRAGMA synchronous=FULL")
        return db

    def _stage_once(self, slot, intent, build, *, grant_body=None):
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                row = db.execute("SELECT intent,txid FROM journal WHERE chain=? AND slot=?",
                                 (self.chain_id, slot)).fetchone()
                if row:
                    if row[0] != intent:
                        raise ValueError("different intent already reserved")
                    db.execute("COMMIT")
                    return row[1]
                if grant_body is not None:
                    sponsor, nonce = grant_body["actor"], grant_body["nonce"]
                    if db.execute("SELECT 1 FROM grant_nonce WHERE chain=? AND sponsor=? AND nonce=?",
                                  (self.chain_id, sponsor, nonce)).fetchone():
                        raise ValueError("sponsor nonce already reserved; reconcile first")
                item = build()
                wire = canonical(item)
                txid = submission.transaction_id(item)
                db.execute("INSERT INTO journal VALUES(?,?,?,?,?)",
                           (self.chain_id, slot, intent, txid, wire))
                if grant_body is not None:
                    db.execute("INSERT INTO grant_nonce VALUES(?,?,?,?)",
                               (self.chain_id, sponsor, nonce, txid))
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        # Commit before side effects; never resend automatically. A crash before
        # dispatch leaves an Unknown to be resolved by exact ID/certified history.
        self.submit(wire)
        return txid

    def _test_view(self):
        chain = self.view()
        if (chain.chain_id != self.chain_id or
            chain.genesis.get("native_asset") != {"symbol": "TEST", "decimals": 0}):
            raise ValueError("unexpected chain or asset")
        return chain

    def grant(self, roster, body, proof, sign_sponsor):
        account = body["payload"]["account"]
        if (body["actor"] != "sponsor" or body["kind"] != "sponsor_account" or
            not re.fullmatch(r"wallet-[a-z0-9]{1,48}", account)):
            raise ValueError("invalid private grant")
        slot = "grant:" + account
        intent = canonical({"roster": list(map(list, roster)), "body": body, "proof": proof})

        def build():
            message = checked_message(self._test_view(), self.chain_id, roster, body, proof)
            return ledger.envelope(body, sign_sponsor(message), proof=proof)

        return self._stage_once(slot, intent, build, grant_body=body)

    def grant_fresh(self, body, proof, sign_sponsor, *, sponsor, amount, max_grants,
                    ttl_blocks):
        """Disposable policy, no roster; custody and route exposure are external."""
        account, policy = body["payload"]["account"], body["payload"]["policy"]
        if (type(amount) is not int or amount <= 0 or type(max_grants) is not int
            or max_grants <= 0 or type(ttl_blocks) is not int or ttl_blocks < 1
            or type(body["valid_until"]) is not int
            or type(body["nonce"]) is not int or not 0 <= body["nonce"] < max_grants
            or body["kind"] != "sponsor_account" or body["actor"] != sponsor
            or set(policy) != {"keys", "threshold", "version"} or policy["threshold"] != 2
            or policy["version"] != 1 or set(policy["keys"]) != FAMILIES
            or len(set(policy["keys"].values())) != 2
            or account != "wallet-" + sha256(canonical(policy)).hexdigest()[:40]):
            raise ValueError("invalid fresh TEST grant")
        intent = canonical({"body":body, "proof":proof, "sponsor":sponsor, "amount":amount,
                            "max_grants":max_grants, "ttl_blocks":ttl_blocks})
        def build():
            chain = self._test_view()
            state = chain.state
            bank = state["accounts"].get(sponsor)
            fee = chain.genesis.get("native_fees", {}).get("registration")
            remaining = body["valid_until"]-chain.height
            if (bank is None or account in state["accounts"] or not 0 < remaining <= ttl_blocks
                or type(fee) is not int or bank["balance"] < amount + fee
                or bank["nonce"] != body["nonce"]):
                raise ValueError("fresh TEST sponsor capacity unavailable")
            expected = chain.transaction("sponsor_account", sponsor,
                {"account":account, "policy":policy, "amount":amount}, valid_for=remaining)
            if canonical(expected) != canonical(body):
                raise ValueError("fresh grant differs from native intent")
            chain._payment(state, expected["kind"], sponsor, expected["payload"])
            chain._authorize(policy, proof, ledger.proof_message(expected),
                             state["retired_families"], all_keys=True)
            return ledger.envelope(expected, sign_sponsor(ledger.tx_message(expected)), proof=proof)
        return self._stage_once("grant:"+account, intent, build, grant_body=body)

    def payment(self, wire):
        self._test_view()
        item = loads(wire)
        if canonical(item) != wire or item["body"]["kind"] != "transfer":
            raise ValueError("expected canonical native transfer")
        body = item["body"]
        def build():
            # Verify the signed native transfer before a durable nonce reservation.
            preview_at_head(self._test_view(), [item])
            return item
        return self._stage_once("pay:" + body["actor"] + ":" + str(body["nonce"]), wire, build)

    def reconcile(self, txid):
        if not re.fullmatch(r"[0-9a-f]{64}", txid):
            raise ValueError("invalid transaction identifier")
        with closing(self._connect()) as db:
            known = db.execute("SELECT 1 FROM journal WHERE chain=? AND txid=?",
                               (self.chain_id, txid)).fetchone()
        if not known:
            return {"id": txid, "status": "Unknown"}
        try:
            self._test_view()
            receipt = self.verify_receipt(txid)
        except (OSError, ValueError, LookupError):
            receipt = None
        if not isinstance(receipt, dict) or receipt.get("id") != txid:
            return {"id": txid, "status": "Unknown"}
        return {"id": txid, "status": "Finalized", "receipt": receipt}

