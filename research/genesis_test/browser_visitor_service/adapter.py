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
FAMILIES = frozenset({"ml-dsa-65", "slh-dsa-sha2-128f"})


from dataclasses import asdict, dataclass

@dataclass(frozen=True)
class StarterTranche:
    """Finite disposable TEST policy. All sponsor use must share the journal."""
    sponsor: str
    amount: int
    fee: int
    first_nonce: int
    max_grants: int
    reserve: int

    def __post_init__(self):
        if (not isinstance(self.sponsor, str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,128}", self.sponsor)
            or any(type(x) is not int or not 0 <= x < (1<<62)
                   for x in (self.amount,self.fee,self.first_nonce,self.max_grants,self.reserve))
            or self.amount < 1 or self.max_grants < 1):
            raise ValueError("invalid finite TEST starter tranche")

class Journal:
    def __init__(self, path, chain_id, verified_view, native_submit, verify_receipt, *, tranche=None, expected_tranche_pin=None):
        self.path = Path(path)
        self.chain_id = chain_id
        self.view = verified_view
        self.submit = native_submit
        self.verify_receipt = verify_receipt
        self.tranche = tranche
        self.tranche_pin = None
        if tranche is not None:
            if type(tranche) is not StarterTranche:
                raise ValueError("wrong TEST starter tranche type")
            self.tranche_pin = sha256(canonical({"chain":chain_id,**asdict(tranche)})).hexdigest()
            if self.tranche_pin != expected_tranche_pin:
                raise ValueError("starter tranche is not the exact reviewed policy")
        elif expected_tranche_pin is not None:
            raise ValueError("missing starter tranche")
        with closing(self._connect()) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS journal (
                chain TEXT NOT NULL, slot TEXT NOT NULL, intent BLOB NOT NULL,
                txid TEXT NOT NULL, signed BLOB NOT NULL,
                PRIMARY KEY(chain,slot), UNIQUE(chain,txid))""")
            db.execute("""CREATE TABLE IF NOT EXISTS grant_nonce (
                chain TEXT NOT NULL, sponsor TEXT NOT NULL, nonce INTEGER NOT NULL,
                txid TEXT NOT NULL, PRIMARY KEY(chain,sponsor,nonce))""")
            db.execute("""CREATE TABLE IF NOT EXISTS starter_tranche (
                chain TEXT PRIMARY KEY, pin TEXT NOT NULL)""")
            if self.tranche is not None:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT pin FROM starter_tranche WHERE chain=?", (self.chain_id,)).fetchone()
                if row is None:
                    if db.execute("SELECT 1 FROM grant_nonce WHERE chain=?", (self.chain_id,)).fetchone():
                        raise ValueError("cannot enable a tranche over an existing grant journal")
                    db.execute("INSERT INTO starter_tranche VALUES(?,?)", (self.chain_id,self.tranche_pin))
                elif row[0] != self.tranche_pin:
                    raise ValueError("starter tranche remains bound to its original policy")
                db.execute("COMMIT")

    def _connect(self):
        db = sqlite3.connect(self.path, isolation_level=None)
        db.execute("PRAGMA synchronous=FULL")
        return db

    def _stage_once(self, slot, intent, build, *, grant_body=None, starter=False):
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                if grant_body is not None:
                    policy = db.execute("SELECT pin FROM starter_tranche WHERE chain=?", (self.chain_id,)).fetchone()
                    if policy is not None and (not starter or policy[0] != self.tranche_pin):
                        raise ValueError("the journal requires the exact starter tranche")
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
                if starter and grant_body is not None and self.tranche is not None:
                    item = build(self._check_starter(db, grant_body))
                else:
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

    def _check_starter(self, db, body):
        chain = self._test_view()
        t = self.tranche
        fee = chain.genesis.get("native_fees", {}).get("registration")
        bank = chain.state["accounts"].get(t.sponsor)
        nonce = body["nonce"]
        if (bank is None or body["actor"]!=t.sponsor or bank["nonce"]!=nonce
            or fee!=t.fee or body["payload"]["amount"]!=t.amount
            or body["payload"]["fee"]!=fee
            or bank["balance"] < t.reserve+t.amount+t.fee):
            raise ValueError("starter reserve or certified sponsor policy unavailable")
        prior = db.execute("SELECT nonce,txid FROM grant_nonce WHERE chain=? AND sponsor=? ORDER BY nonce",
                           (self.chain_id,t.sponsor)).fetchall()
        # Ambiguous operations occupy a slot indefinitely in this candidate.
        # Only independently verified stock history can advance to a new slot.
        if len(prior)>=t.max_grants or nonce!=t.first_nonce+len(prior):
            raise ValueError("starter tranche capacity or certified ordinal unavailable")
        if prior:
            prev, txid = prior[-1]
            receipt = self.verify_receipt(txid)
            if prev != nonce-1 or not isinstance(receipt,dict) or receipt.get("id")!=txid:
                raise ValueError("prior starter grant needs exact certified reconciliation")
        return chain

    def grant(self, roster, body, proof, sign_sponsor):
        account = body["payload"]["account"]
        if (body["actor"] != "sponsor" or body["kind"] != "sponsor_account" or
            not re.fullmatch(r"wallet-[a-z0-9]{1,48}", account)):
            raise ValueError("invalid private grant")
        slot = "grant:" + account
        intent = canonical({"roster": list(map(list, roster)), "body": body, "proof": proof})

        def build():
            from trial_grants import checked_message
            message = checked_message(self._test_view(), self.chain_id, roster, body, proof)
            return ledger.envelope(body, sign_sponsor(message), proof=proof)

        return self._stage_once(slot, intent, build, grant_body=body)

    def grant_fresh(self, body, proof, sign_sponsor, *, sponsor, amount, max_grants,
                    ttl_blocks):
        """Disposable policy, no roster; custody and route exposure are external."""
        account, policy = body["payload"]["account"], body["payload"]["policy"]
        if self.tranche is not None and (sponsor != self.tranche.sponsor or amount != self.tranche.amount
                or max_grants != self.tranche.first_nonce+self.tranche.max_grants):
            raise ValueError("grant call differs from configured starter tranche")
        if (type(amount) is not int or amount <= 0 or type(max_grants) is not int
            or max_grants <= 0 or type(ttl_blocks) is not int or ttl_blocks < 1
            or type(body["valid_until"]) is not int
            or type(body["nonce"]) is not int or body["nonce"] < 0
            or (self.tranche is None and body["nonce"] >= max_grants)
            or body["kind"] != "sponsor_account" or body["actor"] != sponsor
            or set(policy) != {"keys", "threshold", "version"} or policy["threshold"] != 2
            or policy["version"] != 1 or set(policy["keys"]) != FAMILIES
            or len(set(policy["keys"].values())) != 2
            or account != "wallet-" + sha256(canonical(policy)).hexdigest()[:40]):
            raise ValueError("invalid fresh TEST grant")
        intent = canonical({"body":body, "proof":proof, "sponsor":sponsor, "amount":amount,
                            "max_grants":max_grants, "ttl_blocks":ttl_blocks})
        def build(chain=None):
            chain = self._test_view() if chain is None else chain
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
        return self._stage_once("grant:"+account, intent, build, grant_body=body, starter=True)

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

