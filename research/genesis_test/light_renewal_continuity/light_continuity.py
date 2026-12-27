"""Offline, append-only review of already witnessed LIGHT checkpoint replacements.

The caller owns the exclusive incident lock, an independently authenticated
clock/STOP guard, the private journal directory and the independent pins.
No signer, provider, service, migration, backdating or publication interface.
"""
from contextlib import contextmanager
from copy import deepcopy
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import re
import stat

import port  # externally measured Community TEST native reader

# Unchanged commitments from community_h5_policy.py and guarded_h2_round.py.
_LIGHT = (
    "0c8e751c2e9bd79be58962cca8a7248a8397a2a3e5f3fd33331df40a583de566",
    "1dfbfed4a49a363ccc0e7f4f4c62a7936dc921220b071916851fa816599aabd2",
    "063a989b7442b83786aed3106572842b2a8250d82513b46b974bb442f3153e07",
    "4bbfe5bf3f96430af885c95c066b8d3ccad68f60670f487a0ba3922deed6ac13",
    "f106d0db2a2e1c5ba648c33c4ecbd11bde37c19f14fc9d4b6fa4b9ba7c21fe22",
)
_RUNTIME = "b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984"
_SEATS = ("seat-a", "seat-b", "seat-c", "seat-d")
_PARTS = ("seals", "receipts", "checkpoints")


def need(ok):
    if not ok:
        raise ValueError("LIGHT renewal review HOLD")


def _pin(value):
    need(type(value) is str and re.fullmatch("[0-9a-f]{64}", value) and value != "0"*64)


def scope_pin(payload, identities, stop, base):
    """Compute, never authenticate, a commitment to all prior public bytes."""
    need(set(payload) == {"profile", *_PARTS} and type(payload["profile"]) is str)
    n = len(payload["seals"])
    need(n >= 5 and all(type(payload[k]) is list and len(payload[k]) == n for k in _PARTS))
    h = sha256(port.canonical(dict(schema="light-renewal-base/1", height=n, stop=stop,
                                   identities=identities, base=base)))
    # One fixed-size hash per component in the declared order.
    def add(text):
        need(type(text) is str)
        h.update(sha256(text.encode("ascii")).digest())
    add(payload["profile"])
    for part in _PARTS:
        for text in payload[part]:
            add(text)
    return h.hexdigest()


def _wire(scope, previous, observation):
    _pin(scope)
    _pin(previous)
    return port.canonical(dict(schema="light-renewal-link/1", scope=scope,
                               previous=previous, observation=observation))


def event_pin(scope, previous, observation):
    return sha256(_wire(scope, previous, observation)).hexdigest()


def _private(info, directory=False):
    need(info.st_uid == os.getuid() and not info.st_mode & 0o077)
    need(stat.S_ISDIR(info.st_mode) if directory else
         stat.S_ISREG(info.st_mode) and info.st_nlink == 1)


@contextmanager
def _store(directory):
    path = Path(directory)
    need(path.resolve(strict=True) == path)
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        _private(os.fstat(fd), True)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield fd
        need(os.path.samestat(os.fstat(fd), path.lstat()))
    finally:
        os.close(fd)


def _read(fd, name, *, sync=False):
    info = os.stat(name, dir_fd=fd, follow_symlinks=False)
    _private(info)
    need(info.st_size <= port.ledger.MAX_BYTES)
    with os.fdopen(os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                           dir_fd=fd), "rb") as f:
        before = os.fstat(f.fileno())
        _private(before)
        need(os.path.samestat(info, before))
        raw = f.read(port.ledger.MAX_BYTES + 1)
        need(len(raw) == before.st_size and os.fstat(f.fileno()).st_ctime_ns == before.st_ctime_ns)
        if sync:
            os.fsync(f.fileno())
            os.fsync(fd)
        return raw


