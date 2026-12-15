"""Private Linux TEST appliance. Only binds loopback. No production mode."""
import argparse
import fcntl
import hashlib
from importlib.metadata import distribution
import json
from threading import Thread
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
SOURCE = "f1451c5747db481977bc0b1bf2aac89130108ad7"
WHEEL = "ddc362a25a0e2c180ce6591ddffa03506b5bedab456c450f81e862fdd58aaaff"
APP = "71dff94019453fa4b383821e88b7f8b483b8ae8c312879f8a1dc438c13589be6"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stage(root, pin, args):
    first = wallet.read_json(root / "1.json")["statement"]
    gateway = f"https://127.0.0.1:{args.port}"
    site = f"https://127.0.0.1:{args.preview_port}" if args.preview_port else gateway
    prefix = "/CRYPTOGENESIS/test/" if args.preview_port else "/"
    files = {"style.css": (HERE / "style.css").read_bytes(), "app.js": args.js.read_bytes()}
    if sha(files["app.js"]) != APP:
        raise ValueError("adapter changed while staging")
    template = (HERE / "index.html").read_text(encoding="utf-8")
    for name, lang in (("index.html", "en"), ("fr.html", "fr")):
        files[name] = (template.replace("@lang", lang).replace("@pin", pin)
                       .replace("@gateway", gateway).replace("@first", first["block_id"]).encode())
    binding = dict(schema="private-test-1", source=SOURCE, wheel=WHEEL, chain_id=first["chain_id"],
                   profile_pin=pin, first_block=first["block_id"], checkpoint=sha((root / "1.json").read_bytes()),
                   gateway=gateway, site=site + prefix, service=sha(Path(__file__).read_bytes()),
                   assets={key: sha(value) for key, value in files.items()})
    path = root / "deployment.json"
    if args.init:
        wallet.write_json(path, binding)
    elif binding != wallet.read_json(path):
        raise ValueError("private deployment changed")
    return gateway, site, {prefix + k: v for k, v in files.items()}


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

    def fragments(self, chain, request, approved):
        return [wallet_sdk._fragment(chain, request, approved, key, "authorize")
                for key in self.keys["sponsor"].values()]

    def replay_floor(self, now):
        # An expired record may constrain replay, never authorize serving or admission.
        record = renewal._read_state(self.trust / renewal.STATE_NAME, CRYPTO)
        if now < record["last_verified_at"] or record["policy"] != self.policy:
            raise ValueError("clock rollback or unexpected witness policy")
        if self.bundle is not None and history.retained_anchor(self.bundle["statement"]) != record["anchor"]:
            raise ValueError("protected floor changed during service")
        renewal._verify_record_evidence(self.trust, record, record["last_verified_at"], CRYPTO)
        return {"schema": 1, **{k: record["anchor"][k] for k in ("chain_id", "height", "block_id")}}

    def sign_checkpoint(self, statement):
        return history.assemble([history._sign(n, self.keys[n], statement, self.policy, CRYPTO)
                                 for n in list(self.policy["witnesses"])[:self.policy["witness_threshold"]]])

    def retain(self, path, now):
        """Collect commitments in one verified pass, then sign only missing heights."""
        pin = self.profile["witness_pin"]
        observe = history._observes_history(history.validate_policy(self.policy, pin, CRYPTO))
        statements = []
        lifetime = self.policy["maximum_age_seconds"]

        def collect(chain, block):
            observe(chain, block)
            if block is not None:
                statement = dict(schema=history.STATEMENT, chain_id=chain.chain_id, policy_digest=pin,
                                 policy_version=self.policy["version"], height=chain.height,
                                 block_id=chain.tip, state_root=chain.state_commitment(),
                                 issued_at=now, valid_until=now + lifetime)
                history.validate_statement(statement, self.policy, pin, at_unix=now, minimum_height=1)
                statements.append(statement)

        archive.verify_archive(path, expected_chain_id=self.chain.chain_id, expected_tip=self.chain.tip,
                               crypto=CRYPTO, observe_state=collect)
        for statement in statements:
            height = statement["height"]
            saved = self.root / f"{height}.json"
            if saved.exists():
                # On first load validate existing files, including a partial prior run.
                if self.bundle is None or height > self.bundle["statement"]["height"]:
                    self.check_saved(height, now)
                continue
            wallet.write_json(saved, self.sign_checkpoint(statement))
            self.check_saved(height, now)
        # Keep the original receipt immutable across live head renewals.
        last = wallet.read_json(self.root / f"{self.chain.height}.json")
        if last["statement"] == statements[-1]:
            return last
        return self.sign_checkpoint(statements[-1])

    def check_saved(self, height, now):
        checkpoint = wallet.read_json(self.root / f"{height}.json")
        issued = checkpoint["statement"]["issued_at"]
        anchor, _ = history.authenticate(self.policy, self.profile["witness_pin"], checkpoint,
                                         at_unix=issued, backend=CRYPTO)
        body = self.blocks[height-1]["body"]
        if (issued > now or anchor["height"] != height or anchor["block_id"] != ledger.block_id(body)
                or anchor["state_root"] != body["state_root"]):
            raise ValueError("receipt checkpoint mismatch")
        return checkpoint

    def refresh(self, first=False):
        now = int(time.time())
        floor = None if first else self.replay_floor(now)
        self.chain, self.blocks = self.relay.snapshot(floor)
        if (self.bundle and self.bundle["statement"]["block_id"] == self.chain.tip
                and self.bundle["statement"]["valid_until"] > now + 60
                and floor["block_id"] == self.chain.tip):
            return
        path = self.root / "history.jsonl"
        with TemporaryDirectory(dir=self.root) as temp:
            tmp = Path(temp) / "history"
            archive.write_archive(tmp, self.chain.genesis, list(self.blocks), crypto=CRYPTO)
            bundle = self.retain(tmp, now)
            os.replace(tmp, path)
        if first:
            renewal.bootstrap(self.trust, path, self.policy, self.profile["witness_pin"], bundle, at_unix=now)
        else:
            renewal.advance(self.trust, path, bundle, at_unix=now)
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
        try:
            checkpoint = self.check_saved(height, int(time.time()))
        except (ValueError, OSError, KeyError, TypeError):
            return {"state": "unavailable"}
        if (receipt["included_block"] != checkpoint["statement"]["block_id"] or
                not any(submission.transaction_id(e) == tx for e in block["body"]["transactions"])):
            return {"state": "unavailable"}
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

    def do_OPTIONS(self):
        if (not self.server.front and self.headers.get("Origin") == self.server.site
                and self.path in ("/accounts", "/quote", "/fund", "/send")):
            return self.reply(b"", code=204)
        return self.reply({}, code=403)

    def reply(self, obj, mime="application/json", code=200):
        raw = obj if isinstance(obj, bytes) else codec.canonical(obj)
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        if not self.server.front and self.headers.get("Origin") == self.server.site:
            self.send_header("Access-Control-Allow-Origin", self.server.site)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Security-Policy", f"connect-src {self.server.gateway}; "
                         "default-src 'self'; frame-ancestors 'none'; "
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
        if self.command == "GET" and self.path in self.server.files:
            mime = "text/html"
            if self.path.endswith(".js"):
                mime = "text/javascript"
            elif self.path.endswith(".css"):
                mime = "text/css"
            return self.reply(self.server.files[self.path], mime)
        if self.server.front:
            return self.reply({}, code=404)
        if self.command == "POST":
            if (self.headers.get("Origin") != self.server.site or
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
        if self.path == "/profile":
            return self.reply(app.profile)
        if self.path == "/head":
            try:
                app.refresh()
            except (OSError, ValueError, KeyError, TypeError):
                return self.reply({}, code=503)
            return self.reply(app.bundle)
        link = re.fullmatch(r"/bodies/([1-9][0-9]{0,3})/([1-4])(\?certified=1)?", self.path)
        if link:
            height, count = map(int, link.group(1, 2))
            if count <= height <= app.bundle["statement"]["height"]:
                page = [app.blocks[h-1] for h in range(height, height-count, -1)]
                return self.reply(page if link.group(3) else [b["body"] for b in page])
        if re.fullmatch("/proof/[0-9a-f]{64}", self.path):
            return self.reply(app.proof(self.path[7:]))
        return self.reply({}, code=404)

    do_POST = do_GET


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("js", type=Path)
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--preview-port", type=int, help="separate loopback origin for static site rehearsal")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--init", action="store_true")
    mode.add_argument("--pin")
    args = parser.parse_args()
    os.umask(0o077)
    root = args.root.resolve()
    if not 1 <= args.port <= 65535 or (args.preview_port is not None and
            (not 1 <= args.preview_port <= 65535 or args.preview_port == args.port)):
        parser.error("choose distinct fixed loopback ports")
    installed = distribution("cryptogenesis-omega")
    provenance = json.loads(installed.read_text("direct_url.json") or "{}")
    if (installed.version != "3.3.3" or provenance.get("archive_info", {}).get("hashes", {}).get("sha256") != WHEEL
            or sha(args.js.read_bytes()) != APP):
        parser.error("use the exact prepared wheel and browser adapter")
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
        if not args.init:
            stage(root, pin, args)
        service = Service(stack, root, pin, args.init)
        gateway, site, files = stage(root, pin, args)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(root / "tls.crt", root / "tls.key")

        def listen(port, front, assets):
            http = stack.enter_context(HTTPServer(("127.0.0.1", port), Handler))
            http.socket = tls.wrap_socket(http.socket, server_side=True)
            http.socket.settimeout(4)
            http.timeout = .3
            http.app, http.times = (None if front else service), deque()
            http.front, http.files, http.gateway, http.site = front, assets, gateway, site
            return http

        if args.preview_port:
            preview = listen(args.preview_port, True, files)
            worker = Thread(target=preview.serve_forever, daemon=True)
            worker.start()
            stack.callback(worker.join, 6)
            stack.callback(preview.shutdown)
            server = listen(args.port, False, {})
        else:
            server = listen(args.port, False, {**files, "/": files["/index.html"]})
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
