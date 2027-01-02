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
OPEN_AUTHORITY = "cryptogenesis.wallet.open-test-authority.v1"
OPEN_DOMAIN = b"CRYPTOGENESIS/wallet-open-test-authority/v1\x00"
DOMAIN = b"CRYPTOGENESIS/wallet-enrollment-grant/v1\x00"
FIELDS = {"schema", "chain_id", "sponsor", "issuer", "amount", "fee_limit", "budget", "valid_until"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS policy (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 0),
    pin TEXT NOT NULL, height INTEGER NOT NULL, tip TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS open_authority (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 0), pin TEXT NOT NULL,
    activated INTEGER NOT NULL CHECK (activated IN (0,1))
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


def open_authority_message(statement):
    return OPEN_DOMAIN + canonical(statement)


def open_authority_statement(ledger, policy):
    """Exact witnessed opening head for an explicitly authorized TEST sponsor."""
    if (policy["schema"] != POLICY or policy["chain_id"] != ledger.chain_id
            or not browser_access.test_network(ledger)):
        raise LedgerError("open authority requires its exact valueless TEST chain")
    sponsor = ledger.state["accounts"].get(policy["sponsor"])
    if sponsor is None or ledger.height >= policy["valid_until"]:
        raise LedgerError("open authority requires an active funded sponsor policy")
    return {"schema": OPEN_AUTHORITY, "policy": policy_pin(policy), "chain_id": ledger.chain_id,
            "valid_until": policy["valid_until"],
            "opening": {"height": ledger.height, "tip": ledger.tip, "sponsor_nonce": sponsor["nonce"]}}



class SponsoredEnrollment:
    """A bounded sponsor worker using a certified head and a protected signing callback."""

    def __init__(self, root, policy, expected_pin, pool, sponsor_fragments, *, admitted=None, open_test_authority=None):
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
        self._open_test_authority = None
        if open_test_authority is not None:
            if admitted is not None or policy["schema"] != POLICY:
                raise LedgerError("open issuer authority is strictly TEST-only")
            authority = _object(open_test_authority, {"statement", "signatures"}, "open TEST authority")
            statement = _object(authority["statement"], {"schema", "policy", "chain_id", "valid_until", "opening"},
                                "open TEST statement")
            opening = _object(statement["opening"], {"height", "tip", "sponsor_nonce"}, "open TEST opening")
            _integer(opening["height"], label="open TEST opening height")
            _integer(opening["sponsor_nonce"], label="open TEST opening sponsor nonce")
            custody._commitment(opening["tip"], "open TEST opening tip")
            expected = {"schema": OPEN_AUTHORITY, "policy": expected_pin, "chain_id": pool.chain_id,
                        "valid_until": policy["valid_until"], "opening": opening}
            if statement != expected:
                raise LedgerError("open TEST authority differs from the exact sponsor policy")
            self._open_test_authority = loads(canonical(authority))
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
            if self._open_test_authority is not None:
                authority_pin = digest("wallet-open-test-authority", self._open_test_authority)
                conn.execute("INSERT OR IGNORE INTO open_authority VALUES (0, ?, 0)", (authority_pin,))
                if conn.execute("SELECT pin FROM open_authority").fetchone()[0] != authority_pin:
                    raise LedgerError("retain the exact open TEST authority across restart")

    @property
    def open_test_enabled(self):
        return self._open_test_authority is not None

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
        statement = _object(grant["statement"], label="grant statement")
        opened = statement.get("schema") == OPEN_AUTHORITY
        if opened:
            if (self.admitted is not None or self._open_test_authority is None
                    or grant != self._open_test_authority):
                raise LedgerError("open TEST issuer authority is not configured")
            _object(statement, {"schema", "policy", "chain_id", "valid_until", "opening"}, "open TEST statement")
            if statement != {"schema": OPEN_AUTHORITY, "policy": self.pin, "chain_id": ledger.chain_id,
                              "valid_until": self.policy["valid_until"], "opening": statement["opening"]}:
                raise LedgerError("open TEST issuer authority differs from the policy")
            self._check_open_card(ledger, card)
            return self.activate_open_test_authority(ledger)
        else:
            _object(statement, {"schema", "policy", "card", "valid_until"}, "grant statement")
            if statement["schema"] != GRANT or statement["policy"] != self.pin or statement["card"] != card["fingerprint"]:
                raise LedgerError("the grant covers a different sponsor policy or wallet")
            message = grant_message(statement)
        expiry = _integer(statement["valid_until"], 1, self.policy["valid_until"], "enrollment grant expiry")
        state = ledger.state
        issuer = self.policy["issuer"]
        ledger._policy(issuer, state["retired_families"], admitted=ledger.active_algorithms)
        ledger._ensure_distinct_keys(state, issuer)
        ledger._authorize(issuer, grant["signatures"], message, state["retired_families"],
                          exclude_retired=True)
        return expiry

    def activate_open_test_authority(self, ledger):
        """Verify and activate at the signed witnessed head before public access.

        No participant card or grant is issued, and no private signer is used.
        Subsequent exact journal restart remains valid after head advancement.
        """
        if (self.admitted is not None or self._open_test_authority is None
                or ledger.chain_id != self.pool.chain_id or not browser_access.test_network(ledger)):
            raise LedgerError("open TEST issuer authority is not configured for this TEST chain")
        authority = self._open_test_authority
        statement = authority["statement"]
        expiry = _integer(statement["valid_until"], 1, self.policy["valid_until"], "open TEST expiry")
        state = ledger.state
        issuer = self.policy["issuer"]
        ledger._policy(issuer, state["retired_families"], admitted=ledger.active_algorithms)
        ledger._ensure_distinct_keys(state, issuer)
        ledger._authorize(issuer, authority["signatures"], open_authority_message(statement),
                          state["retired_families"], exclude_retired=True)
        self._activate_open_test(ledger, statement)
        return expiry

    def _activate_open_test(self, ledger, statement):
        # A lost/fresh local journal cannot silently reset an already advanced
        # authority. Exact certified opening is required only once. Copies of
        # an already activated journal still require operator-side fencing.
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT activated FROM open_authority WHERE singleton=0").fetchone()
            if row is None:
                raise LedgerError("open TEST authority journal unavailable")
            if row["activated"]:
                return
            current = open_authority_statement(ledger, self.policy)
            if current != statement:
                raise LedgerError("fresh open TEST journal differs from its signed opening head")
            conn.execute("UPDATE open_authority SET activated=1 WHERE singleton=0")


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

    def _check_open_card(self, ledger, card):
        # Public guard only. No issuance/reservation before native possession.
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
    def open_test_grant(self, ledger, card):
        """Return a single retained issuer-signed TEST authorization.

        No grant issuer key or signing callback is reachable from this path.
        The immutable permission covers only this pinned policy and TEST chain;
        native client possession and the durable debit reservation remain
        mandatory for any grant of funds.
        """
        if self._open_test_authority is None:
            raise LedgerError("open TEST issuer authority is not configured")
        grant = loads(canonical(self._open_test_authority))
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
