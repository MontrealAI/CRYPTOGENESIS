"""TEST-only public admission component. No HTTP, vault or live adapter."""
from contextlib import closing
from dataclasses import asdict
from hashlib import sha256
import re
from threading import Lock
from time import time

from cryptogenesis import history, submission
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger

from cryptogenesis.codec import canonical, loads
import community_h5_policy as h5
from adapter import Journal, StarterTranche


def digest(value):
    return sha256(canonical(value)).hexdigest()


def require(ok):
    if not ok:
        raise ValueError("public TEST admission scope or request refused")


class PublicVisitorAdmission:
    """Trusted local composition only; callers cannot supply the policy or callbacks."""
    profile_name = "public-visitor-test-disposable-v1"
    def __init__(self, path, *, scope, expected_scope_sha256, verified_view, tip_at,
                 enqueue_once, read_history, sign_sponsor):
        fields = {"profile", "chain", "floor_height", "floor_tip", "sponsor_policy_sha256",
                  "tranche", "ttl_blocks", "witness_policy_pin"}
        require(type(scope) is dict and set(scope) == fields
                and scope["profile"] == self.profile_name)
        require(type(expected_scope_sha256) is str and digest(scope) == expected_scope_sha256)
        require(type(scope["floor_height"]) is int and scope["floor_height"] > 0
                and type(scope["ttl_blocks"]) is int and scope["ttl_blocks"] > 0
                and all(type(scope[k]) is str and scope[k] for k in ("chain", "floor_tip", "witness_policy_pin"))
                and type(scope["sponsor_policy_sha256"]) is str
                and re.fullmatch(r"[0-9a-f]{64}", scope["sponsor_policy_sha256"])
                and type(scope["tranche"]) is dict
                and set(scope["tranche"]) == set(StarterTranche.__dataclass_fields__))
        tranche = StarterTranche(**scope["tranche"])
        require(tranche.amount == 25)
        self.ttl = scope["ttl_blocks"]
        self.tranche = tranche
        self.sign = sign_sponsor
        chain_id, height, tip, policy = (scope[k] for k in
             ("chain", "floor_height", "floor_tip", "sponsor_policy_sha256"))

        def checked_view():
            chain = verified_view()
            bank = chain.state["accounts"].get(tranche.sponsor)
            require(chain.chain_id == chain_id and chain.height >= height
                    and tip_at(height) == tip and bank is not None
                    and digest(bank["policy"]) == policy
                    and chain.genesis.get("native_asset") == {"symbol": "TEST", "decimals": 0}
                    and chain.genesis.get("native_fees", {}).get("registration") == tranche.fee)
            if self.profile_name == h5.PROFILE:
                h5.validate_head(chain)
            return chain

        witness_pin = scope["witness_policy_pin"]
        self.view = checked_view
        self.view()

        def replay_history():
            # The source supplies raw data only. No caller-supplied verdict is accepted.
            data = read_history()
            require(type(data) is dict and set(data) == {"policy", "seals", "checkpoints"})
            policy = data["policy"]
            history.require_dual_family_witnesses(policy)
            crypto = StandardCrypto()
            live = self.view()
            chain = StandardNativeLedger(live.genesis, crypto)
            require(chain.chain_id == chain_id)
            seen = set()
            retained = False
            anchor = None
            for seal, cp in zip(data["seals"], data["checkpoints"], strict=True):
                previous = anchor
                anchor, witness_keys = history.authenticate(policy,witness_pin,cp,
                    at_unix=cp["statement"]["issued_at"],minimum_height=chain.height+1,
                    previous=previous,backend=crypto)
                if previous is None:
                    history._observes_history(witness_keys)(chain,None)
                chain = verify_certified(chain,seal,witness_keys=witness_keys)
                block = seal["native_block"]
                history._observes_history(witness_keys,anchor)(chain,block)
                require(chain.height == anchor["height"] and chain.tip == anchor["block_id"]
                        and chain.state_commitment() == anchor["state_root"])
                if chain.height == height:
                    require(chain.tip == tip)
                    if self.profile_name == h5.PROFILE:
                        h5.validate_head(chain)
                    retained = True
                ids = [submission.transaction_id(item) for item in block["body"]["transactions"]]
                require(len(set(ids)) == len(ids) and not seen.intersection(ids))
                seen.update(ids)
            require(retained and chain.height == live.height and chain.tip == live.tip
                    and chain.state_commitment() == live.state_commitment())
            return seen, policy, data["checkpoints"][-1], live, crypto

        def verified_receipt(txid):
            seen, policy, latest, live, crypto = replay_history()
            history.authenticate(policy,witness_pin,latest,at_unix=int(time()),
                                 minimum_height=live.height,backend=crypto)
            return {"id": txid} if txid in seen else None

        self._historical_floor = replay_history
        self._verify_history = verified_receipt
        self.journal = Journal(path, chain_id, self.view, enqueue_once, verified_receipt,
                               tranche=tranche,
                               expected_tranche_pin=digest({"chain": chain_id, **asdict(tranche)}))
        with closing(self.journal._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS public_scope (chain TEXT PRIMARY KEY, pin TEXT NOT NULL)")
            db.execute("INSERT OR IGNORE INTO public_scope VALUES (?,?)", (chain_id, expected_scope_sha256))
            row = db.execute("SELECT pin FROM public_scope WHERE chain=?", (chain_id,)).fetchone()
            require(row == (expected_scope_sha256,))
            db.execute("COMMIT")

    def grant(self, wire):
        self.view()
        require(type(wire) is bytes)
        item = loads(wire)
        require(type(item) is dict and set(item) == {"body", "proof"} and canonical(item) == wire)
        body, proof = item["body"], item["proof"]
        require(type(body) is dict and set(body) == {"protocol", "chain_id", "policy_version", "kind",
                                                   "actor", "nonce", "valid_until", "payload"}
                and body["chain_id"] == self.journal.chain_id
                and type(body["payload"]) is dict
                and set(body["payload"]) == {"account", "policy", "amount", "fee"}
                and type(body["payload"]["account"]) is str
                and type(body["payload"]["policy"]) is dict
                and type(proof) is dict)
        t = self.tranche
        return self.journal.grant_fresh(body, proof, self.sign, sponsor=t.sponsor, amount=t.amount,
                                        max_grants=t.first_nonce + t.max_grants, ttl_blocks=self.ttl)

    def payment(self, wire):
        self.view()
        require(type(wire) is bytes)
        item = loads(wire)
        require(type(item) is dict and set(item) == {"body", "signatures", "proof", "approvals"}
                and type(item["body"]) is dict
                and item["body"].get("chain_id") == self.journal.chain_id)
        return self.journal.payment(wire)

    def status(self, txid):
        # Public projection only. Never echo local evidence paths or operator proof bytes.
        result = self.journal.reconcile(txid)
        return {"id": result["id"], "status": result["status"]}


class CommunityH5Admission(PublicVisitorAdmission):
    """Trusted operator only. Refuse stale history even on the first grant."""
    profile_name = h5.PROFILE

    def __init__(self, path, *, scope, expected_scope_sha256, **callbacks):
        exact = h5.scope_for(scope["chain"], scope["floor_tip"], scope["witness_policy_pin"])
        require(canonical(scope) == canonical(exact))
        self._busy = Lock()
        super().__init__(path, scope=exact, expected_scope_sha256=expected_scope_sha256,
                         **callbacks)

    def _operation(self, wire, handler, *, grant):
        # One operator process, no unbounded queue of expensive replay jobs.
        require(type(wire) is bytes and 0 < len(wire) <= 131072)
        require(self._busy.acquire(blocking=False))
        try:
            request = loads(wire)
            require(type(request) is dict and canonical(request) == wire)
            body = request.get("body")
            require(type(body) is dict and body.get("chain_id") == self.journal.chain_id)
            before = self.view()
            tip = before.tip
            if grant:
                require(h5.validate_head(before) > 0 and body.get("kind") == "sponsor_account")
            else:
                require(body.get("kind") == "transfer" and body.get("actor") != "sponsor")
            self._verify_history(None)
            require(self.view().tip == tip)
            return handler(wire)
        finally:
            self._busy.release()

    def grant(self, wire):
        return self._operation(wire, super().grant, grant=True)

    def payment(self, wire):
        return self._operation(wire, super().payment, grant=False)

    def status(self, txid):
        require(type(txid) is str and re.fullmatch(r"[0-9a-f]{64}",txid))
        require(self._busy.acquire(blocking=False))
        try:
            return super().status(txid)
        finally:
            self._busy.release()
