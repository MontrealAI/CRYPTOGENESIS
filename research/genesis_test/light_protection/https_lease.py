"""Supplement to community_https. Check the served default IPv4 certificate through STOP.

Use only a gateway-local TLS context, a separately authorized leaf commitment and
the normal trust store. No socket, ACME request, file changes or fallback to a
different certificate. Recheck after handoff and on independent network readback.
"""
from hashlib import sha256
import ipaddress
import ssl
import time


def check(value):
    if not value:
        raise ValueError("LIGHT HTTPS horizon incomplete")


def verify_context(server, address, expected, stop, protected):
    check(type(stop) is int and str(ipaddress.IPv4Address(address)) == address)
    check(protected() is True and time.time() < stop)
    client = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
    client.hostname_checks_common_name = False
    client.set_alpn_protocols(["http/1.1"])
    check(client.verify_mode == ssl.CERT_REQUIRED and client.check_hostname)
    ci, co, si, so = (ssl.MemoryBIO() for _ in range(4))
    visitor = client.wrap_bio(ci, co, server_hostname=address)
    listener = server.wrap_bio(si, so, server_side=True)
    for _ in range(16):
        done = True
        for peer, outgoing, incoming in ((visitor, co, si), (listener, so, ci)):
            try:
                peer.do_handshake()
            except ssl.SSLWantReadError:
                done = False
            if outgoing.pending:
                incoming.write(outgoing.read())
        if done:
            check(visitor.selected_alpn_protocol() == "http/1.1")
            check(sha256(visitor.getpeercert(binary_form=True)).hexdigest() == expected)
            expires = ssl.cert_time_to_seconds(visitor.getpeercert()["notAfter"])
            check(protected() is True and time.time() < stop < expires)
            return expires
    raise ValueError("LIGHT HTTPS handshake incomplete")
