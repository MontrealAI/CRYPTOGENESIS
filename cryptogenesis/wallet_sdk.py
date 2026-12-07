"""Versioned local custody, signed requests and certified receipts for SOVEREIGN wallets."""

from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
import re
from time import monotonic

from . import backup, custody, detached_signer, wallet
from .codec import MAX_BYTES, MAX_INT, canonical, digest, loads
from .crypto import OpenSSLCrypto
from .ledger import PQ_ONLY_ALGORITHMS, _identifier, _integer, _object, block_id, make_policy
from .submission import transaction_id
from .wallet_storage import private_directory


VERSION = 1
RECEIVE = "cryptogenesis.wallet.receive.v1"
VAULT = "cryptogenesis.wallet.vault-entry.v1"
TRANSFER_HANDOFF = "cryptogenesis.wallet.transfer-handoff.v1"
OPERATIONS = {"compute", "transfer", "sponsor_account", "rotate", "recover", "set_recovery", "clear_recovery"}
_ID = re.compile("[0-9a-f]{64}")
_ADDRESS = re.compile(r"sovereign:v1:([0-9a-f]{96}:[0-9a-f]{96}):([A-Za-z0-9][A-Za-z0-9_.:-]{0,63})")
_RECEIPT_STATES = frozenset({"queued", "certified", "expired", "superseded"})


def parse_amount(value):
    if type(value) is not str or not re.fullmatch(r"0|[1-9][0-9]{0,18}", value):
        raise ValueError("enter a whole amount in native base units")
    return _integer(int(value), 0, MAX_INT, "amount")


def parse_display_amount(value, decimals):
    _integer(decimals, 0, 18, "native decimal precision")
    if type(value) is not str or len(value) > 38 or not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]+)?", value):
        raise ValueError("enter an exact amount using digits and an optional decimal separator")
    whole, _, fraction = value.partition(".")
    if len(fraction) > decimals:
        raise ValueError("amount exceeds the network decimal precision")
    return _integer(int(whole + fraction.ljust(decimals, "0")), 0, MAX_INT, "amount")


def address(chain_id, account):
    custody._commitment(chain_id, "address chain")
    return f"sovereign:v1:{chain_id}:{_identifier(account, 'receive account')}"


def recipient(value, chain_id, *, verified_ledger=None):
    if type(value) is not str:
        raise ValueError("enter an account ID or SOVEREIGN address")
    from .wallet_evm_address import PAYMENT_PREFIX, resolve_payment

    if value.startswith(PAYMENT_PREFIX):
        if verified_ledger is None or verified_ledger.chain_id != chain_id:
            raise ValueError("payment address requires the selected verified network")
        value = resolve_payment(verified_ledger, value)
    if re.fullmatch(r"0[xX][0-9a-fA-F]{40}", value):
        raise ValueError("a bare 0x identifier is not a native payment address; use the full SOVEREIGN network-bound address")
    if not value.startswith("sovereign:v1:"):
        return _identifier(value, "recipient")
    parsed = _ADDRESS.fullmatch(value)
    if parsed is None or parsed[1] != chain_id:
        raise ValueError("the receiving address uses a different network or format")
    return parsed[2]


def receive_card(chain_id, account, policy):
    custody._commitment(chain_id, "receive chain")
    _identifier(account, "receive account")
    value = {"schema": RECEIVE, "chain_id": chain_id, "account": account, "policy": policy}
    return {**value, "fingerprint": digest("wallet-receive-card", value)}


def inspect_receive(card, ledger, *, fresh=False):
    _object(card, {"schema", "chain_id", "account", "policy", "fingerprint"}, "wallet receive card")
    expected = receive_card(ledger.chain_id, card["account"], card["policy"])
    if card != expected:
        raise ValueError("receive card differs from the expected chain or commitment")
    registered = ledger.state["accounts"].get(card["account"])
    if registered is None:
        if not fresh:
            raise ValueError("a verified receiving account is not yet active")
        ledger._policy(card["policy"], ledger.state["retired_families"], expected_version=1, admitted=ledger.active_algorithms)
    elif fresh or registered["policy"] != card["policy"]:
        raise ValueError("receive card conflicts with the current certified account policy")
    return card


def _fragment(ledger, request, approved, key, purpose):
    body, authorization, possession = custody._resolve(ledger, request, approved)
    expected = custody._eligible_key(ledger, authorization, possession, purpose, key.algorithm)
    if key.public_key != expected:
        raise ValueError("vault key does not match the reviewed signing policy")
    part = {"schema": custody.FRAGMENT_SCHEMA, "request_id": approved, "purpose": purpose,
            "algorithm": key.algorithm, "signature": ledger.crypto.sign(key, custody._transaction_message(body, purpose))}
    return {**part, "receipt": ledger.crypto.sign(key, custody._receipt_message(part))}


