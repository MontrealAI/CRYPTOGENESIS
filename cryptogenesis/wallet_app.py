"""Serve the self-custodial SOVEREIGN wallet to the operator's local browser."""

from argparse import ArgumentParser
from base64 import b64decode
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path
import re
import secrets
from threading import BoundedSemaphore, Lock
from time import time

from . import custody, wallet
from .codec import MAX_BYTES, canonical, loads
from .history_renewal import retained_checkpoint
from .ledger import _identifier, _object
from .wallet_sdk import Gateway, Vault, assemble, certify, inspect_receive, parse_amount, prepare, receive_card


ASSETS = {"/": ("index.html", "text/html; charset=utf-8"),
          "/wallet.css": ("wallet.css", "text/css; charset=utf-8"),
          "/wallet.js": ("wallet.js", "text/javascript; charset=utf-8")}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
       "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
_DECIMAL_LENGTH = re.compile(r"[0-9]{1,7}")


def _password(value):
    if type(value) is not str or not 1 <= len(value) <= 5464:
        raise ValueError("invalid local passphrase encoding")
    return b64decode(value, validate=True).decode("utf-8")


def _review(checked):
    body = checked["transaction"]
    payload = body["payload"]
    return {"approval": checked["request_id"], "operation": body["kind"], "actor": body["actor"],
            "recipient": payload.get("to", payload.get("account")), "amount": (
                str(payload["amount"]) if "amount" in payload else None),
            "fee": str(payload["fee"]) if "fee" in payload else "0",
            "total": str(payload["amount"] + payload.get("fee", 0)) if "amount" in payload else None,
            "expires": str(body["valid_until"]), "height": str(checked["anchor"]["height"]),
            "tip": checked["anchor"]["tip"], "proof_required": checked["possession_policy"] is not None}


class WalletHistory:
    def __init__(self, genesis, seals, trust, chain_id):
        from qualification.native_history import NativeHistory, seal_reader
        self.trust, self.chain_id = Path(trust), chain_id
        self.history = NativeHistory(genesis, chain_id, seal_reader(seals), retain_blocks=False)
        self.ledger()

    def ledger(self):
        pin = retained_checkpoint(self.trust)
        if pin["chain_id"] != self.chain_id:
            raise ValueError("wallet history belongs to a different pinned chain")
        if self.history.ledger.height != pin["height"] or self.history.ledger.tip != pin["block_id"]:
            self.history.advance(pin["height"], pin["block_id"], checkpoint=pin)
        return self.history.ledger

    def receipt(self, identity):
        self.ledger()
        return certify(self.history.blocks, identity)


class CheckpointWalletHistory:
    def __init__(self, genesis, chain_id, storage, policy, policy_pin, minimum_height=1):
        self.genesis, self.chain_id, self.storage = genesis, chain_id, storage
        self.policy, self.policy_pin, self.minimum_height = policy, policy_pin, minimum_height

    def _load(self):
        from qualification.checkpoint_sync import Follower
        follower = Follower(self.storage, self.genesis, self.chain_id, self.policy,
                            self.policy_pin, minimum_height=self.minimum_height)
        if not follower.base_height or int(time()) >= follower.valid_until:
            follower.close()
            raise ValueError("refresh the independently authenticated wallet checkpoint")
        return follower

    def ledger(self):
        with self._load() as follower:
            return follower.ledger

    def receipt(self, identity):
        with self._load() as follower:
            entries = follower.db.execute("SELECT content FROM seals ORDER BY height")
            return certify((loads(raw)["native_block"] for (raw,) in entries), identity)


