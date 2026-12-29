"""Opt-in private TEST wallet. Local participant signing, independently replayed receipts.

Use distinct persistent wallet and wrapping-key volumes. Only owner.json goes to
the installer. Obtain the Genesis SHA-256 and TLS trust file independently.
This client has one writer on one volume. A copied volume is not a remote fence.
"""
import argparse
from contextlib import contextmanager
import fcntl
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import ssl
import stat
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.crypto import KeyPair, OpenSSLCrypto
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS, block_id, envelope, make_policy, tx_message
from . import node, profile
from .custody import publish, require


GRANT, FEE = 10000, 9
DOMAIN = canonical([profile.SCHEMA, "visitor", "private-test-client-v1"])
DEFAULT_URL = "https://node1:8443"


def _seal(box, value, context):
    nonce = secrets.token_bytes(12)
    return nonce + box.encrypt(nonce, canonical(value), DOMAIN + canonical(context))


def _open(box, path, context):
    raw = _read(path)
    return loads(box.decrypt(raw[:12], raw[12:], DOMAIN + canonical(context)))


def _read(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        s = os.fstat(f.fileno())
        require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and 0 < s.st_size <= MAX_BYTES,
                "invalid TEST wallet record")
        raw = f.read(MAX_BYTES + 1)
        require(len(raw) == s.st_size, "incomplete wallet record")
        return raw