class Vault:
    """An encrypted keyset per entry. No decrypted keys are persisted by this vault."""

    def __init__(self, directory, backend=None):
        self.root = private_directory(directory, "wallet storage must be owned by the local user and private")
        self.crypto = backend if backend is not None else OpenSSLCrypto()

    def _path(self, name):
        return self.root / (_identifier(name, "vault name") + ".json")

    def _read(self, name):
        entry = wallet._read_regular(self._path(name), private=True)
        _object(entry, {"schema", "name", "keys", "encrypted"}, "vault entry")
        if entry["schema"] != VAULT or entry["name"] != name:
            raise ValueError("vault entry does not match its local identity")
        return entry

    def list(self):
        return [{"name": entry["name"], "keys": entry["keys"]}
                for entry in (self._read(p.stem) for p in sorted(self.root.glob("*.json")))]

    def _save(self, name, keys, encrypted):
        public = {kind: key.public_key for kind, key in keys.items()}
        document = {"schema": VAULT, "name": name, "keys": public, "encrypted": encrypted}
        wallet.write_json(self._path(name), document)
        return {"name": name, "keys": public}

    def create(self, name, passphrase):
        if self._path(name).exists():
            raise ValueError("choose a new vault name")
        backup._passphrase(passphrase)
        keys = wallet.new_keys(self.crypto, PQ_ONLY_ALGORITHMS)
        encrypted = backup._seal(canonical(wallet.wallet_document(keys)), passphrase)
        return self._save(name, keys, encrypted)

    def _backup_keys(self, encrypted, passphrase):
        keys = wallet.validate_wallet(backup._open(encrypted, passphrase), self.crypto)
        if set(keys) != set(PQ_ONLY_ALGORITHMS):
            raise ValueError("the wallet backup must contain both standard native families")
        return keys

    def check_backup(self, encrypted, passphrase):
        """Authenticate recovery material without writing a vault or returning private keys."""
        return {algorithm: key.public_key
                for algorithm, key in self._backup_keys(encrypted, passphrase).items()}

    def restore(self, name, encrypted, passphrase):
        return self._save(name, self._backup_keys(encrypted, passphrase), encrypted)

    def extract(self, name):
        """Portable ciphertext compatible with the standalone recovery command."""
        return self._read(name)["encrypted"]

    def _unlock(self, name, passphrase):
        entry = self._read(name)
        keys = wallet.validate_wallet(backup._open(entry["encrypted"], passphrase), self.crypto)
        if {kind: key.public_key for kind, key in keys.items()} != entry["keys"]:
            raise ValueError("vault public metadata differs from the decrypted keys")
        return keys

    def prove(self, name, passphrase, ledger, request, approved, purpose):
        if purpose not in custody._PURPOSES:
            raise ValueError("unsupported wallet signing role")
        custody._resolve(ledger, request, approved)
        return [_fragment(ledger, request, approved, key, purpose)
                for key in self._unlock(name, passphrase).values()]

    def authorize_agent(self, name, passphrase, ledger, statement, approval):
        from sovereign_compute import agent, service_order

        reviewed = inspect_agent(ledger, statement)
        if approval != reviewed["approval"]:
            raise ValueError("agent authorization differs from the reviewed mandate or certified head")
        state = ledger.state
        owner = statement["owner"]
        policy = state["accounts"][owner]["policy"]
        keys = self._unlock(name, passphrase)
        signatures = wallet.sign_message(ledger.crypto, keys, agent.message(statement),
                                         retired=state["retired_families"], policy=policy)
        agent._authorize(ledger, owner, signatures, agent.message(statement))
        result = {"statement": statement, "signatures": signatures}
        if statement["schema"] == agent.SERVICE_SCHEMA:
            result["service_approvals"] = {
                step["id"]: wallet.sign_message(
                    ledger.crypto, keys, service_order.message("consent-v1", service_order.consent(statement, step)),
                    retired=state["retired_families"], policy=policy)
                for step in statement["steps"] if step["kind"] == "service"}
        return result

    def sign_mission_tree(self, name, passphrase, ledger, review):
        from sovereign_compute import agent, mission_tree
        if "statement" in review:
            statement = review["statement"]
            expected = mission_tree.review(ledger, statement, review["root_node"])
            owner, data = statement["owner"], mission_tree.message(statement)
        else:
            expected = mission_tree.cancel_review(ledger, review["owner"], review["mission"])
            owner = expected["owner"]
            data = mission_tree.cancel_message(ledger.chain_id, expected["mission"], expected["version"])
        if canonical(review) != canonical(expected):
            raise ValueError("mission terms or native head differ from the exact reviewed approval")
        state = ledger._state
        signatures = wallet.sign_message(ledger.crypto, self._unlock(name, passphrase), data,
                                         retired=state["retired_families"], policy=state["accounts"][owner]["policy"])
        agent._authorize(ledger, owner, signatures, data)
        return signatures

    def revoke_agent(self, name, passphrase, ledger, mission, account, approval):
        from sovereign_compute import agent

        if approval != agent_revocation_review(ledger, mission, account)["approval"]:
            raise ValueError("agent revocation differs from the reviewed mission or certified head")
        state = ledger.state
        return wallet.sign_message(ledger.crypto, self._unlock(name, passphrase),
                                   agent.revoke_message(ledger.chain_id, mission),
                                   retired=state["retired_families"], policy=state["accounts"][account]["policy"])

    def policy(self, name, version=1):
        return make_policy(self._read(name)["keys"], version=version)


