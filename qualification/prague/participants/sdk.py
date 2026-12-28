"""Local participant API. Only a verified native history may supply the ledger."""
from base64 import b64encode
from contextlib import closing
from dataclasses import dataclass
import sqlite3

from eth_hash.auto import keccak
from cryptogenesis import ledger, submission
from cryptogenesis.codec import canonical, loads
from sovereign_compute import ethereum_intent as intent, evm, prague

VERSION = "sovereign.test.participant.v1"
TYPES = "(uint256,uint256,uint256,bytes)"
# Selector, four argument slots and a length word precede the padded bytes.
MAX_DATA = (evm.MAX_INPUT - 4 - 5*32) // 32 * 32


def word(n):
    if type(n) is not int or not 0 <= n < 2**256:
        raise ValueError("BAD_INTEGER")
    return f"{n:064x}"


def selector(signature):
    return keccak(signature.encode())[:4].hex()


def address(chain, actor):
    return evm.native_address(chain.state["accounts"][actor]["compute_id"])


def message(chain, actor, data, target=None, value=0):
    result = {"from": "0x"+address(chain, actor), "gas": hex(evm.MAX_GAS),
              "nonce": hex(chain.state["accounts"][actor]["nonce"]), "data": "0x"+data,
              "value": hex(value)}
    if target:
        result["to"] = "0x"+target
    return result


def approve(app, actor, password, tx, chain_id, ceiling, *, expected=None):
    draft, body = intent.review(app, actor, tx, chain_id=chain_id, max_fee=ceiling)
    if expected is not None and body != expected:
        raise ValueError("STALE_HEAD")
    fields = {"request": draft["request"], "approval": draft["review"]["approval"]}
    signed = app.sign({**fields, "credentials": [{"vault": actor, "purpose": "authorize",
                       "password": b64encode(password.encode()).decode("ascii")}]})
    assembly = app.assemble({**fields, "fragments": [signed["fragments"]]})
    packet = loads(assembly["envelope"])
    if packet["body"] != body or set(packet["signatures"]) != set(ledger.PQ_ONLY_ALGORITHMS):
        raise ValueError("AUTHORITY_MISMATCH")
    return packet