@contextmanager
def _lock(data, wrapping):
    data, wrapping = (Path(p).resolve(strict=True) for p in (data, wrapping))
    require(data.is_dir() and wrapping.is_dir() and not data.samefile(wrapping)
            and data not in wrapping.parents and wrapping not in data.parents,
            "separate wallet and wrapping volumes required")
    fd = os.open(data, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield data, wrapping
    finally:
        os.close(fd)


def bootstrap(data, wrapping, owner_path):
    """Generate a distinct TEST-only pair. Export only its public ledger policy."""
    with _lock(data, wrapping) as (root, wrap):
        owner = Path(owner_path)
        dest = owner.parent.resolve(strict=True)
        require(owner.name == "owner.json" and not os.path.lexists(owner)
                and all(d != dest and d not in dest.parents for d in (root, wrap)),
                "choose a fresh owner.json outside both private volumes")
        require(not any(root.iterdir()) and not any(wrap.iterdir()), "refuse wallet replacement")
        crypto = OpenSSLCrypto()
        keys = [crypto.generate(alg) for alg in PQ_ONLY_ALGORITHMS]
        policy = make_policy(keys)
        material = [[k.algorithm, k.private_pem.decode("ascii"), k.public_key] for k in keys]
        secret = AESGCM.generate_key(bit_length=256)
        publish(wrap / "key", secret)
        publish(root / "vault", _seal(AESGCM(secret), material, "visitor"))
        publish(owner, canonical(policy))
        return policy


class _Endpoint:
    """Direct TLS only. No redirects, ambient proxy, default CAs or retries."""
    def __init__(self, base_url, ca_path):
        match = re.fullmatch(r"https://(node1|127\.0\.0\.1):([1-9][0-9]{0,4})/?", base_url)
        require(match is not None, "private TEST HTTPS endpoint required")
        self.host, self.port = match[1], int(match[2])
        require(self.port <= 65535 and (self.host == "127.0.0.1" or self.port == 8443),
                "unexpected TEST endpoint")
        self.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.tls.minimum_version = ssl.TLSVersion.TLSv1_3
        self.tls.hostname_checks_common_name = False
        self.tls.load_verify_locations(cafile=os.fspath(ca_path))

    def request(self, path, payload=None, *, missing_ok=False, disconnect=False):
        con = http.client.HTTPSConnection(self.host, self.port, context=self.tls, timeout=60)
        try:
            if payload is None:
                con.request("GET", path)
            else:
                require(path == "/submit", "invalid submission route")
                con.request("POST", path, body=payload, headers={"Content-Type": "application/json"})
                if disconnect:
                    # The test closes the transport before reading any HTTP response.
                    # The caller cannot infer whether the server received this intent.
                    return None
            reply = con.getresponse()
            if missing_ok and reply.status == 404:
                return None
            if payload is not None:
                # A response alone can never establish settlement.
                return reply.status
            if reply.status != 200:
                raise OSError("TEST service has not provided the requested record")
            size = reply.length
            require(size is not None and 0 < size <= MAX_BYTES, "invalid public record length")
            raw = reply.read(MAX_BYTES + 1)
            require(len(raw) == size and canonical(loads(raw)) == raw, "invalid canonical record")
            return raw
        finally:
            con.close()


def _sync(api, root, pin, policy):
    from .continuity import replay

    head_raw = api.request("/head.json")
    height = loads(head_raw)["height"]
    require(type(height) is int and node.END <= height <= node.END + GRANT // (1 + FEE),
            "head outside the funded TEST sequence")
    origin = api.request("/genesis.json")
    require(profile.sha(origin) == pin, "Genesis differs from independently supplied pin")
    g = loads(origin)
    require(profile.selected(g) and g["accounts"]["visitor"]["policy"] == policy,
            "visitor identity is not enrolled on the selected TEST network")
    cache = root / "history"
    cache.mkdir(exist_ok=True, mode=0o700)
    require(not cache.is_symlink(), "unexpected history location")
    # Keep only verified immutable history. An incomplete download cannot
    # poison the next attempt. Every sync replays from the pinned origin.
    with TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp)
        publish(stage / "genesis.json", origin)
        for i in range(1, height + 1):
            for name in (f"block-{i}", f"witness-{i}"):
                local = cache / name
                raw = _read(local) if local.exists() else api.request("/" + name)
                publish(stage / name, raw)
        ledger = replay(stage, pin, until=height)
        require(canonical(node.checkpoint(ledger)) == head_raw, "verified history and head disagree")
        require(not (cache / f"block-{height + 1}").exists(), "head predates local history")
        for f in stage.iterdir():
            publish(cache / f.name, _read(f))
    account = ledger.state["accounts"]["visitor"]
    require(account["policy"] == policy and account["nonce"] == height - node.END,
            "unexpected participant policy or sequence")
    spent = 0
    for n in range(node.END + 1, height + 1):
        tx, = node.read(cache / f"block-{n}")["body"]["transactions"]
        body = tx["body"]
        payload = body["payload"]
        amount = payload.get("amount")
        require(body["actor"] == "visitor" and body["kind"] == "transfer"
                and body["valid_until"] == n and type(amount) is int and amount > 0
                and payload == {"to": "builder", "amount": amount, "fee": FEE},
                "unexpected TEST payment")
        spent += amount + FEE
    require(0 <= spent <= GRANT and account["balance"] == GRANT - spent, "budget mismatch")
    publish(root / "binding", canonical([pin, ledger.chain_id]))
    return ledger


def _wallet(root, wrap, pin):
    require(re.fullmatch("[0-9a-f]{64}", pin) and pin != "0" * 64, "need independent Genesis SHA-256")
    if (root / "binding").exists():
        require(loads(_read(root / "binding"))[0] == pin, "different TEST origin")
    box = AESGCM(_read(wrap / "key"))
    keys = [KeyPair(a, k.encode("ascii"), v) for a, k, v in _open(box, root / "vault", "visitor")]
    require(tuple(k.algorithm for k in keys) == PQ_ONLY_ALGORITHMS, "unexpected TEST policy")
    return box, keys


def _journal(root):
    intents = set(root.glob("intent-*"))
    count = len(intents)
    require(intents == {root / f"intent-{n}" for n in range(count)}, "missing durable intent")
    confirmed = set(root.glob("final-*"))
    require(len(confirmed) in (count, count - 1)
            and confirmed == {root / f"final-{n}" for n in range(len(confirmed))},
            "incomplete finality records")
    return count, len(confirmed)


