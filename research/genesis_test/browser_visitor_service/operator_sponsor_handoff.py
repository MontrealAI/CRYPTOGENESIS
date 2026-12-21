"""Inactive, operator-local TEST sponsor bridge. No network listener or vault load."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import fcntl
import os
import re

from cryptogenesis.codec import canonical
from cryptogenesis.wallet_storage import private_directory
from adapter import Journal


class SponsorHandoff:
    """The reviewed private run binds floor, native policy, first nonce and one or two grants.

    All callbacks are trusted local bindings. In particular, sign_sponsor must
    sign in memory inside the existing sponsor custody boundary and return only
    native signature fragments. The signer is never a gateway binding.
    """
    def __init__(self, directory, *, scope, expected_scope_sha256, verified_view, tip_at,
                 enqueue_once, verify_receipt, sign_sponsor):
        fields={"chain","floor_height","floor_tip","sponsor","sponsor_policy_sha256",
                "first_nonce","amount","registration_fee","grants","ttl_blocks"}
        if (type(scope) is not dict or set(scope)!=fields or type(scope["grants"]) is not int or scope["grants"] not in (1,2) or
            not re.fullmatch(r"[0-9a-f]{64}",expected_scope_sha256) or
            sha256(canonical(scope)).hexdigest()!=expected_scope_sha256):
            raise ValueError("local sponsor scope does not match the reviewed pin")
        self.root=private_directory(Path(directory),"private sponsor handoff directory required")
        self.scope=scope.copy()
        self.view,self.tip_at,self.sign=verified_view,tip_at,sign_sponsor
        self.lock=self.root/"handoff.lock"
        db=self.root/"handoff.sqlite"
        if db.is_symlink():
            raise ValueError("sponsor journal cannot be a symlink")
        self.journal=Journal(db,scope["chain"],self._view,enqueue_once,verify_receipt)
        with closing(self.journal._connect()) as db:
            db.execute("CREATE TABLE IF NOT EXISTS handoff_scope (pin TEXT PRIMARY KEY)")
            db.execute("BEGIN IMMEDIATE")
            rows=db.execute("SELECT pin FROM handoff_scope").fetchall()
            if rows and rows!=[(expected_scope_sha256,)]:
                raise ValueError("use a separate private journal for this reviewed scope")
            if not rows:
                db.execute("INSERT INTO handoff_scope VALUES (?)",(expected_scope_sha256,))
            db.execute("COMMIT")

    def _view(self):
        s=self.scope
        node=self.view()
        bank=node.state["accounts"].get(s["sponsor"])
        if (node.chain_id!=s["chain"] or node.height<s["floor_height"] or
            self.tip_at(s["floor_height"])!=s["floor_tip"] or bank is None or
            sha256(canonical(bank["policy"])).hexdigest()!=s["sponsor_policy_sha256"] or
            node.genesis.get("native_asset")!={"symbol":"TEST","decimals":0} or
            node.genesis.get("native_fees",{}).get("registration")!=s["registration_fee"]):
            raise ValueError("witnessed floor, asset, funding policy or native fee differs")
        return node

    def _prior_id(self, nonce):
        with closing(self.journal._connect()) as db:
            row=db.execute("SELECT txid FROM grant_nonce WHERE chain=? AND sponsor=? AND nonce=?",
                           (self.scope["chain"],self.scope["sponsor"],nonce)).fetchone()
        return None if row is None else row[0]

    def status(self, txid):
        result=self.journal.reconcile(txid)
        return {key:result[key] for key in ("id","status")}

    def grant(self, request):
        """Accept the exact public native body and possession proof, never a key."""
        if type(request) is not dict or set(request)!={"body","proof"}:
            raise ValueError("expected exactly a native public grant body and proof")
        body,proof=request["body"],request["proof"]
        s=self.scope
        nonce=body["nonce"]
        first=s["first_nonce"]
        if type(nonce) is not int or not first <= nonce < first+s["grants"]:
            raise ValueError("outside the authorized sponsor operations")
        with os.fdopen(os.open(self.lock,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600),"r+b") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            self._view()
            if nonce==first+1:
                prior=self._prior_id(first)
                if prior is None or self.status(prior)["status"]!="Finalized":
                    raise ValueError("first grant is not independently finalized")
            try:
                txid=self.journal.grant_fresh(body,proof,self.sign,sponsor=s["sponsor"],
                    amount=s["amount"],max_grants=first+s["grants"],ttl_blocks=s["ttl_blocks"])
            except (ConnectionError,TimeoutError):
                txid=self._prior_id(nonce)
                if txid is None:
                    raise
            return self.status(txid)