def inspect_agent(ledger, statement):
    """Bind the review to the exact native head and typed owner mandate."""
    from sovereign_compute import agent

    budget = agent.validate(ledger, statement)
    lots = budget.pop("asset_limits", None)
    displayed = {key: str(value) for key, value in budget.items()}
    if lots is not None:
        displayed["asset_limits"] = [{key: str(value) for key, value in lot.items()} for lot in lots]
    approval = digest("sovereign-wallet-agent-review-v1", [ledger.tip, statement])
    return {"approval": approval, "owner": statement["owner"], "principal": statement["principal"],
            "height": str(ledger.height), "expires": str(statement["expires"]),
            "objective": statement["objective"], "budget": displayed,
            "steps": [{"id": row["id"], "kind": row["kind"]} for row in statement["steps"]]}


def agent_revocation_review(ledger, mission, account):
    from sovereign_compute import native

    native.commitment(mission)
    _identifier(account, "agent mission owner")
    if account not in ledger.state["accounts"]:
        raise ValueError("agent mission owner is absent")
    return {"mission": mission, "account": account,
            "approval": digest("sovereign-wallet-agent-revoke-review-v1", [ledger.chain_id, ledger.tip, account, mission])}


def prepare(ledger, operation, actor, payload, *, valid_for=20):
    if operation not in OPERATIONS:
        raise ValueError("wallet only prepares owner-controlled transactions")
    request = custody.prepare_request(ledger, operation, actor, payload, valid_for=valid_for)
    checked = custody.inspect_request(ledger, request)
    return {"request": request, "review": checked}


def prepare_transfer_handoff(ledger, proposal, selected_account):
    """Rebuild an external suggestion from authenticated local state before human authorization."""
    _object(proposal, {"schema", "chain_id", "actor", "recipient", "amount", "fee"}, "transfer handoff")
    if (proposal["schema"] != TRANSFER_HANDOFF or proposal["chain_id"] != ledger.chain_id
            or proposal["actor"] != _identifier(selected_account, "selected account")):
        raise ValueError("transfer handoff differs from the selected account or pinned network")
    to = recipient(proposal["recipient"], ledger.chain_id, verified_ledger=ledger)
    amount, fee = parse_amount(proposal["amount"]), parse_amount(proposal["fee"])
    planned = prepare(ledger, "transfer", selected_account, {"to": to, "amount": amount})
    if planned["review"]["transaction"]["payload"].get("fee", 0) != fee:
        raise ValueError("suggested fee differs from the current network fee")
    return planned


def assemble(ledger, request, approved, fragments):
    signed = custody.combine_fragments(ledger, request, approved, fragments)
    return {"id": transaction_id(signed), "envelope": signed}


def sign_with_device(ledger, request, approved, algorithm, purpose, device):
    """Exchange two pinned transcripts with an explicitly selected custody device.

    The callback must display and confirm the reviewed intent before signing.
    Device selection and APDU framing belong to the provider-specific adapter.
    """
    review = custody.inspect_request(ledger, request)
    transcript = detached_signer.exchange(ledger, request, approved, "account", algorithm, purpose)
    signature = device(review, transcript)
    proof = detached_signer.exchange(ledger, request, approved, "account", algorithm, purpose, signature=signature)
    receipt = device(review, proof)
    return detached_signer.exchange(ledger, request, approved, "account", algorithm, purpose,
                                    signature=signature, receipt=receipt)


def certify(blocks, identity):
    """Find a transaction in a stream that the caller has already certified."""
    if type(identity) is not str or not _ID.fullmatch(identity):
        raise ValueError("enter the 64-character transaction ID")
    for block in blocks:
        for envelope in block["body"]["transactions"]:
            if transaction_id(envelope) == identity:
                return {"id": identity, "height": block["body"]["height"], "block_id": block_id(block["body"]),
                        "chain_id": block["body"]["chain_id"], "state": "verified"}
    return None


