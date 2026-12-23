"""Join a pinned gateway mailbox and a separately authenticated owner channel.

Run read_slot on the gateway with the controller-pinned mailbox directory.
The owner must read Payment ID directly from physical Safari. Do not supply
a server receipt, recovery code, or a digest computed from the mailbox.
"""
import os
import stat
import time


def read_slot(directory, stop, clock=time.time):
    """One bounded read from an already authenticated private directory fd."""
    if type(stop) is not int or clock() >= stop:
        raise ValueError("expired gateway read")
    fd = os.open("payment.wire.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                 dir_fd=directory)
    try:
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or not 0 < before.st_size <= 131072):
            raise ValueError("uncommitted payment")
        data = os.read(fd, 131073)
        after = os.stat("payment.wire.json", dir_fd=directory, follow_symlinks=False)
        if (len(data) != before.st_size or not os.path.samestat(before, after)
                or before.st_ctime_ns != after.st_ctime_ns or clock() >= stop):
            raise ValueError("unstable or expired payment")
        return data
    finally:
        os.close(fd)


def safari_receiver(funded, scope, scope_pin, origin, approved_from, confirm_window,
                    authenticated_gateway_read, authenticated_owner_read, clock=time.time):
    """Return the coordinator callback. Both channels enforce the absolute cutoff.

    Owner read must authenticate the sender and bind the fresh request.
    Safari displays SHA256 of canonical signed bytes before network submission.
    The challenge binds the observation exchange, not the Safari signature.
    """
    from payment_h4_live_readback import receiver
    from payment_h4_controller import need, pin

    run = scope["run"]

    def observe(challenge, stop):
        record = authenticated_owner_read(challenge, stop)
        need(type(record) is dict and set(record) == {
            "scope", "run", "origin", "challenge", "observed_at", "payment_id"}
            and record["scope"] == scope_pin and record["run"] == run
            and record["origin"] == origin and record["challenge"] == challenge
            and pin(record["payment_id"]), "unbound owner observation")
        return dict(record, envelope=record["payment_id"])

    return receiver(funded, scope, scope_pin, origin, approved_from, confirm_window,
                    authenticated_gateway_read, observe, clock)
