"""Three persistent TEST voters outside the replaceable worker volumes.

Dedicated private pipes stand in for separately administered channels. Only the
trusted TEST custodian can call them. The worker image has no control pipes.
"""
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import fcntl
from multiprocessing.connection import wait
from cryptography.exceptions import InvalidSignature
import os
import secrets
import selectors
import time

import custody as c

DOMAIN = "rc7-disposable-vote-v1"


class Hold(Exception):
    """Inconclusive or retired. Do not retry a signature."""


def need(condition):
    if not condition:
        raise Hold("TEST custody held")


@dataclass(frozen=True)
class Seat:
    number: int
    directory: Path
    key: bytes
    scope: str
    signing: dict
    roster: tuple


def enrolled():
    backend = c.crypto.OpenSSLCrypto()
    keys = [c.wallet.new_keys(backend, c.ledger.PQ_ONLY_ALGORITHMS) for _ in range(3)]
    public = tuple({a: k.public_key for a, k in pair.items()} for pair in keys)
    for algorithm in c.ledger.PQ_ONLY_ALGORITHMS:
        need(len({row[algorithm] for row in public}) == 3)
    return keys, public


def message(scope, number, committed):
    return c.codec.canonical(dict(domain=DOMAIN + "/catch-up", scope=scope,
                                  voter=number, digest=c.fingerprint(committed)))


def validate_certificate(seat, committed, proofs):
    need(type(proofs) is list and 2 <= len(proofs) <= 3)
    backend = c.crypto.OpenSSLCrypto()
    seen = set()
    for entry in proofs:
        i, signatures = entry["voter"], entry["signatures"]
        need(type(i) is int and i in (0, 1, 2) and i not in seen)
        seen.add(i)
        payload = message(seat.scope, i, committed)
        need(set(signatures) == set(c.ledger.PQ_ONLY_ALGORITHMS))
        for algorithm, pub in seat.roster[i].items():
            need(backend.verify(algorithm, pub, signatures[algorithm], payload))


def packet(root):
    pointer = c.read(root / "guard/anchor.json")
    anchor = pointer["anchor"]
    body = c.read(root / "backup" / (anchor["digest"] + ".json"))
    need(anchor["phase"] == "ready" and c.fingerprint(body) == anchor["digest"])
    return dict(pointer=pointer, body=body)


def head(image):
    return c.fingerprint(image["pointer"])


def save(directory, seat, data, *, first=False):
    row = dict(domain=DOMAIN, seat=seat.number, scope=seat.scope, data=data)
    tag = c.anchor_mac(row, seat.key).finalize().hex()
    c.wallet.write_json(directory / "vote.json", dict(row=row, tag=tag), replace=not first)


def load(directory, seat):
    entry = c.read(directory / "vote.json")
    row = entry["row"]
    c.anchor_mac(row, seat.key).verify(bytes.fromhex(entry["tag"]))
    need((row["domain"], row["seat"], row["scope"]) == (DOMAIN, seat.number, seat.scope))
    return row["data"]


def provision(directory, number, image, enrollment):
    directory.mkdir(mode=0o700)
    scope = c.fingerprint(image["pointer"]["anchor"]["scope"])
    keys, roster = enrollment
    seat = Seat(number, directory, secrets.token_bytes(32), scope, keys[number], roster)
    save(directory, seat, dict(image=image, claim=None, ancestors=[]), first=True)
    c.wallet.sync_directory(directory.parent)
    return seat


def transition(directory, seat, request):
    """One ordered operation on this voter. No reset and no expiry of claims."""
    op = request["op"]
    stop = directory / "STOP"
    if op == "stop":
        if not os.path.lexists(stop):
            c.wallet.write_json(stop, dict(scope=seat.scope))
        need(c.read(stop) == dict(scope=seat.scope))
        c.wallet.sync_directory(directory)
        return True
    need(not os.path.lexists(stop))
    state = load(directory, seat)
    image = state["image"]
    before = image["pointer"]["anchor"]
    need(c.fingerprint(before["scope"]) == seat.scope and time.time() < before["scope"]["stop"])
    if op == "read":
        need(state["claim"] is None)
        return image
    if op == "history":
        need(state["claim"] is None)
        payload = message(seat.scope, seat.number, state)
        signatures = c.wallet.sign_message(c.crypto.OpenSSLCrypto(), seat.signing, payload)
        return dict(committed=state, proof=dict(voter=seat.number, signatures=signatures))
    if op == "advance":
        # The returning voter independently verifies the exact history.
        # Never erase a claim at the current head, even after a timeout.
        newer = request["committed"]
        need(newer["claim"] is None)
        validate_certificate(seat, newer, request["proofs"])
        if newer == state:
            return True
        prefix = state["ancestors"] + [head(image)]
        need(newer["ancestors"][:len(prefix)] == prefix)
        end = newer["image"]["pointer"]["anchor"]
        need(before["scope"] == end["scope"] and end["phase"] == "ready")
        need(c.fingerprint(newer["image"]["body"]) == end["digest"])
        need(head(newer["image"]) not in newer["ancestors"])
        save(directory, seat, newer)
        return True
    token = request["token"]
    need(request["head"] == head(image) and type(token) is str and len(token) == 64)
    if op == "claim":
        need(state["claim"] is None)
        save(directory, seat, dict(state, claim=token))
        return True
    need(token == state["claim"])
    if op == "check":
        return True
    need(op == "finish")
    successor = request["image"]
    after = successor["pointer"]["anchor"]
    need(after["scope"] == before["scope"] and after["phase"] == "ready")
    need(c.fingerprint(successor["body"]) == after["digest"])
    old, new = map(c.replacement_number, (before["active"], after["active"]))
    need((new > old and before["digest"] == after["digest"]) or
         (new == old and before["digest"] != after["digest"]))
    ancestors = state["ancestors"] + [head(image)]
    need(head(successor) not in ancestors)
    save(directory, seat, dict(image=successor, claim=None, ancestors=ancestors))
    return True


