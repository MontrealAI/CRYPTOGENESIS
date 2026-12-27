"""Linux laboratory only. No external identity imports, grants, networking or arbitrary signing."""
import fcntl
import os
import re
import secrets
import stat
import time
from base64 import b64decode, b64encode
from contextlib import contextmanager
from hashlib import sha256

from cryptography.hazmat.primitives import hashes, hmac
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptogenesis import codec, crypto, history, ledger, wallet

DOMAIN = "isolated-fleet-disposable-test-v1"
WITNESSES = ("test-a", "test-b", "test-c")
AGE, RENEW_AFTER = 60, 5
REQUEST = {"amount": 25, "nonce": 2, "state": "unknown", "retry": False}


def require(ok):
    if not ok:
        raise ValueError("disposable TEST custody held")


def private(path):
    info = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISDIR(info.st_mode)
            and info.st_uid == os.geteuid() and not info.st_mode & 0o077)
    return info


def read(path):
    require(path.lstat().st_nlink == 1)
    return wallet._read_regular(path, private=True)


@contextmanager
def fence(guard):
    """All replacements use the same private Linux directory and local lock domain."""
    original = private(guard)
    fd = os.open(guard, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(os.path.samestat(original, os.fstat(fd)))
        pid = os.getpid()
        start = time.time()
        monotonic = time.monotonic()
        last = start

        def check(stop):
            nonlocal last
            now = time.time()
            require(os.getpid() == pid and os.path.samestat(original, private(guard))
                    and os.path.samestat(original, os.fstat(fd))
                    and not os.path.lexists(guard / "STOP")
                    and last <= now < stop and start + time.monotonic() - monotonic < stop)
            last = now
            return int(now)

        yield check
    finally:
        os.close(fd)


def fingerprint(obj):
    return sha256(codec.canonical(obj)).hexdigest()


def anchor_mac(anchor, key):
    mac_key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
                   info=(DOMAIN+"/anchor").encode()).derive(key)
    auth = hmac.HMAC(mac_key, hashes.SHA256())
    auth.update(codec.canonical(anchor))
    return auth


def publish(root, key, anchor, *, initial=False):
    mac = anchor_mac(anchor, key).finalize().hex()
    wallet.write_json(root/"guard"/"anchor.json", dict(anchor=anchor, mac=mac), replace=not initial)


def seal(state, key, scope):
    nonce = os.urandom(12)
    data = AESGCM(key).encrypt(nonce, codec.canonical(state), codec.canonical(scope))
    return {"sealed": b64encode(nonce + data).decode("ascii")}


def unpack(record, key, scope):
    raw = b64decode(record["sealed"], validate=True)
    return codec.loads(AESGCM(key).decrypt(raw[:12], raw[12:], codec.canonical(scope)))


def store(root, active, state, key, scope, check, *, initial=False, previous_expiry=None):
    record = seal(state, key, scope)
    digest = fingerprint(record)
    for name in (active, "backup"):
        directory = root/name
        private(directory)
        target = directory/(digest+".json")
        wallet.write_json(target, record)
        require(read(target) == record)
        wallet.sync_directory(directory)
    anchor = dict(scope=scope, active=active, digest=digest, phase="ready")
    cutoff = scope["stop"] if previous_expiry is None else min(scope["stop"], previous_expiry)
    if state["checkpoint"]:
        cutoff = min(cutoff, state["checkpoint"]["statement"]["valid_until"])
    check(cutoff)
    publish(root, key, anchor, initial=initial)
    return anchor


def provision(root, key):
    """Generate only local throwaway witnesses on a random synthetic TEST chain."""
    require(len(key) == 32)
    private(root)
    for name in ("guard", "source", "backup"):
        (root/name).mkdir(mode=0o700)
    wallet.sync_directory(root)
    with fence(root/"guard") as check:
        backend = crypto.OpenSSLCrypto()
        keys = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for name in WITNESSES}
        run = secrets.token_hex(32)
        chain = codec.digest(DOMAIN, run)
        policy = dict(schema=history.POLICY, chain_id=chain, version=1, witness_threshold=2,
                      minimum_height=5, maximum_age_seconds=AGE, witnesses={
                          name: dict(threshold=2, keys={k: v.public_key for k, v in row.items()})
                          for name, row in keys.items()})
        scope = dict(domain=DOMAIN, run=run, policy=history.policy_digest(policy),
                     stop=int(time.time())+180, chain=chain)
        state = dict(policy=policy, wallets={n: wallet.wallet_document(k) for n,k in keys.items()},
                     checkpoint=None, journal={}, generation=0)
        return store(root, "source", state, key, scope, check, initial=True)


def commitment(scope, issued):
    return dict(schema=history.STATEMENT, chain_id=scope["chain"], policy_digest=scope["policy"],
                policy_version=1, height=5, block_id=codec.digest(DOMAIN+"-block", scope["run"]),
                state_root=codec.digest(DOMAIN+"-state", scope["run"]), issued_at=issued,
                valid_until=min(scope["stop"], issued+AGE))


