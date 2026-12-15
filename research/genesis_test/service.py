"""Private Linux TEST appliance. Only binds loopback. No production mode."""
import argparse
import fcntl
import os
import re
import signal
import ssl
import subprocess
import time
from collections import deque
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from cryptogenesis import archive, browser_access, codec, history, ledger, submission, wallet
from cryptogenesis import history_renewal as renewal, wallet_enrollment as enrollment
from cryptogenesis import wallet_network, wallet_sdk
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.native_relay import PeerRelay
from qualification.peer_tls_fixture import OBSERVER, lab_transport
from qualification.sovereign_key_recovery.reference import candidate_account_id
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger

ROLES = tuple(f"validator-{i}" for i in range(4))
HERE = Path(__file__).resolve().parent
NAME = "SOVEREIGN 3.3.3 / private payment TEST / no value"
CRYPTO = StandardCrypto()


def initialize(root):
    root.mkdir(mode=0o700)
    governors = tuple(f"governor-{i}" for i in range(4))
    accounts = ("sponsor", "recipient", "treasury")
    keys = {n: wallet.new_keys(CRYPTO, ledger.PQ_ONLY_ALGORITHMS)
            for n in (*ROLES, *governors, *accounts, "issuer")}

    def policy(n):
        return ledger.make_policy(keys[n].values())

    genesis = ledger.make_genesis(
        {n: {"balance": 10000 if n == "sponsor" else 0, "policy": policy(n)} for n in accounts},
        {n: policy(n) for n in ROLES}, name=NAME, pq_only=True, validator_replacement=True,
        native_rounds=True, sustained_rounds=True, governors={n: policy(n) for n in governors},
        native_asset={"symbol": "TEST", "decimals": 0},
        native_fees={"collector": "treasury", "transfer": 9, "registration": 14},
        native_batch={"max_transfers": 4, "collect_ms": 1300})
    chain = StandardNativeLedger(genesis, CRYPTO)
    witness_policy, witnesses = renewal._fixture_policy(chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, CRYPTO)
    for name, pair in {**keys, **witnesses}.items():
        wallet.save_wallet(root / name, pair)
    profile = dict(schema=wallet_network.PROFILE, chain_id=chain.chain_id, genesis=genesis,
                   witness_policy=witness_policy, witness_pin=history.policy_digest(witness_policy),
                   minimum_height=1)
    wallet.write_json(root / "profile.json", profile)
    subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
                    "-nodes", "-days", "2", "-subj", "/CN=127.0.0.1", "-addext",
                    "subjectAltName=IP:127.0.0.1", "-keyout", str(root / "tls.key"),
                    "-out", str(root / "tls.crt")], check=True)
    return wallet_network.profile_pin(profile)


class Cohort(LiveNetwork):
    def stage_wallet(self, identity, version, keys):
        path = self.root / identity / f"wallet-{version}.json"
        if not path.exists():
            return super().stage_wallet(identity, version, keys)
        if ledger.make_policy(wallet.load_wallet(path, CRYPTO).values()) != self.genesis["validators"][identity]:
            raise ValueError("unexpected validator")