def _persist(fd, name, data, existing, check):
    """The filename commits both ends even if interrupted before byte one."""
    flags = os.O_WRONLY | os.O_NOFOLLOW | os.O_APPEND
    if not existing:
        flags |= os.O_CREAT | os.O_EXCL
    check()
    target = os.open(name, flags, 0o600, dir_fd=fd)
    try:
        info = os.fstat(target)
        _private(info)
        prior = _read(fd, name)
        need(os.path.samestat(info, os.stat(name, dir_fd=fd, follow_symlinks=False)))
        need(data.startswith(prior))
        offset = len(prior)
        while offset < len(data):
            check()
            count = os.write(target, data[offset:])
            need(count > 0)
            offset += count
        os.fsync(target)
    finally:
        os.close(target)
    os.fsync(fd)
    need(_read(fd, name) == data)
    check()


def _index(fd):
    links = {}
    for name in os.listdir(fd):
        match = re.fullmatch(r"([0-9a-f]{64})-([0-9a-f]{64})[.]json", name)
        need(match and match[1] not in links)
        links[match[1]] = (match[2], name)
    return links


class _Review:
    def __init__(self, payload, identities, stop, base, scope, guard):
        self.guard, self.stop, self.last_clock = guard, stop, 0
        self.now()
        _pin(scope)
        self.payload = deepcopy(payload)
        self.ids = deepcopy(identities)
        base = deepcopy(base)
        need(scope_pin(self.payload, self.ids, stop, base) == scope)
        need(set(self.ids) == set(_SEATS) and len(set(self.ids.values())) == 4)
        for ident in self.ids.values():
            _pin(ident)
        need(set(base) == {"observed_at", "report"})
        source = self.payload
        profile = port.loads(source["profile"])
        need(set(profile) == {"chain", "genesis", "policy", "pin"})
        need(port.canonical(profile).decode() == source["profile"])
        self.profile_hash = port.digest(profile)
        self.policy, self.pin = profile["policy"], profile["pin"]
        need(len(self.policy["witnesses"]) == 3 and self.policy["witness_threshold"] == 2)
        port.history.require_dual_family_witnesses(self.policy)
        data = port.decode_parts(source)
        for key in _PARTS:
            for item, raw in zip(data[key], source[key], strict=True):
                need(port.canonical(item, max_bytes=port.ledger.EXPANDED_TEST_ROUND_BYTES).decode() == raw)
        self.checkpoint = cp = data["checkpoints"][-1]
        stmt = cp["statement"]
        reader = port.Reader(data, dict(chain=profile["chain"], pin=self.pin,
                             height=len(data["seals"]), tip=stmt["block_id"], head=port.digest(cp)))
        self.head = head = reader.current
        self.block = data["seals"][-1]["native_block"]
        h5 = data["checkpoints"][4]["statement"]
        need(tuple(map(port.digest, (head.chain_id, self.pin, h5["block_id"], h5["state_root"],
                                    head.state["accounts"]["sponsor"]["policy"]))) == _LIGHT)
        need(head.genesis["native_asset"] == dict(symbol="TEST", decimals=0)
             and head.genesis["native_fees"] == dict(collector="fees", transfer=9, registration=14)
             and reader.rows[4]["accounts"]["sponsor"] == [9571, 2])
        need(all(len(r["validators"]) == 4 and len(r["certificate"]) >= 3 and
                 sum(v[0] for v in r["accounts"].values()) == 10000 for r in reader.rows))
        self.txid, = reader.rows[-1]["ids"]
        self.digest, = reader.rows[-1]["settlements"]
        self.prior = self.digest
        self.count = 0
        self.link = scope
        self.anchor = reader.anchor
        self.observed = self.report(base, cp)
        self.lease = base["report"]["stop"]
        # This journal begins at a confirmed, already-published checkpoint,
        # never the pre-renewal initial restore report in the same run.
        self.runs = {base["report"]["run"]}
        self.now()

    def now(self):
        now = self.guard()
        need(type(now) is type(self.stop) is int and self.last_clock <= now < self.stop)
        self.last_clock = now
        return now

    def report(self, event, cp):
        when, report = event["observed_at"], event["report"]
        run, lease = report["run"], report["stop"]
        _pin(run)
        statement = cp["statement"]
        need(type(when) is type(lease) is int and when <= self.now())
        need(statement["issued_at"] <= when < lease <= self.stop
             and lease < statement["valid_until"] and len(cp["approvals"]) == 2)
        head = self.head
        common = dict(height=head.height, tip=head.tip, state=head.state_commitment())
        rows = {s: dict(seat=s, identity=self.ids[s], runtime=_RUNTIME, profile=self.profile_hash,
                        pending=[], **common) for s in _SEATS}
        expected = dict(run=run, stop=lease, checkpoint=port.digest(cp), rows=rows, **common)
        need(port.canonical(report) == port.canonical(expected))
        return when

    def extend(self, event, link):
        need(set(event) == {"checkpoint", "receipt", "observed_at", "report"})
        cp = event["checkpoint"]
        when = self.report(event, cp)
        run = event["report"]["run"]
        need(run not in self.runs and when < self.lease < event["report"]["stop"])
        self.runs.add(run)
        old, new = self.checkpoint["statement"], cp["statement"]
        need(self.observed < when < old["valid_until"] and old["issued_at"] < new["issued_at"]
             and old["valid_until"] < new["valid_until"])
        anchor, keys = port.history.authenticate(self.policy, self.pin, cp, at_unix=when,
                minimum_height=self.head.height, previous=self.anchor, backend=port.c)
        need(anchor == dict(self.anchor, issued_at=new["issued_at"]))
        port.history._observes_history(keys, anchor)(self.head, self.block)
        packet = port.submission.browser_settlement(self.head, cp, lambda h: self.block["body"],
                                                   self.txid, self.head.height, at_unix=when)
        proof = dict(packet=packet, certificate=self.block["certificate"])
        need(port.canonical(proof) == port.canonical(event["receipt"]))
        self.prior, self.digest = self.digest, port.digest(proof)
        need(self.prior != self.digest)
        self.payload["checkpoints"][-1] = port.canonical(cp).decode()
        self.payload["receipts"][-1] = port.canonical([proof]).decode()
        self.anchor, self.observed, self.checkpoint = anchor, when, cp
        self.lease, self.link = event["report"]["stop"], link
        self.count += 1

    def result(self):
        return deepcopy(self.payload), dict(height=self.head.height, txid=self.txid,
            prior_digest=self.prior, digest=self.digest, checkpoint=port.digest(self.checkpoint),
            head=self.link, renewals=self.count, verified_at=self.observed, stop=self.stop, lease=self.lease,
            signing=False, live=False)


