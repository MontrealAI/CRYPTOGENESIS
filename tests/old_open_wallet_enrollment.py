"""Complete sponsored wallet enrollment under an independently pinned funding policy."""

from base64 import b64decode
from contextlib import closing
from hashlib import sha256
import sqlite3

from . import browser_access, custody, wallet_sdk
from .codec import canonical, digest, loads
from .ledger import LedgerError, PQ_ONLY_ALGORITHMS, _identifier, _integer, _object, proof_message
from .wallet_storage import private_directory


POLICY = "cryptogenesis.wallet.enrollment-policy.v1"
SOV_POLICY = "sovereign.wallet.enrollment-policy.v1"
GRANT = "cryptogenesis.wallet.enrollment-grant.v1"
DOMAIN = b"CRYPTOGENESIS/wallet-enrollment-grant/v1\x00"
FIELDS = {"schema", "chain_id", "sponsor", "issuer", "amount", "fee_limit", "budget", "valid_until"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS policy (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 0),
    pin TEXT NOT NULL, height INTEGER NOT NULL, tip TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS enrollment (
    account TEXT PRIMARY KEY, card TEXT NOT NULL, nonce INTEGER NOT NULL, expires INTEGER NOT NULL,
    debit INTEGER NOT NULL, envelope BLOB NOT NULL
);
"""


def policy_pin(policy):
    return digest("wallet-enrollment-policy", policy)


def grant_message(statement):
    return DOMAIN + canonical(statement)


class SponsoredEnrollment:
    """A bounded sponsor worker using a certified head and a protected signing callback."""

    def __init__(self, root, policy, expected_pin, pool, sponsor_fragments, *, admitted=None):
        _object(policy, FIELDS | ({"browser_profile"} if admitted is not None else set()), "enrollment policy")
        if (policy["schema"] != (SOV_POLICY if admitted is not None else POLICY)
                or policy_pin(policy) != expected_pin or policy["chain_id"] != pool.chain_id
                or (admitted is not None and (policy["browser_profile"] != admitted.pin
                                              or policy["chain_id"] != admitted.chain_id))):
            raise LedgerError("enrollment policy differs from the independently retained chain and scope")
        self.policy = loads(canonical(policy))
        self.pin = expected_pin
        self.pool = pool
        self.admitted = admitted
        self.sponsor_fragments = sponsor_fragments
        self.sponsor = _identifier(policy["sponsor"], "enrollment sponsor")
        amount = _integer(policy["amount"], 1, label="enrollment funding")
        _integer(policy["fee_limit"], label="registration fee limit")
        _integer(policy["budget"], amount, label="enrollment budget")
        _integer(policy["valid_until"], 1, label="enrollment policy expiry")
        state = private_directory(root, "enrollment journal requires its own private operator directory")
        self.database = state / "enrollment.sqlite"
        if self.database.is_symlink():
            raise LedgerError("the enrollment journal cannot be a symlink")
        with closing(self._connect()) as conn, conn:
            conn.executescript(SCHEMA)
            conn.execute("INSERT OR IGNORE INTO policy VALUES (0, ?, 0, ?)", (expected_pin, pool.chain_id))
            if conn.execute("SELECT pin FROM policy").fetchone()[0] != expected_pin:
                raise LedgerError("retain a separate enrollment journal for each authorized policy")

    def _connect(self):
        conn = sqlite3.connect(self.database, timeout=2, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA synchronous=FULL")
        return conn

    def _check_grant(self, ledger, card, grant):
        genesis = ledger.genesis
        if ledger.chain_id != self.pool.chain_id or "native_fees" not in genesis:
            raise LedgerError("enrollment requires its exact native chain and fees")
        if self.admitted is None:
            if not browser_access.test_network(ledger):
                raise LedgerError("automatic enrollment requires the separately pinned sponsored TEST chain")
        else:
            self.admitted.require_chain(ledger)
            if self.sponsor in genesis["founder_authority"]["allocation_accounts"].values():
                raise LedgerError("browser enrollment requires an ordinary funded sponsor account")
        _object(card, {"schema", "chain_id", "account", "policy", "fingerprint"}, "wallet receive card")
        expected = wallet_sdk.receive_card(ledger.chain_id, card["account"], card["policy"])
        if expected != card:
            raise LedgerError("the receive card differs from its expected native commitment")
        _object(grant, {"statement", "signatures"}, "enrollment grant")
        statement = _object(grant["statement"], {"schema", "policy", "card", "valid_until"}, "grant statement")
        if statement["schema"] != GRANT or statement["policy"] != self.pin or statement["card"] != card["fingerprint"]:
            raise LedgerError("the grant covers a different sponsor policy or wallet")
        expiry = _integer(statement["valid_until"], 1, self.policy["valid_until"], "enrollment grant expiry")
        state = ledger.state
        issuer = self.policy["issuer"]
        ledger._policy(issuer, state["retired_families"], admitted=ledger.active_algorithms)
        ledger._ensure_distinct_keys(state, issuer)
        ledger._authorize(issuer, grant["signatures"], grant_message(statement), state["retired_families"],
                          exclude_retired=True)
        return expiry

    def _prepare(self, ledger, card, expiry):
        if ledger.height >= expiry:
            raise LedgerError("the enrollment grant expired at the certified head")
        wallet_sdk.inspect_receive(card, ledger, fresh=True)
        if self.sponsor not in ledger.state["accounts"]:
            raise LedgerError("the funding sponsor is unavailable at the certified head")
        planned = wallet_sdk.prepare(
            ledger, "sponsor_account", self.sponsor,
            {"account": card["account"], "amount": self.policy["amount"], "policy": card["policy"]},
            valid_for=min(20, expiry - ledger.height),
        )
        if planned["request"]["transaction"]["payload"]["fee"] > self.policy["fee_limit"]:
            raise LedgerError("the certified registration fee exceeds the sponsor limit")
        return planned

    def open_test_grant(self, ledger, card, issuer_sign):
        """Optional TEST-only card grant, under the exact retained sponsor policy.

        No bearer grant is money. The existing journal reserves principal and
        fees atomically only after native client possession has been verified.
        """
        if (self.admitted is not None or self.policy["schema"] != POLICY
                or ledger.chain_id != self.pool.chain_id or not browser_access.test_network(ledger)
                or not callable(issuer_sign)):
            raise LedgerError("open grant requires the explicitly configured TEST sponsor")
        _object(card, {"schema", "chain_id", "account", "policy", "fingerprint"}, "wallet receive card")
        if card != wallet_sdk.receive_card(ledger.chain_id, card["account"], card["policy"]):
            raise LedgerError("the receive card differs from its expected native commitment")
        with closing(self._connect()) as conn:
            retained = self._retained(conn, ledger, card)
            exists = card["account"] in ledger.state["accounts"]
            if exists and retained is None:
                raise LedgerError("wallet was not enrolled under this sponsor policy")
            wallet_sdk.inspect_receive(card, ledger, fresh=not exists)
            if not exists and retained is None:
                ledger._ensure_distinct_keys(ledger.state, card["policy"])
                # Match the browser/agent's independently derivable initial
                # account. Arbitrary textual identities remain available only
                # through the legacy explicitly signed grant path.
                keys = card["policy"]["keys"]
                if set(keys) != set(PQ_ONLY_ALGORITHMS):
                    raise LedgerError("open TEST wallet requires the admitted dual-family policy")
                identity = b"SOVEREIGN/native-account/v1\x00" + ledger.chain_id.encode("ascii")
                for name in PQ_ONLY_ALGORITHMS:
                    public = b64decode(keys[name], validate=True)
                    identity += b"\x00" + name.encode("ascii") + b"\x00" + len(public).to_bytes(4, "big") + public
                if card["account"] != sha256(identity).hexdigest():
                    raise LedgerError("open TEST account must match its initial public policy")
            if retained is None:
                if ledger.height >= self.policy["valid_until"]:
                    raise LedgerError("open enrollment policy has expired")
                fee = ledger.genesis["native_fees"]["registration"]
                reserved = conn.execute("SELECT coalesce(sum(debit),0) FROM enrollment").fetchone()[0]
                debit = self.policy["amount"] + fee
                sponsor = ledger.state["accounts"].get(self.sponsor)
                if (fee > self.policy["fee_limit"] or reserved + debit > self.policy["budget"]
                        or sponsor is None or sponsor["balance"] < debit):
                    raise LedgerError("the authorized enrollment budget is exhausted")
        statement = {"schema": GRANT, "policy": self.pin, "card": card["fingerprint"],
                     "valid_until": self.policy["valid_until"]}
        grant = {"statement": statement, "signatures": issuer_sign(statement)}
        self._check_grant(ledger, card, grant)
        return grant

    def prepare(self, ledger, card, grant):
        """Produce a keyless request for possession by the wallet's local signer."""
        return self._prepare(ledger, card, self._check_grant(ledger, card, grant))

    def _verify_possession(self, ledger, planned, proofs):
        review = planned["review"]
        if type(proofs) is not list or len(proofs) != len(review["possession_policy"]["keys"]):
            raise LedgerError("one possession proof is required per enrolled family")
        bundle = {}
        for part in proofs:
            _object(part, {"schema", "request_id", "purpose", "algorithm", "signature", "receipt"}, "possession fragment")
            if (part["schema"] != custody.FRAGMENT_SCHEMA or part["request_id"] != review["request_id"]
                    or part["purpose"] != "proof" or part["algorithm"] in bundle):
                raise LedgerError("possession proof differs from the authorized registration")
            public_key = review["possession_policy"]["keys"].get(part["algorithm"])
            if public_key is None or not ledger.crypto.verify(
                    part["algorithm"], public_key, part["receipt"], custody._receipt_message(part)):
                raise LedgerError("invalid possession receipt")
            bundle[part["algorithm"]] = part["signature"]
        ledger._authorize(review["possession_policy"], bundle, proof_message(review["transaction"]),
                          ledger.state["retired_families"], all_keys=True)

    def _retained(self, conn, ledger, card):
        cursor = conn.execute("SELECT height,tip FROM policy").fetchone()
        if ledger.height < cursor["height"] or (ledger.height == cursor["height"] and ledger.tip != cursor["tip"]):
            raise LedgerError("enrollment requires an advancing authenticated chain view")
        row = conn.execute("SELECT * FROM enrollment WHERE account=?", (card["account"],)).fetchone()
        if row is not None and row["card"] != card["fingerprint"]:
            raise LedgerError("this enrollment was reserved for a different wallet policy")
        return row

    def _retry(self, ledger, row):
        if row is None:
            return None, None
        item = loads(row["envelope"])
        receipt = self.pool.receipt(wallet_sdk.transaction_id(item))
        if receipt is not None and receipt["state"] == "certified":
            return None, receipt
        sponsor = ledger.state["accounts"].get(self.sponsor)
        if sponsor is not None and sponsor["nonce"] == row["nonce"] and ledger.height < row["expires"]:
            return item, None
        return None, None

    def resume(self, ledger, card, grant):
        """Return the original receipt or retry a retained signed registration."""
        self._check_grant(ledger, card, grant)
        with closing(self._connect()) as conn:
            pending, receipt = self._retry(ledger, self._retained(conn, ledger, card))
        return self.pool.submit(pending, ledger) if pending is not None else receipt

    def enroll(self, ledger, card, grant, request, proofs):
        """Reserve the sponsor's debit before offering a fully signed native envelope."""
        expiry = self._check_grant(ledger, card, grant)
        account = card["account"]
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            pending, receipt = self._retry(ledger, self._retained(conn, ledger, card))
            if receipt is not None:
                return receipt
            if pending is not None:
                if pending["body"] != request.get("transaction"):
                    raise LedgerError("a different request is already pending for this registration")
                return self.pool.submit(pending, ledger)

            planned = self._prepare(ledger, card, expiry)
            if request != planned["request"]:
                raise LedgerError("registration quote changed; refresh from the certified head")
            body = planned["request"]["transaction"]
            debit = body["payload"]["amount"] + body["payload"]["fee"]
            if conn.execute("SELECT 1 FROM enrollment WHERE account!=? AND nonce=? AND expires>?",
                            (account, body["nonce"], ledger.height)).fetchone():
                raise LedgerError("the sponsor is processing another registration at this nonce")
            already_reserved = conn.execute("SELECT coalesce(sum(debit),0) FROM enrollment WHERE account!=?",
                                            (account,)).fetchone()[0]
            if already_reserved + debit > self.policy["budget"]:
                raise LedgerError("the authorized enrollment budget is exhausted")
            self._verify_possession(ledger, planned, proofs)
            approved = planned["review"]["request_id"]
            fragments = self.sponsor_fragments(ledger, request, approved)
            signed = wallet_sdk.assemble(ledger, request, approved, [*proofs, *fragments])
            conn.execute("INSERT INTO enrollment VALUES (?,?,?,?,?,?) ON CONFLICT(account) DO UPDATE SET "
                         "nonce=excluded.nonce,expires=excluded.expires,debit=excluded.debit,envelope=excluded.envelope",
                         (account, card["fingerprint"], body["nonce"], body["valid_until"], debit,
                          canonical(signed["envelope"])))
            conn.execute("UPDATE policy SET height=?,tip=? WHERE singleton=0", (ledger.height, ledger.tip))
        return self.pool.submit(signed["envelope"], ledger)
