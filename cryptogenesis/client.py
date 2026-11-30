"""Local GENESIS RPC and transaction construction for SDK and operator tools."""

from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from . import codec, crypto, ledger

MAX_RESPONSE = 8 * 1024 * 1024


class RPCError(ValueError):
    def __init__(self, status, detail):
        self.status = status
        super().__init__(str(detail))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def request(base, path, payload=None, timeout=15):
    uri = urlsplit(base)
    if (uri.scheme != "http" or uri.hostname != "127.0.0.1"
            or uri.netloc != f"127.0.0.1:{uri.port}"
            or uri.port is None or uri.path or uri.query or uri.fragment):
        raise ValueError("RPC must use an explicit loopback HTTP port")
    if not path.startswith("/") or path.startswith("//"):
        raise ValueError("RPC requires an absolute endpoint path")
    data = None if payload is None else codec.canonical(payload)
    req = Request(base + path, data=data, headers={"Content-Type": "application/json"})
    opener = build_opener(ProxyHandler({}), NoRedirect())
    try:
        with opener.open(req, timeout=timeout) as response:
            return _read(response)
    except HTTPError as exc:
        with exc:
            try:
                body = _read(exc)
            except ValueError:
                body = None
            detail = body.get("error", exc.reason) if isinstance(body, dict) else exc.reason
            raise RPCError(exc.code, detail) from exc


def _read(response):
    body = response.read(MAX_RESPONSE + 1)
    if len(body) > MAX_RESPONSE:
        raise ValueError("RPC response exceeds its byte limit")
    return codec.loads(body)


def envelope(body, private_keys, signers, proof_keys=None, proof_signers=()):
    transaction = {
        "body": body,
        "signatures": crypto.sign(private_keys, ledger.tx_message(body), signers),
    }
    if proof_keys is not None:
        transaction["proof"] = crypto.sign(proof_keys, ledger.proof_message(body), proof_signers)
    return transaction


def action_body(state, kind, **fields):
    return {
        "kind": kind, "network": state["network"], "genesis_hash": state["genesis_hash"],
        "epoch": state["epoch"], **fields,
    }


def transfer(state, keys, account, to, amount):
    body = action_body(
        state, "transfer", account=account, nonce=state["accounts"][account]["nonce"],
        to=to, amount=amount,
    )
    return envelope(body, keys, state["active"][:2])