def _walk(fd, review, scope, expected, observe):
    _pin(expected)
    links = _index(fd)
    if observe is not None:
        observe(*review.result())
    while review.link != expected:
        need(review.link in links)
        digest, name = links.pop(review.link)
        # A writer can be lost just after the final write but before sync.
        # Finish the durability barrier before returning any recovered tip.
        raw = _read(fd, name, sync=(digest == expected))
        need(sha256(raw).hexdigest() == digest)
        event = port.loads(raw)["observation"]
        need(_wire(scope, review.link, event) == raw)
        review.extend(event, digest)
        if observe is not None:
            observe(*review.result())
    return links


def recover_locked(directory, payload, identities, stop, base, scope, expected, guard, *, observe=None):
    """Validate the complete journal to an independently retained latest digest."""
    with _store(directory) as fd:
        review = _Review(payload, identities, stop, base, scope, guard)
        need(not _walk(fd, review, scope, expected, observe))
        need(review.now() < min(review.lease, review.checkpoint["statement"]["valid_until"]))
        return review.result()


def append_locked(directory, payload, identities, stop, base, scope, previous, observation, expected, guard):
    """One exact link only. An interrupted append may finish only its pinned suffix."""
    with _store(directory) as fd:
        review = _Review(payload, identities, stop, base, scope, guard)
        event = deepcopy(observation)
        raw = _wire(scope, previous, event)
        need(sha256(raw).hexdigest() == expected)
        links = _walk(fd, review, scope, previous, None)
        name = previous + "-" + expected + ".json"
        need(not links or links == {previous: (expected, name)})
        before = review.lease
        review.extend(event, expected)
        # A complete write with a lost reply is historical verification.
        # A partial write still requires uninterrupted current authority.
        complete = bool(links) and _read(fd, name) == raw
        def check():
            now = review.now()
            need(now < min(review.lease, review.checkpoint["statement"]["valid_until"]))
            if not complete:
                need(now < before)
        _persist(fd, name, raw, bool(links), check)
        return review.result()