def activity(blocks, account, *, before=None, limit=24):
    """Summarize a descending stream of already certified blocks for one account."""
    _identifier(account, "activity account")
    _integer(limit, 1, 48, "activity page length")
    if before is not None:
        _object(before, {"height", "index"}, "activity cursor")
        previous = (_integer(before["height"], 1, label="activity height"),
                    _integer(before["index"], 0, 63, "activity position"))
    else:
        previous = None
    entries = []
    cursor = None
    for block in blocks:
        body = block["body"]
        height = body["height"]
        for index, item in reversed(tuple(enumerate(body["transactions"]))):
            if previous is not None and (height, index) >= previous:
                continue
            tx = item["body"]
            payload = tx["payload"]
            to = payload.get("to", payload.get("account"))
            payer = payload.get("fee_sponsor", {}).get("account")
            if account not in (tx["actor"], to, payer):
                continue
            if len(entries) == limit:
                return {"entries": entries, "next": cursor}
            entries.append({"id": transaction_id(item), "height": height, "index": index,
                            "operation": tx["kind"], "from": tx["actor"], "to": to,
                            **({"fee_sponsor": payer} if payer is not None else {}),
                            "amount": str(payload["amount"]) if "amount" in payload else None,
                            "fee": str(payload["fee"]) if "fee" in payload else None,
                            "block_id": block_id(body)})
            cursor = {"height": height, "index": index}
    return {"entries": entries, "next": None}


class _Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Gateway:
    """Submit public envelopes to an explicitly configured HTTPS origin."""

    def __init__(self, url, *, allow_loopback=False):
        if (type(url) is not str or not url.isascii() or not 1 <= len(url) <= 512
                or any(ord(ch) <= 32 or ord(ch) == 127 for ch in url) or "\\" in url):
            raise ValueError("configure an explicit HTTPS gateway origin")
        parsed = urlsplit(url)
        direct_local = allow_loopback and parsed.scheme == "http" and parsed.hostname == "127.0.0.1"
        if ((parsed.scheme != "https" and not direct_local) or not parsed.hostname or parsed.username or
                parsed.password or parsed.path not in ("", "/") or parsed.query or parsed.fragment
                or (parsed.port is not None and parsed.port < 1)):
            raise ValueError("configure an explicit HTTPS gateway origin")
        self.origin = url.rstrip("/")
        self.opener = build_opener(ProxyHandler({}), _Direct())

    def _request(self, route, data=None):
        body = None if data is None else canonical(data)
        request = Request(self.origin + route, body, headers={"Accept": "application/json",
                          "Content-Type": "application/json"}, method="GET" if body is None else "POST")
        try:
            deadline = monotonic() + 8
            with self.opener.open(request, timeout=8) as handle:
                raw = bytearray()
                while monotonic() < deadline and len(raw) <= MAX_BYTES:
                    part = handle.read1(min(65536, MAX_BYTES + 1 - len(raw)))
                    if not part:
                        return loads(bytes(raw))
                    raw.extend(part)
                raise ValueError("gateway response exceeded its time or byte bound")
        except HTTPError as error:
            error.close()
            raise ValueError("the configured admission gateway refused or did not answer") from error
        except OSError as error:
            raise ValueError("the configured admission gateway refused or did not answer") from error

    def head(self):
        head = _object(self._request("/v1/head"), {"chain_id", "height", "tip"}, "gateway head")
        custody._commitment(head["chain_id"], "gateway chain")
        custody._commitment(head["tip"], "gateway tip")
        _integer(head["height"], label="gateway height")
        return head

    @staticmethod
    def _receipt(record, identity):
        _object(record, {"id", "state", "admitted_height", "included_height", "included_block"}, "gateway receipt")
        if record["id"] != identity or type(record["state"]) is not str or record["state"] not in _RECEIPT_STATES:
            raise ValueError("gateway receipt differs from the signed transaction or supported statuses")
        admission = _integer(record["admitted_height"], label="gateway admission height")
        if record["state"] == "certified":
            _integer(record["included_height"], admission, label="gateway inclusion height")
            custody._commitment(record["included_block"], "gateway inclusion tip")
        elif record["included_height"] is not None or record["included_block"] is not None:
            raise ValueError("gateway returned inclusion fields for a pending transaction")
        return record

    def submit(self, item):
        return self._receipt(self._request("/v1/transactions", item), transaction_id(item))

    def receipt(self, identity):
        if type(identity) is not str or not _ID.fullmatch(identity):
            raise ValueError("invalid transaction ID")
        return self._receipt(self._request("/v1/transactions/" + identity), identity)
