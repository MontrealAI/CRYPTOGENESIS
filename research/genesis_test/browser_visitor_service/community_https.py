"""Bounded HTTP/1.1 TLS listener for the H5 public application only.

Run under the unprivileged edge account with a pre-bound listening socket.
The supervisor owns STOP and must also end the process on protection loss.
No administrative routes, client address storage, or request logging.
"""
import re
import socket
import ssl
import threading
import time
from http import HTTPStatus


def require(test):
    if not test:
        raise ValueError("invalid public request")


def request(stream, deadline):
    def receive(limit):
        remaining = deadline - time.monotonic()
        require(remaining > 0)
        stream.settimeout(remaining)
        part = stream.recv(limit)
        require(part)
        return part

    data = bytearray()
    while b"\r\n\r\n" not in data:
        require(len(data) < 16384)
        data.extend(receive(min(4096, 16384-len(data))))
    header, _, body = data.partition(b"\r\n\r\n")
    lines = header.decode("ascii").split("\r\n")
    method, path, version = lines[0].split(" ")
    require(version == "HTTP/1.1" and method in ("GET", "POST")
            and path.startswith("/") and not path.startswith("//")
            and len(path) <= 2048 and all(32 < ord(c) < 127 for c in path))
    fields = {}
    for row in lines[1:]:
        key, sep, value = row.partition(":")
        key = key.lower()
        require(sep and re.fullmatch("[a-z0-9-]+", key)
                and key not in fields and all(32 <= ord(c) < 127 for c in value))
        fields[key] = value.strip()
    require(fields.get("host") and not fields.keys() & {
        "transfer-encoding", "expect", "content-encoding", "upgrade"})
    size = fields.get("content-length", "0")
    require(re.fullmatch(r"0|[1-9][0-9]{0,5}", size))
    length = int(size)
    require(len(body) <= length <= 131072 and (method == "POST") == (length > 0))
    while len(body) < length:
        body.extend(receive(length-len(body)))
    return method, path, dict(host=fields["host"], origin=fields.get("origin"),
                             media_type=fields.get("content-type"), body=bytes(body))


def context(chain, key):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.set_alpn_protocols(["http/1.1"])
    ctx.load_cert_chain(chain, key)
    return ctx


def verified_ipv4_context(chain, key, address, expected_leaf_sha256):
    """Check the actual default certificate locally before handing this context to serve()."""
    import ipaddress
    ip = str(ipaddress.IPv4Address(address))
    require(ip == address)
    ctx = context(chain, key)
    client = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
    client.hostname_checks_common_name = False
    client.set_alpn_protocols(["http/1.1"])
    _verify_pair(ctx, client, ip, expected_leaf_sha256)
    return ctx


def _verify_pair(ctx, client, ip, expected):
    import hashlib
    require(client.verify_mode == ssl.CERT_REQUIRED and client.check_hostname)
    # A literal IP selects the default certificate without a DNS SNI name.
    ci, co, si, so = (ssl.MemoryBIO() for _ in range(4))
    visitor = client.wrap_bio(ci, co, server_hostname=ip)
    server = ctx.wrap_bio(si, so, server_side=True)
    for _ in range(16):
        complete = True
        for peer, output, target in ((visitor, co, si), (server, so, ci)):
            try:
                peer.do_handshake()
            except ssl.SSLWantReadError:
                complete = False
            if output.pending:
                target.write(output.read())
        if complete:
            require(visitor.selected_alpn_protocol() == "http/1.1")
            require(hashlib.sha256(visitor.getpeercert(binary_form=True)).hexdigest() == expected)
            return
    raise ValueError("public TLS handshake incomplete")


def serve(listener, ctx, app, protected, stop):
    from public_visitor_application import CommunityVisitorApplication
    require(type(app) is CommunityVisitorApplication and type(stop) is int
            and listener.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN))
    capacity = threading.BoundedSemaphore(24)
    closed = threading.Event()
    end = time.monotonic() + stop - time.time()

    def active():
        return (not closed.is_set() and time.time() < stop and time.monotonic() < end
                and protected() is True)

    def worker(conn):
        try:
            with conn:
                conn.settimeout(5)
                with ctx.wrap_socket(conn, server_side=True) as stream:
                    try:
                        method, path, args = request(stream, min(end, time.monotonic()+15))
                        stream.settimeout(10)
                        require(active())
                        code, headers, body = app.handle(method, path, **args)
                    except ValueError:
                        code, headers, body = 400, {}, b""
                    except Exception:
                        code, headers, body = 503, {}, b""
                    if not active():
                        return
                    headers.update({"Content-Length": str(len(body)), "Connection": "close",
                                    "Cross-Origin-Resource-Policy": "same-origin"})
                    prefix = "HTTP/1.1 %d %s\r\n" % (code, HTTPStatus(code).phrase)
                    prefix += "".join(f"{k}: {v}\r\n" for k,v in headers.items())
                    stream.settimeout(min(10, max(.001, end-time.monotonic())))
                    stream.sendall((prefix+"\r\n").encode("ascii")+body)
        except Exception:
            # A lost response must never cause a second dispatch.
            pass
        finally:
            capacity.release()

    listener.settimeout(.25)
    try:
        while active():
            try:
                conn = listener.accept()[0]
            except TimeoutError:
                continue
            if not capacity.acquire(False):
                conn.close()
                continue
            try:
                threading.Thread(target=worker, args=(conn,), daemon=True).start()
            except BaseException:
                conn.close()
                capacity.release()
                raise
    finally:
        closed.set()
        listener.close()


def serve_pinned_ipv4(listener, app, protected, stop, *, chain, key,
                      expected_origin, expected_leaf_sha256):
    """Controller entry point for a measured public IPv4 profile, never for owner TLS.

    Take ownership of the prebound listener. Keep the exact verified context
    for serving. The controller supplies both independently approved pins.
    """
    import ipaddress
    try:
        require(type(stop) is int and time.time() < stop and protected() is True)
        end = time.monotonic() + (stop - time.time())
        require(type(expected_leaf_sha256) is str and re.fullmatch("[0-9a-f]{64}", expected_leaf_sha256))
        require(type(expected_origin) is str and app.origin == expected_origin)
        address = str(ipaddress.IPv4Address(app.host))
        require(app.host == address and expected_origin == "https://" + address)
        app.admission.check_window()
        ctx = verified_ipv4_context(chain, key, address, expected_leaf_sha256)
        app.admission.check_window()

        def ready():
            return time.monotonic() < end and time.time() < stop and protected() is True

        require(ready())
        # serve verifies the concrete CommunityVisitorApplication and checks
        # its protection callback on arrival, dispatch and response.
        return serve(listener, ctx, app, ready, stop)
    finally:
        listener.close()