def _resolve(api, root, pin, policy, item):
    txid = profile.sha(canonical(item))
    pending = {"status": "PENDING", "id": txid}
    proof = api.request("/receipt/" + txid, missing_ok=True)
    ledger = _sync(api, root, pin, policy)
    height = item["body"]["valid_until"]
    if proof is None:
        return pending
    require(ledger.height >= height, "receipt ahead of witnessed head")
    block = node.read(root / "history" / f"block-{height}")["body"]
    receipt = {"id": txid, "height": height, "block": block_id(block)}
    require(block["transactions"] == [item] and proof == canonical(receipt),
            "indexed receipt differs from exact replayed payment")
    nonce = item["body"]["nonce"]
    publish(root / f"final-{nonce}", proof)
    return {**receipt, "status": "FINALIZED", "verified_tip": node.checkpoint(ledger),
            "amount": item["body"]["payload"]["amount"], "fee": FEE,
            "balance_atoms": ledger.state["accounts"]["visitor"]["balance"]}


def send(base_url, ca_path, data, wrapping, genesis_sha256, amount, *, lose_response=False):
    """One next-height intent. Once journaled it can only be looked up, never reposted."""
    require(type(amount) is int and 1 <= amount <= GRANT - FEE, "amount exceeds TEST budget")
    with _lock(data, wrapping) as (root, wrap):
        count, final = _journal(root)
        require(count == final, "unresolved submission, use reconcile")
        box, keys = _wallet(root, wrap, genesis_sha256)
        policy = make_policy(keys)
        api = _Endpoint(base_url, ca_path)
        ledger = _sync(api, root, genesis_sha256, policy)
        account = ledger.state["accounts"]["visitor"]
        require(account["nonce"] == count and amount + FEE <= account["balance"],
                "reconcile wallet history or reduce debit")
        body = ledger.transaction("transfer", "visitor", {"to": "builder", "amount": amount,
                                                           "fee": FEE}, valid_for=1)
        item = envelope(body, {k.algorithm: ledger.crypto.sign(k, tx_message(body)) for k in keys})
        ledger.prepare_block([item])
        raw = canonical(item)
        publish(root / f"intent-{count}", _seal(box, item, [genesis_sha256, count]))
        pending = {"status": "PENDING", "id": profile.sha(raw)}
        try:
            api.request("/submit", raw, disconnect=lose_response)
            if not lose_response:
                return _resolve(api, root, genesis_sha256, policy, item)
        except (OSError, http.client.HTTPException):
            pass
        return pending


def reconcile(base_url, ca_path, data, wrapping, genesis_sha256):
    """Read-only network operation, including on an already reconciled receipt."""
    with _lock(data, wrapping) as (root, wrap):
        count, _ = _journal(root)
        require(count, "no wallet submission")
        box, keys = _wallet(root, wrap, genesis_sha256)
        item = _open(box, root / f"intent-{count-1}", [genesis_sha256, count-1])
        return _resolve(_Endpoint(base_url, ca_path), root, genesis_sha256, make_policy(keys), item)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("bootstrap", "send", "reconcile"):
        sub = commands.add_parser(name)
        sub.add_argument("--data", type=Path, default=Path("/wallet"))
        sub.add_argument("--wrapping", type=Path, default=Path("/wrapping"))
        if name == "bootstrap":
            sub.add_argument("--owner", type=Path, default=Path("/config/owner.json"))
        else:
            sub.add_argument("--url", default=DEFAULT_URL)
            sub.add_argument("--ca", type=Path, default=Path("/config/ca.crt"))
            sub.add_argument("--genesis", required=True)
            if name == "send":
                sub.add_argument("--amount", required=True, type=int, help="TEST atoms excluding fee")
                sub.add_argument("--lose-response", action="store_true")
    a = parser.parse_args()
    if a.command == "bootstrap":
        policy = bootstrap(a.data, a.wrapping, a.owner)
        result = {"status": "CREATED", "policy_sha256": profile.sha(canonical(policy))}
    else:
        args = a.url, a.ca, a.data, a.wrapping, a.genesis
        result = (send(*args, a.amount, lose_response=a.lose_response)
                  if a.command == "send" else reconcile(*args))
    print(json.dumps(result, sort_keys=True), flush=True)