@dataclass(frozen=True)
class Request:
    revision: int
    ticket: int
    amount: int
    data: str = ""

    def encode(self, method):
        raw = evm.hex_bytes(self.data, MAX_DATA, label="input")
        return (selector(method+TYPES) + word(self.revision) + word(self.ticket) + word(self.amount)
                + word(128) + word(len(raw)) + raw.hex().ljust(64*((len(raw)+31)//32), "0"))


@dataclass(frozen=True)
class Signer:
    """Trusted local service configuration. Only Request fields come from the caller."""
    app: object
    actor: str
    chain_id: str
    escrow: str
    runtime: str
    journal: str
    fees: int

    def reserve(self, request, password):
        if type(request) is not Request:
            raise ValueError("BAD_REQUEST")
        with closing(sqlite3.connect(self.journal, timeout=60)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS attempts("
                       "chain TEXT, actor TEXT, height INTEGER, packet BLOB, fee INTEGER, "
                       "PRIMARY KEY(chain, actor, height))")
            chain = self.app.history.ledger()
            if chain.chain_id != self.chain_id:
                raise ValueError("WRONG_CHAIN")
            code = chain.state["compute"]["evm"][self.escrow]["code"]
            if evm.code_commitment(code) != self.runtime:
                raise ValueError("WRONG_CODE")
            tx = message(chain, self.actor, request.encode("execute"), self.escrow)
            args = (self.chain_id, self.actor)
            spent = 0
            for height, raw, fee in db.execute(
                    "SELECT height,packet,fee FROM attempts WHERE chain=? AND actor=? ORDER BY height DESC", args):
                old = loads(raw)
                if height > chain.height+1:
                    raise ValueError("STALE_HEAD")
                if height == chain.height+1:
                    _, expected = intent.prepare(chain, self.actor, tx, chain_id=self.chain_id, max_fee=self.fees)
                    if old["body"] != expected:
                        raise ValueError("PENDING")
                    return old
                # Valid for exactly one block. A missing receipt after certified expiry releases the hold.
                key = submission.transaction_id(old)
                receipt = chain.state["compute"]["receipts"].get(key)
                if receipt is not None:
                    spent += fee
                else:
                    # A pruned history cannot prove that a fee reservation expired unused.
                    # Release only with the complete certified block for that height.
                    source = getattr(self.app.history, "history", None)
                    blocks = getattr(source, "blocks", ())
                    if height > len(blocks):
                        spent += fee
                        continue
                    block = blocks[height-1]["body"]
                    if (block["chain_id"] != self.chain_id or block["height"] != height
                            or any(submission.transaction_id(p) == key for p in block["transactions"])):
                        spent += fee
            check = prague.query(chain, self.actor, self.escrow, self.runtime,
                                 request.encode("permits"), gas=300_000)
            if check["outcome"] != "success" or check["output"] != word(1):
                raise ValueError("OUT_OF_SCOPE")
            _, expected = intent.prepare(chain, self.actor, tx, chain_id=self.chain_id, max_fee=self.fees-spent)
            packet = approve(self.app, self.actor, password, tx, self.chain_id, self.fees-spent,
                             expected=expected)
            fee = packet["body"]["payload"]["fee"]
            db.execute("INSERT INTO attempts VALUES(?,?,?,?,?)",
                       (*args, chain.height+1, canonical(packet), fee))
            return packet


def discover(network, origins, *, pin, chain_id):
    """Try operator-approved origins against the existing pinned TEST follower."""
    selected = network.describe()
    if (selected["scope"] != "research" or selected["pin"] != pin
            or selected["chain_id"] != chain_id):
        raise ValueError("WRONG_CHAIN")
    for origin in origins:
        try:
            network.select_gateway(origin)
            state = network.sync()
            while state["more"]:
                previous = state["verified"]["height"]
                state = network.sync()
                if state["verified"]["height"] <= previous:
                    raise ValueError("STALE_HEAD")
            if state["verified"]["chain_id"] == chain_id:
                return {"schema": VERSION, "origin": origin, "verified": state["verified"]}
        except (OSError, ValueError):
            continue
    raise ValueError("NO_VERIFIED_NODE")


def parse(document):
    """Only parse the public request. Never accept signer settings as request fields."""
    if (type(document) is not dict or set(document) != {"schema", "revision", "ticket", "amount", "data"}
            or document["schema"] != VERSION or type(document["data"]) is not str):
        raise ValueError("BAD_REQUEST")
    values = []
    for key in ("revision", "ticket", "amount"):
        value = document[key]
        if (type(value) is not str or not 1 <= len(value) <= 20 or not value.isascii()
                or not value.isdecimal() or str(int(value)) != value or int(value) >= 2**64):
            raise ValueError("BAD_INTEGER")
        values.append(int(value))
    data = document["data"]
    evm.hex_bytes(data, MAX_DATA, label="input")
    return Request(*values, data)


def deliver(signer, document, password):
    """Stage the exact envelope in the WALLET outbox. Unknown delivery remains pending."""
    packet = signer.reserve(parse(document), password)
    result = signer.app.submit({"envelope": canonical(packet).decode("ascii")})
    key = submission.transaction_id(packet)
    if result["id"] != key:
        raise ValueError("AUTHORITY_MISMATCH")
    return {"schema": VERSION, "id": key, "delivery": result["delivery"]}


def reconcile(history, chain_id, key):
    """Check a native certificate and execution separately. No gateway status is trusted."""
    from sovereign_compute import native_sdk
    chain = history.ledger()
    if chain.chain_id != chain_id:
        raise ValueError("WRONG_CHAIN")
    cert = history.receipt(key)
    if not cert:
        return {"schema": VERSION, "id": key, "status": "unconfirmed"}
    if (cert["chain_id"] != chain_id or cert["state"] != "verified" or cert["id"] != key
            or cert["height"] > chain.height):
        raise ValueError("STALE_HEAD")
    if key not in chain.state["compute"]["receipts"]:
        # Receipt eviction does not invalidate a historical settlement. Rebuild the
        # inclusion state from public seals, pinned to the already certified block.
        from qualification.native_history import NativeHistory
        source = getattr(history, "history", None)
        if not isinstance(source, NativeHistory):
            raise ValueError("ARCHIVE_REQUIRED")
        if source.tip_at(cert["height"]) != cert["block_id"]:
            raise ValueError("STALE_HEAD")
        replay = NativeHistory(chain.genesis, chain_id, source.read_seal,
                               retain_blocks=False, witness_keys=source.witness_keys)
        try:
            chain, _ = replay.advance(cert["height"], cert["block_id"])
        finally:
            replay.close()
    proof = native_sdk.record_proof(chain, "receipts", key)
    receipt = native_sdk.verify_record_proof(proof, chain.state_commitment(), "receipts", key)
    if receipt["height"] != cert["height"]:
        raise ValueError("STALE_HEAD")
    return {"schema": VERSION, "id": key, "status": receipt["status"], "certificate": cert,
            "proof_height": chain.height, "root": chain.state_commitment(), "proof": proof}
