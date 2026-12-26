"""One disposable witness process. Enroll once, serve a single verified TEST head."""
import fcntl
import os
import time
from contextlib import contextmanager
from hashlib import sha256

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptogenesis import codec, crypto, history, ledger, wallet
import native_fixture as fixture
import transport

CLIENTS = ("primary", "standby", "control")
REFUSED = {"error": "REFUSED"}


class Refused(ValueError):
    """Explicit policy denial before any operation has been claimed."""


DOMAIN = "v888-disposable-guardian-v1"


class Stopped(ValueError):
    """A persisted STOP was found before enabling a disposable worker."""


def require(condition):
    if not condition:
        raise ValueError("HOLD")


def fingerprint(doc):
    return sha256(codec.canonical(doc)).hexdigest()


def read(path):
    require(path.lstat().st_nlink == 1)
    return wallet._read_regular(path, private=True)


@contextmanager
def exclusive(folder):
    transport._private(folder)
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def seal(key, context, doc):
    nonce = os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, codec.canonical(doc), codec.canonical(context))
    return {"box": (nonce + ciphertext).hex()}


def open_box(key, context, box):
    data = bytes.fromhex(box["box"])
    return codec.loads(AESGCM(key).decrypt(data[:12], data[12:], codec.canonical(context)))


def provision(folder, name, pipe):
    """Only a public policy row is returned. Never take a supplied witness key."""
    require(name in fixture.WITNESSES)
    folder.mkdir(mode=0o700)
    with exclusive(folder):
        backend = crypto.OpenSSLCrypto()
        keys = wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS)
        public = dict(threshold=2, keys={k: pair.public_key for k, pair in keys.items()})
        key = AESGCM.generate_key(bit_length=256)
        wallet.write_json(folder/"local.json", dict(wrap=key.hex()))
        secret = seal(key, [DOMAIN, name, public], wallet.wallet_document(keys))
        wallet.write_json(folder/"sealed.json", secret)
        wallet.sync_directory(folder.parent)
        pipe.send(public)


class Seat:
    def __init__(self, folder, scope, *, enroll=False):
        self.folder = folder
        self.name = scope["name"]
        self.scope = scope
        if os.path.lexists(folder/"STOP"):
            raise Stopped("STOP")
        self.clock = time.monotonic()
        self.start = self.last_wall = time.time()
        self.key = bytes.fromhex(read(folder/"local.json")["wrap"])
        self.backend = crypto.OpenSSLCrypto()
        require(scope["domain"] == DOMAIN and self.name in fixture.WITNESSES)
        require(set(scope["clients"]) == set(CLIENTS))
        require(len(set(scope["clients"].values())) == len(CLIENTS))
        self.policy = scope["policy"]
        self.pin = history.policy_digest(self.policy)
        self.anchor = scope["anchor"]
        self.stop = scope["stop"]
        self.context = [DOMAIN, "journal", fingerprint(scope)]
        self.journal = folder / "journal.json"
        self.active = False
        self.now()
        fixture.verify(folder/"public.jsonl", self.policy, self.anchor)
        public = self.policy["witnesses"][self.name]
        doc = open_box(self.key, [DOMAIN, self.name, public], read(folder/"sealed.json"))
        self.keys = wallet.validate_wallet(doc, self.backend)
        require(public["keys"] == {k: pair.public_key for k, pair in self.keys.items()})
        if enroll:
            # This marker is never cleared. Missing journals cannot be reinitialized.
            wallet.write_json(folder/"enrolled.json", {"binding": fingerprint(scope)})
            self.save(dict(controller="primary", last=0, expires=self.stop, phase="ready"),
                      initial=True)
        require(read(folder/"enrolled.json") == {"binding": fingerprint(scope)})
        self.current = self.load()
        self.active = True

    def now(self):
        wall = time.time()
        require(wall >= self.last_wall and wall < self.stop and
                self.start + time.monotonic() - self.clock < self.stop and
                not os.path.lexists(self.folder/"STOP"))
        self.last_wall = wall
        return int(wall)

    def load(self):
        state = open_box(self.key, self.context, read(self.journal))
        require(state["phase"] == "ready" and state["controller"] in CLIENTS[:2])
        require(state["last"] <= self.now() < state["expires"] <= self.stop)
        return state

    def save(self, state, *, initial=False):
        # An uncertain write or interrupted signing claim latches this worker off.
        self.active = False
        box = seal(self.key, self.context, state)
        wallet.write_json(self.journal, box, replace=not initial)
        require(read(self.journal) == box)
        self.current = state
        self.active = state["phase"] == "ready"

    def dispatch(self, role, body):
        require(role in CLIENTS)
        if role == "control" and body == {"op": "stop"}:
            self.active = False
            if not os.path.lexists(self.folder/"STOP"):
                wallet.write_json(self.folder/"STOP", {"stopped": True})
            require(read(self.folder/"STOP") == {"stopped": True})
            return {"stopped": True}
        if os.path.lexists(self.folder/"STOP"):
            raise Refused("STOP")
        require(self.active and self.load() == self.current)
        state = self.current
        if role == "control" and body == {"op": "promote"}:
            # One-way cutover. An acknowledged promotion survives process loss.
            if state["controller"] == "primary":
                self.save(dict(state, controller="standby"))
            return {"controller": "standby", "last": self.current["last"]}
        if role != state["controller"] or body == {"op": "promote"}:
            raise Refused("inactive controller or operation")
        require(type(body) is dict and
                set(body) == {"op", "issued"} and body["op"] == "renew")
        issued = body["issued"]
        now = self.now()
        if type(issued) is int and issued == state["last"] and issued > 0:
            raise Refused("duplicate")
        require(type(issued) is int and now-10 <= issued <= now and issued > state["last"])
        require(state["last"] == 0 or issued >= state["last"] + 2)
        expiry = min(issued + fixture.AGE, self.stop)
        require(expiry > now and (state["last"] == 0 or expiry > state["expires"]))
        # No remotely supplied block, payment, policy, key, deadline or generic message.
        statement = fixture.statement(self.policy, self.anchor, issued, expiry)
        self.save(dict(state, phase="claimed", intent=fingerprint(statement)))
        require(self.now() < min(state["expires"], expiry))
        fragment = history._sign(self.name, self.keys, statement, self.policy, self.backend)
        require(self.now() < min(state["expires"], expiry))
        self.save(dict(state, last=issued, expires=expiry))
        require(self.now() < min(state["expires"], expiry))
        return fragment


def run(folder, tls, scope, enroll, ready):
    with exclusive(folder):
        seat = Seat(folder, scope, enroll=enroll)
        def handle(role, body):
            try:
                return seat.dispatch(role, body)
            except Refused:
                return REFUSED

        transport.serve(tls, scope["clients"], handle, ready)