@dataclass(frozen=True)
class Link:
    number: int
    scope: str
    transmit: object
    receive: object


def transfer(channel, data=None):
    """Bound both halves of a private pipe exchange, including partial writes.

    Each lane has one outstanding request. A partial frame permanently retires
    the lane. A silent voter must not stall STOP on the remaining two.
    """
    fd = channel.fileno()
    os.set_blocking(fd, False)
    deadline = time.monotonic() + 5
    outgoing = data is not None
    if outgoing:
        buffer = memoryview(c.codec.canonical(data) + b"\n")
    else:
        buffer = bytearray()
    with selectors.DefaultSelector() as poll:
        poll.register(fd, selectors.EVENT_WRITE if outgoing else selectors.EVENT_READ)
        while True:
            left = deadline - time.monotonic()
            if left <= 0 or not poll.select(left):
                raise TimeoutError("voter unavailable")
            try:
                if outgoing:
                    buffer = buffer[os.write(fd, buffer):]
                    if not buffer:
                        return
                else:
                    block = os.read(fd, 65536)
                    if not block:
                        raise EOFError
                    buffer.extend(block)
                    if len(buffer) > c.codec.MAX_BYTES + 1:
                        raise ValueError("voter frame too large")
                    if buffer.endswith(b"\n"):
                        return c.codec.loads(bytes(buffer[:-1]))
            except BlockingIOError:
                continue


def serve(seat, channels, ready):
    """One Linux process per durable voter. Restart only opens existing state."""
    directory = seat.directory
    c.private(directory)
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        load(directory, seat)
        ready.set()
        receivers = dict(channels)
        while receivers:
            for receive in wait(receivers):
                try:
                    message = transfer(receive)
                    try:
                        need(message["seat"] == seat.number and message["scope"] == seat.scope)
                        result = transition(directory, seat, message["request"])
                    except (ValueError, KeyError, OSError, TypeError, InvalidSignature, Hold):
                        result = None
                    transfer(receivers[receive], dict(id=message["id"], seat=seat.number, result=result))
                except (EOFError, OSError, ValueError, KeyError, TypeError):
                    # A failed channel never reverses an acknowledged write.
                    receivers.pop(receive).close()
                    receive.close()
    finally:
        os.close(fd)


class Quorum:
    def __init__(self, seats):
        self.seats = tuple(seats)
        need(2 <= len(self.seats) <= 3 and len({s.scope for s in self.seats}) == 1)
        need(len({s.number for s in self.seats}) == len(self.seats))
        need(all(s.number in (0, 1, 2) for s in self.seats))

    def call(self, op, **fields):
        replies = Counter()
        proofs = {}
        for seat in self.seats:
            nonce = secrets.token_hex(16)
            try:
                transfer(seat.transmit, dict(id=nonce, seat=seat.number, scope=seat.scope,
                                             request=dict(op=op, **fields)))
                reply = transfer(seat.receive)
                if (reply["id"] == nonce and reply["seat"] == seat.number and
                        reply["result"] is not None):
                    result = reply["result"]
                    if op == "history":
                        need(result["proof"]["voter"] == seat.number)
                        result = result["committed"]
                        proofs.setdefault(c.fingerprint(result), []).append(reply["result"]["proof"])
                    replies[c.codec.canonical(result)] += 1
            except (EOFError, OSError, ValueError, KeyError, TypeError):
                seat.transmit.close()
                seat.receive.close()
                continue
        need(replies)
        raw, count = replies.most_common(1)[0]
        need(count >= 2)
        value = c.codec.loads(raw)
        if op == "history":
            return dict(committed=value, proofs=proofs[c.fingerprint(value)])
        if op != "read":
            need(value is True)
        return value

    def rejoin(self):
        certified = self.call("history")
        self.call("advance", **certified)
        image = certified["committed"]["image"]
        need(self.call("read") == image)
        return head(image)

    def claim(self, image):
        ticket = dict(head=head(image), token=secrets.token_hex(32))
        self.call("claim", **ticket)
        return ticket