class WalletApplication:
    def __init__(self, history, vault, gateway=None):
        self.history, self.vault, self.gateway = history, vault, gateway
        self.routes = {
            "overview": self.overview, "create": self.create, "restore": self.restore, "backup": self.backup,
            "receive": self.receive, "prepare": self.prepare, "inspect": self.inspect, "sign": self.sign,
            "assemble": self.assemble, "submit": self.submit, "verify": self.verify,
        }

    def overview(self, data):
        _object(data, {"account"}, "wallet selection")
        ledger = self.history.ledger()
        state = ledger.state
        account = None
        if data["account"]:
            name = _identifier(data["account"], "account")
            owner = state["accounts"].get(name)
            account = {"id": name, "active": owner is not None}
            if owner is not None:
                account.update(balance=str(owner["balance"]), nonce=str(owner["nonce"]),
                               recovery="recovery" in owner, policy_version=owner["policy"]["version"])
        metadata = ledger.genesis
        fees = metadata.get("native_fees")
        return {"account": account, "chain_id": ledger.chain_id, "tip": ledger.tip, "height": ledger.height,
                "fees": {name: str(fees[name]) for name in ("transfer", "registration")} if fees else None,
                "vaults": [entry["name"] for entry in self.vault.list()], "gateway": self.gateway is not None}

    def create(self, data):
        _object(data, {"name", "password"}, "wallet creation")
        result = self.vault.create(data["name"], _password(data["password"]))
        return {"name": result["name"]}

    def restore(self, data):
        _object(data, {"name", "backup", "password"}, "wallet restoration")
        result = self.vault.restore(data["name"], loads(data["backup"]), _password(data["password"]))
        return {"name": result["name"]}

    def backup(self, data):
        _object(data, {"name"}, "wallet backup")
        return self.vault.extract(data["name"])

    def receive(self, data):
        _object(data, {"account", "vault"}, "receiving identity")
        ledger = self.history.ledger()
        name = _identifier(data["account"], "receive account")
        entry = ledger.state["accounts"].get(name)
        policy = self.vault.policy(data["vault"], version=entry["policy"]["version"] if entry else 1)
        card = receive_card(ledger.chain_id, name, policy)
        return {"card": inspect_receive(card, ledger, fresh=entry is None), "active": entry is not None}

    def prepare(self, data):
        _object(data, {"operation", "actor", "input"}, "wallet intent")
        ledger = self.history.ledger()
        operation, actor, values = data["operation"], data["actor"], data["input"]
        if operation == "transfer":
            _object(values, {"to", "amount"}, "transfer fields")
            payload = {"to": values["to"], "amount": parse_amount(values["amount"])}
        elif operation == "sponsor_account":
            _object(values, {"card", "amount"}, "sponsorship fields")
            card = inspect_receive(loads(values["card"]), ledger, fresh=True)
            payload = {"account": card["account"], "policy": card["policy"], "amount": parse_amount(values["amount"])}
        elif operation in {"rotate", "recover", "set_recovery"}:
            _object(values, {"vault"}, "replacement key fields")
            owner = ledger.state["accounts"].get(actor)
            if owner is None:
                raise ValueError("account is absent from the certified ledger")
            version = owner["policy"]["version"] + (operation != "set_recovery")
            payload = {"policy": self.vault.policy(values["vault"], version=version)}
        else:
            _object(values, set(), "wallet operation fields")
            payload = {}
        planned = prepare(ledger, operation, actor, payload)
        return {"request": canonical(planned["request"]).decode("ascii"), "review": _review(planned["review"])}

    def inspect(self, data):
        _object(data, {"request"}, "wallet review")
        return _review(custody.inspect_request(self.history.ledger(), loads(data["request"])))

    def sign(self, data):
        _object(data, {"request", "approval", "credentials"}, "wallet authorization")
        items = data["credentials"]
        if type(items) is not list or not 1 <= len(items) <= 2:
            raise ValueError("select one or two signing roles")
        ledger = self.history.ledger()
        request = loads(data["request"])
        fragments, roles = [], set()
        for entry in items:
            _object(entry, {"vault", "password", "purpose"}, "wallet signing credential")
            purpose = entry["purpose"]
            if purpose in roles:
                raise ValueError("each signing role may be supplied once")
            roles.add(purpose)
            fragments.extend(self.vault.prove(entry["vault"], _password(entry["password"]), ledger, request,
                                              data["approval"], purpose))
        return {"fragments": canonical(fragments).decode("ascii")}

    def assemble(self, data):
        _object(data, {"request", "approval", "fragments"}, "wallet signature collection")
        batches = data["fragments"]
        if type(batches) is not list or not 1 <= len(batches) <= 4:
            raise ValueError("provide one to four bounded signing fragment bundles")
        fragments = []
        for bundle in batches:
            value = loads(bundle)
            if type(value) is not list:
                raise ValueError("invalid signing fragment bundle")
            fragments.extend(value)
        result = assemble(self.history.ledger(), loads(data["request"]), data["approval"], fragments)
        return {"id": result["id"], "envelope": canonical(result["envelope"]).decode("ascii")}

    def submit(self, data):
        _object(data, {"envelope"}, "wallet publication")
        if self.gateway is None:
            raise ValueError("set the wallet's authorized transaction gateway")
        envelope = loads(data["envelope"])
        self.history.ledger().prepare_block([envelope])
        return self.gateway.submit(envelope)

    def verify(self, data):
        _object(data, {"id"}, "transaction receipt lookup")
        verified = self.history.receipt(data["id"])
        reported = None
        if verified is None and self.gateway:
            try:
                reported = self.gateway.receipt(data["id"])["state"]
            except (KeyError, ValueError):
                pass
        return {"certificate": verified, "gateway_report": reported}


class WalletServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 8

    def __init__(self, application, port=0):
        self.wallet = application
        self.token = secrets.token_urlsafe(32)
        self.clients = BoundedSemaphore(8)
        self.operation = Lock()
        super().__init__(("127.0.0.1", port), WalletHandler)
        self.authority = "127.0.0.1:" + str(self.server_port)
        self.origin = "http://" + self.authority

    def process_request(self, request, address):
        if not self.clients.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.clients.release()
            raise

    def process_request_thread(self, request, address):
        try:
            request.settimeout(5)
            super().process_request_thread(request, address)
        finally:
            self.clients.release()


class WalletHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def _send(self, code, content, kind):
        self.close_connection = True
        self.send_response(code)
        for name, value in (("Content-Type", kind), ("Content-Length", str(len(content))), ("Connection", "close"),
                            ("Content-Security-Policy", CSP), ("X-Content-Type-Options", "nosniff"),
                            ("Referrer-Policy", "no-referrer"), ("Cache-Control", "no-store"),
                            ("Cross-Origin-Resource-Policy", "same-origin"), ("X-Frame-Options", "DENY")):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(content)

    def _json(self, code, record):
        self._send(code, canonical(record), "application/json")

    def _trusted(self):
        return (self.headers.get_all("Host", []) == [self.server.authority]
                and self.headers.get_all("Origin", []) in ([], [self.server.origin])
                and self.headers.get_all("Sec-Fetch-Site", []) in ([], ["same-origin"], ["none"]))

    def do_GET(self):
        if not self._trusted():
            return self._json(403, {"error": "local wallet origin required"})
        asset = ASSETS.get(self.path)
        if asset is None:
            return self._json(404, {"error": "wallet route not found"})
        name, content_type = asset
        self._send(200, files("cryptogenesis").joinpath("wallet_web", name).read_bytes(), content_type)

    def do_POST(self):
        header = self.headers.get_all("Authorization", [])
        if (not self._trusted() or len(header) != 1 or not header[0].isascii()
                or not compare_digest(header[0], "Bearer " + self.server.token)):
            return self._json(403, {"error": "local wallet session required"})
        route = self.server.wallet.routes.get(self.path[5:]) if self.path.startswith("/api/") else None
        if route is None:
            return self._json(404, {"error": "wallet route not found"})
        sizes = self.headers.get_all("Content-Length", [])
        if (self.headers.get_all("Content-Type", []) != ["application/json"]
                or self.headers.get_all("Transfer-Encoding", []) or len(sizes) != 1
                or not _DECIMAL_LENGTH.fullmatch(sizes[0]) or not 1 <= int(sizes[0]) <= MAX_BYTES):
            return self._json(400, {"error": "bounded JSON request required"})
        try:
            raw = self.rfile.read(int(sizes[0]))
            if len(raw) != int(sizes[0]):
                raise ValueError("incomplete wallet request")
            data = loads(raw)
            if not self.server.operation.acquire(blocking=False):
                return self._json(503, {"error": "wallet is processing another operation"})
            try:
                result = route(data)
            finally:
                self.server.operation.release()
            self._json(200, result)
        except (ValueError, OSError, KeyError, TypeError) as error:
            self._json(400, {"error": str(error).encode("ascii", "replace").decode("ascii")[:256]})


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--genesis", type=Path, required=True)
    parser.add_argument("--seals", type=Path)
    parser.add_argument("--trust-state", type=Path)
    parser.add_argument("--follower", type=Path)
    parser.add_argument("--witness-policy", type=Path)
    parser.add_argument("--witness-pin")
    parser.add_argument("--minimum-height", type=int, default=1)
    parser.add_argument("--chain-id", required=True)
    parser.add_argument("--vault", type=Path, required=True)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--gateway")
    parser.add_argument("--valueless-loopback-gateway", action="store_true")
    args = parser.parse_args(argv)
    try:
        genesis = wallet.read_json(args.genesis)
        if args.follower:
            if args.seals or args.trust_state or not (args.witness_policy and args.witness_pin):
                parser.error("checkpoint wallet requires its independent witness policy and pin")
            chain = CheckpointWalletHistory(genesis, args.chain_id, args.follower, wallet.read_json(args.witness_policy),
                                            args.witness_pin, args.minimum_height)
        else:
            if not (args.seals and args.trust_state):
                parser.error("provide certified seals and protected witness trust or a checkpoint follower")
            chain = WalletHistory(genesis, args.seals, args.trust_state, args.chain_id)
        gateway = Gateway(args.gateway, allow_loopback=args.valueless_loopback_gateway) if args.gateway else None
        application = WalletApplication(chain, Vault(args.vault, chain.ledger().crypto), gateway)
        with WalletServer(application, args.port) as server:
            print(server.origin + "/#" + server.token, flush=True)
            server.serve_forever()
    except (ValueError, OSError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