def authenticate(scope, state, now, backend, previous=None):
    cp = state["checkpoint"]
    require(cp is not None and cp["statement"] == commitment(scope, cp["statement"]["issued_at"]))
    require(set(cp["approvals"]) == set(WITNESSES[:2]))
    result, _ = history.authenticate(state["policy"], scope["policy"], cp, at_unix=now,
                                     minimum_height=5, previous=previous, backend=backend)
    require(result == history.retained_anchor(cp["statement"]))
    return result


def replacement_number(name):
    """The authenticated active name doubles as the highest committed handover."""
    if name == "source":
        return 0
    require(isinstance(name, str) and re.fullmatch(r"replacement-[1-9][0-9]*", name))
    return int(name.removeprefix("replacement-"))


def recover(root, key, target, *, previous="source"):
    """Replace exactly the expected worker. A retired name can never be reused."""
    with fence(root/"guard") as check:
        anchor, state, record = load(root, key, "backup", check)
        # Directory loss cannot erase a retirement. Permit skipping a number
        # when a failed publication left its candidate directory behind.
        require(previous == anchor["active"]
                and replacement_number(target) > replacement_number(previous))
        scope = anchor["scope"]
        if state["checkpoint"]:
            authenticate(scope, state, check(scope["stop"]), crypto.OpenSSLCrypto())
        new = root/target
        new.mkdir(mode=0o700)
        wallet.sync_directory(root)
        destination = new/(anchor["digest"]+".json")
        wallet.write_json(destination, record)
        require(read(destination) == record)
        wallet.sync_directory(new)
        now = check(scope["stop"])
        require(not state["checkpoint"] or now < state["checkpoint"]["statement"]["valid_until"])
        publish(root, key, dict(anchor, active=target))
        return state["generation"]


def load(root, key, name, check):
    obj = read(root/"guard"/"anchor.json")
    anchor = obj["anchor"]
    anchor_mac(anchor, key).verify(bytes.fromhex(obj["mac"]))
    replacement_number(anchor["active"])
    scope = anchor["scope"]
    require(anchor["phase"] == "ready" and name in ("backup", anchor["active"]))
    require(len(key) == 32 and scope["domain"] == DOMAIN
            and scope["chain"] == codec.digest(DOMAIN, scope["run"]))
    check(scope["stop"])
    private(root/name)
    record = read(root/name/(anchor["digest"]+".json"))
    require(fingerprint(record) == anchor["digest"])
    state = unpack(record, key, scope)
    policy = state["policy"]
    history.require_dual_family_witnesses(policy)
    require(history.policy_digest(policy) == scope["policy"] and policy["chain_id"] == scope["chain"]
            and set(policy["witnesses"]) == set(WITNESSES) and policy["witness_threshold"] == 2
            and policy["maximum_age_seconds"] == AGE and state["journal"] in ({}, {"2": REQUEST}))
    return anchor, state, record


def observe(root, key, name):
    with fence(root/"guard") as check:
        anchor, state, _ = load(root, key, name, check)
        scope = anchor["scope"]
        if state["checkpoint"]:
            authenticate(scope, state, check(scope["stop"]), crypto.OpenSSLCrypto())
        return dict(chain=scope["chain"], generation=state["generation"], policy=scope["policy"],
                    journal=state["journal"], checkpoint=state["checkpoint"])


def reserve_once(root, key, name):
    """Retain a simulated interrupted request without constructing a transaction."""
    with fence(root/"guard") as check:
        anchor, state, _ = load(root, key, name, check)
        require(name == anchor["active"] and not state["journal"])
        state["journal"]["2"] = REQUEST
        state["generation"] += 1
        store(root, name, state, key, anchor["scope"], check)


def tick(root, key, name):
    """Sign only the fixed synthetic commitment. Never retry an interrupted signing claim."""
    with fence(root/"guard") as check:
        anchor, state, _ = load(root, key, name, check)
        scope = anchor["scope"]
        require(name == anchor["active"])
        now = check(scope["stop"])
        backend = crypto.OpenSSLCrypto()
        prior = None
        old = state["checkpoint"]
        if old:
            prior = authenticate(scope, state, now, backend)
            if now < prior["issued_at"]+RENEW_AFTER or old["statement"]["valid_until"] == scope["stop"]:
                return False
        stmt = commitment(scope, now)
        policy = state["policy"]
        history.validate_policy(policy, scope["policy"], backend)
        history.validate_statement(stmt, policy, scope["policy"], at_unix=now, minimum_height=5)
        deadline = old["statement"]["valid_until"] if old else stmt["valid_until"]
        check(deadline)
        publish(root, key, dict(anchor, phase="claimed", intent=fingerprint(stmt)))
        fragments = []
        for witness in WITNESSES[:2]:
            check(deadline)
            keys = wallet.validate_wallet(state["wallets"][witness], backend)
            check(deadline)
            fragments.append(history._sign(witness, keys, stmt, policy, backend))
        state["checkpoint"] = history.assemble(fragments)
        end = check(scope["stop"])
        require(not old or end < old["statement"]["valid_until"])
        authenticate(scope, state, end, backend, prior)
        state["generation"] += 1
        store(root, name, state, key, scope, check, previous_expiry=deadline)
        return True


def supervise(root, key, name, count):
    require(type(count) is int and count > 0)
    completed = 0
    while completed < count:
        if tick(root, key, name):
            completed += 1
        if completed < count:
            time.sleep(0.25)
    return completed
