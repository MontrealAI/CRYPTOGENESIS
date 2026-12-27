"""Trusted TEST custodian. No service endpoint or caller-supplied signing payload."""
import time

import custody as c
from quorum import Quorum, head, need, packet


def validated(root, key, image, check, *, restore=False):
    anchor = image["pointer"]["anchor"]
    need(packet(root) == image)
    name = "backup" if restore else anchor["active"]
    retained, state, record = c.load(root, key, name, check)
    need(retained == anchor and record == image["body"])
    need(state["journal"] == {"2": c.REQUEST})
    need(type(state["generation"]) is int and state["generation"] >= 1)
    return anchor, state


def replace(seats, destination, key, expected, successor):
    """Restore into a never-used location. Consume the exact previous head."""
    quorum = Quorum(seats)
    image = quorum.call("read")
    need(head(image) == expected)
    before = image["pointer"]["anchor"]
    previous = before["active"]
    need(c.replacement_number(successor) > c.replacement_number(previous))
    destination.mkdir(mode=0o700)
    c.wallet.sync_directory(destination.parent)
    for name in ("guard", "backup"):
        (destination / name).mkdir(mode=0o700)
    c.wallet.sync_directory(destination)
    c.wallet.write_json(destination / "guard/anchor.json", image["pointer"])
    c.wallet.write_json(destination / "backup" / (before["digest"] + ".json"), image["body"])
    with c.fence(destination / "guard") as check:
        _, state = validated(destination, key, image, check, restore=True)
        if state["checkpoint"]:
            c.authenticate(before["scope"], state, check(before["scope"]["stop"]), c.crypto.OpenSSLCrypto())
    ticket = quorum.claim(image)
    # A candidate is inert without a committed external head, even if this
    # process dies after publishing the new local pointer.
    c.recover(destination, key, successor, previous=previous)
    result = packet(destination)
    need(result["pointer"]["anchor"] == dict(before, active=successor))
    with c.fence(destination / "guard") as check:
        _, state = validated(destination, key, result, check)
        deadline = before["scope"]["stop"]
        if state["checkpoint"]:
            deadline = min(deadline, state["checkpoint"]["statement"]["valid_until"])
            c.authenticate(before["scope"], state, check(deadline), c.crypto.OpenSSLCrypto())
        check(deadline)
        quorum.call("finish", **ticket, image=result)
        need(quorum.call("read") == result)
        check(deadline)
        return head(result)


def renew(seats, root, key, expected, worker):
    """Consume one quorum claim before using RC7's fixed dual-family witnesses."""
    quorum = Quorum(seats)
    with c.fence(root / "guard") as clock:
        image = quorum.call("read")
        need(head(image) == expected)
        anchor, state = validated(root, key, image, clock)
        scope, old = anchor["scope"], state["checkpoint"]
        need(worker == anchor["active"])
        now = clock(scope["stop"])
        backend = c.crypto.OpenSSLCrypto()
        prior = None
        if old:
            prior = c.authenticate(scope, state, now, backend)
            if now < prior["issued_at"] + c.RENEW_AFTER or old["statement"]["valid_until"] == scope["stop"]:
                return None
        statement = c.commitment(scope, now)
        policy = state["policy"]
        c.history.validate_policy(policy, scope["policy"], backend)
        c.history.validate_statement(statement, policy, scope["policy"], at_unix=now, minimum_height=5)
        cutoff = min(statement["valid_until"], old["statement"]["valid_until"]) if old else statement["valid_until"]
        ticket = quorum.claim(image)

        def guard(deadline):
            quorum.call("check", **ticket)
            return clock(min(deadline, cutoff))

        guard(cutoff)
        c.publish(root, key, dict(anchor, phase="claimed", intent=c.fingerprint(statement)))
        approvals = []
        for name in c.WITNESSES[:2]:
            guard(cutoff)
            keys = c.wallet.validate_wallet(state["wallets"][name], backend)
            guard(cutoff)
            approvals.append(c.history._sign(name, keys, statement, policy, backend))
        state["checkpoint"] = c.history.assemble(approvals)
        c.authenticate(scope, state, guard(cutoff), backend, prior)
        state["generation"] += 1
        c.store(root, worker, state, key, scope, guard, previous_expiry=cutoff)
        result = packet(root)
        validated(root, key, result, clock)
        guard(cutoff)
        quorum.call("finish", **ticket, image=result)
        need(quorum.call("read") == result)
        c.authenticate(scope, state, clock(cutoff), backend, prior)
        return head(result)


def automatic(seats, volume, key, expected, worker, count):
    """Only an authenticated, not-yet-due checkpoint can return to the timer."""
    need(type(count) is int and count > 0)
    while count:
        successor = renew(seats, volume, key, expected, worker)
        if successor is None:
            time.sleep(0.25)
        else:
            expected = successor
            count -= 1
    return expected