class Service:
    def __init__(self, stack, root, pin, first):
        self.root = root
        self.pin = pin
        self.profile = p = wallet.read_json(root / "profile.json")
        genesis = p["genesis"]
        initial = StandardNativeLedger(genesis, CRYPTO)
        if (wallet_network.profile_pin(p) != pin or not browser_access.test_network(initial)
                or genesis["name"] != NAME or genesis["native_asset"] != {"symbol": "TEST", "decimals": 0}
                or initial.chain_id != p["chain_id"] or "financial_authority" in genesis):
            raise ValueError("wrong TEST profile")
        self.trust = root / "trust"
        self.policy = p["witness_policy"]
        self.keys = {n: wallet.load_wallet(root / n, CRYPTO)
                     for n in ("issuer", "sponsor", *self.policy["witnesses"])}
        if not first:
            paths = ["1.json", "pool/pool.sqlite", "faucet/enrollment.sqlite", "trust"]
            for name in ROLES:
                paths.extend(f"peers/{name}/{file}" for file in ("wallet-1.json", "native", "seals", "status.json"))
            for f in paths:
                if not (root / f).exists():
                    raise ValueError("incomplete TEST volume")
        tls = Path(stack.enter_context(TemporaryDirectory(dir=root))) / "transport"
        peers = stack.enter_context(Cohort(root / "peers", initial,
                                         {n: wallet.load_wallet(root / n, CRYPTO) for n in ROLES}))
        peers.transport = lab_transport(tls, peers.endpoints)
        peers.client = peers.transport.client(OBSERVER)
        peers.start(ROLES)
        self.peer_pids = [peers.members[n].pid for n in ROLES]
        ingress = root / "peers" / ROLES[0]
        if first:
            body = initial.transaction("transfer", "sponsor", {"to": "recipient", "amount": 1})
            item = ledger.envelope(body, wallet.sign_message(CRYPTO, self.keys["sponsor"], ledger.tx_message(body)))
            if not submit(ingress, item, standard=True)["accepted"]:
                raise RuntimeError("first transfer refused")
            peers.collect(1, ROLES)
        for name in ROLES:
            peers.status(name, 1)
        self.relay = PeerRelay(genesis, initial.chain_id, ingress)
        stack.callback(self.relay.history.close)
        self.pool = submission.TransactionPool(root / "pool", initial.chain_id)
        faucet = dict(schema=enrollment.POLICY, chain_id=initial.chain_id, sponsor="sponsor",
                      issuer=ledger.make_policy(self.keys["issuer"].values()), amount=100,
                      fee_limit=14, budget=114 * 16, valid_until=64)
        self.broker = enrollment.SponsoredEnrollment(root / "faucet", faucet, enrollment.policy_pin(faucet),
                                                     self.pool, self.fragments)
        self.bundle = None
        self.refresh(first)
        anchor = wallet.read_json(root / "1.json")
        first_block, _ = history.authenticate(self.policy, p["witness_pin"], anchor,
                                              at_unix=anchor["statement"]["issued_at"])
        if first_block["height"] != 1 or first_block["block_id"] != ledger.block_id(self.blocks[0]["body"]):
            raise ValueError("first block changed")

    def fragments(self, chain, request, approved):
        return [wallet_sdk._fragment(chain, request, approved, key, "authorize")
                for key in self.keys["sponsor"].values()]

    def refresh(self, first=False):
        floor = None if first else submission.retained_checkpoint(self.trust)
        self.chain, self.blocks = self.relay.snapshot(floor)
        now = int(time.time())
        if (self.bundle and self.bundle["statement"]["block_id"] == self.chain.tip
                and self.bundle["statement"]["valid_until"] > now + 60):
            return
        path = self.root / "history.jsonl"
        with TemporaryDirectory(dir=self.root) as temp:
            tmp = Path(temp) / "history"
            archive.write_archive(tmp, self.chain.genesis, list(self.blocks))
            os.replace(tmp, path)
        pin = self.profile["witness_pin"]
        statement = history.create_statement(path, self.policy, pin, expected_tip=self.chain.tip,
                                             issued_at=now, valid_until=now+3600, backend=CRYPTO)
        bundle = history.assemble([history._sign(n, self.keys[n], statement, self.policy, CRYPTO)
                                   for n in list(self.policy["witnesses"])[:2]])
        if first:
            renewal.bootstrap(self.trust, path, self.policy, pin, bundle, at_unix=now)
        else:
            renewal.advance(self.trust, path, bundle, at_unix=now)
        saved = self.root / f"{self.chain.height}.json"
        if not saved.exists():
            wallet.write_json(saved, bundle)
        self.bundle = bundle

    def drive(self):
        self.refresh()
        # Keep admission and proof publication on the very same witnessed head.
        def witnessed(floor):
            if floor["height"] != self.chain.height or floor["block_id"] != self.chain.tip:
                raise ValueError("unwitnessed relay head")
            return self.chain, self.blocks

        try:
            self.pool.drive_native(witnessed, self.relay.offer, self.trust)
        except TimeoutError:
            # The exact signed envelope remains durable while ingress is down.
            return

    def proof(self, tx):
        receipt = self.pool.receipt(tx)
        if not receipt or receipt["state"] != "certified":
            return {"state": receipt["state"] if receipt else "unknown"}
        height = receipt["included_height"]
        block = self.blocks[height-1]
        path = self.root / f"{height}.json"
        if not path.is_file():
            return {"state": "unavailable"}
        checkpoint = wallet.read_json(path)
        return {"packet": dict(schema=submission.SETTLEMENT_SCHEMA, checkpoint=checkpoint,
                               blocks=[block["body"]], id=tx), "certificate": block["certificate"]}

    def request(self, path, data):
        self.refresh()
        if path == "/accounts":
            names = data["accounts"]
            if type(names) is not list or not all(type(n) is str for n in names):
                raise ValueError("invalid account selection")
            return submission.browser_checkpoint(self.chain, self.bundle, names)
        if path == "/send":
            if self.chain.height >= 64:
                prior = self.pool.receipt(submission.transaction_id(data))
                if prior is None:
                    raise ValueError("private session complete")
                return prior
            if data["body"]["kind"] != "transfer":
                raise ValueError("transfers only")
            return self.pool.submit(data, self.chain)
        if path not in ("/quote", "/fund"):
            raise ValueError("unknown action")
        card = data["card"]
        keys = {k: SimpleNamespace(algorithm=k, public_key=v) for k, v in card["policy"]["keys"].items()}
        if candidate_account_id(self.chain.chain_id, keys) != card["account"]:
            raise ValueError("wrong address")
        st = dict(schema=enrollment.GRANT, policy=self.broker.pin, card=card["fingerprint"], valid_until=64)
        grant = dict(statement=st, signatures=wallet.sign_message(CRYPTO, self.keys["issuer"],
                                                                 enrollment.grant_message(st)))
        if path == "/fund":
            return self.broker.enroll(self.chain, card, grant, data["request"], data["proofs"])
        prior = self.broker.resume(self.chain, card, grant)
        if prior:
            return prior
        return {"request": self.broker.prepare(self.chain, card, grant)["request"],
                "view": submission.browser_checkpoint(self.chain, self.bundle, ["sponsor"])}


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *args):
        pass

    def reply(self, obj, mime="application/json", code=200):
        raw = obj if isinstance(obj, bytes) else codec.canonical(obj)
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; "
                         "base-uri 'none'; form-action 'none'; object-src 'none'")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        app = self.server.app
        times = self.server.times
        while times and times[0] < time.monotonic() - 60:
            times.popleft()
        if len(times) >= 180:
            return self.reply({}, code=429)
        times.append(time.monotonic())
        host = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") != host:
            return self.reply({}, code=403)
        if self.command == "POST":
            if (self.headers.get("Origin") != "https://" + host or
                    self.headers.get("Content-Type") != "application/json"):
                return self.reply({}, code=403)
            try:
                size = int(self.headers["Content-Length"])
                if not 0 < size <= 131072:
                    raise ValueError("size")
                result = app.request(self.path, codec.loads(self.rfile.read(size)))
            except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
                return self.reply({}, code=400)
            return self.reply(result)
        if self.path in ("/", "/index.html", "/fr.html"):
            lang = "fr" if self.path == "/fr.html" else "en"
            page = (HERE / "index.html").read_text(encoding="utf-8").replace("@lang", lang).replace("@pin", app.pin)
            return self.reply(page.encode(), "text/html")
        if self.path in ("/app.js", "/style.css"):
            path = self.server.js if self.path == "/app.js" else HERE / "style.css"
            return self.reply(path.read_bytes(), "text/javascript" if path == self.server.js else "text/css")
        if self.path == "/profile":
            return self.reply(app.profile)
        if re.fullmatch("/proof/[0-9a-f]{64}", self.path):
            return self.reply(app.proof(self.path[7:]))
        return self.reply({}, code=404)

    do_POST = do_GET


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("js", type=Path)
    parser.add_argument("--port", type=int, default=8443)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--init", action="store_true")
    mode.add_argument("--pin")
    args = parser.parse_args()
    os.umask(0o077)
    root = args.root.resolve()
    if not args.js.is_file():
        parser.error("build the browser adapter first")
    if not args.init and (root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077):
        parser.error("private operator-owned TEST directory required")
    pin = initialize(root) if args.init else args.pin
    running = True

    def stop(*_):
        nonlocal running
        running = False

    with ExitStack() as stack:
        lock = stack.enter_context((root / "lock").open("a"))
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        service = Service(stack, root, pin, args.init)
        server = stack.enter_context(HTTPServer(("127.0.0.1", args.port), Handler))
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(root / "tls.crt", root / "tls.key")
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        server.socket.settimeout(4)
        server.timeout = .3
        server.app, server.js, server.times = service, args.js, deque()
        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        print("READY", pin, server.server_port, *service.peer_pids, flush=True)
        next_drive = 0
        while running:
            server.handle_request()
            if time.monotonic() >= next_drive:
                service.drive()
                next_drive = time.monotonic() + .55


if __name__ == "__main__":
    main()
