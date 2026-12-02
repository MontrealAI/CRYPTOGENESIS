"""Length-prefixed, read-only native peer messages over the existing authenticated TLS channel."""

from .codec import MAX_BYTES, digest, loads
from .ledger import LedgerError

COMPONENT = "networking"
HTTP = "pinned-tls-http-reads-v1"
FRAMED = "pinned-tls-framed-reads-v2"
ALPN = "cryptogenesis-read/2"
PIN_BYTES = 193  # Two 384-bit hex digests and the separator.
SPEC = digest("native-peer-wire-v2", {"alpn": ALPN, "request": "193-byte descriptor digest, u8 path length, ascii path",
    "response": "u32be byte length followed by native JSON; zero length means no value", "max_path": 100,
    "max_response": MAX_BYTES, "trust": "mutual TLS 1.3, pinned leaves, same topology and request deadline"})


def validate(old, new):
    if (old["implementation"] != HTTP or new["implementation"] != FRAMED or new["specification"] != SPEC):
        raise LedgerError("unsupported or unreviewed peer wire transition")


def pin(state):
    selected = state.get("evolution_registry", {}).get("active", {}).get(COMPONENT)
    if selected is None or selected["implementation"] == HTTP:
        return None
    if selected["implementation"] != FRAMED or selected["specification"] != SPEC:
        raise LedgerError("unsupported active peer wire")
    return digest("native-peer-wire-descriptor-v2", selected).encode("ascii")


def receive(connection, length):
    raw = bytearray()
    while len(raw) < length:
        part = connection.recv(min(65536, length - len(raw)))
        if not part:
            raise ValueError("incomplete bounded peer frame")
        raw.extend(part)
    return bytes(raw)


def client_read(sock, expected, path):
    if sock.selected_alpn_protocol() != ALPN or type(expected) is not bytes or len(expected) != PIN_BYTES:
        raise ValueError("authenticated peer did not negotiate the reviewed wire protocol")
    raw = path.encode("ascii")
    sock.sendall(expected + bytes([len(raw)]) + raw)
    size = int.from_bytes(receive(sock, 4), "big")
    if size > MAX_BYTES:
        raise ValueError("peer reply exceeds the native wire limit")
    return loads(receive(sock, size)) if size else None


def serve(sock, selected, lookup):
    from .peer_tls import READ_PATH
    if selected is None or receive(sock, PIN_BYTES) != selected:
        return False
    size = receive(sock, 1)[0]
    if not 1 <= size <= 100:
        return False
    path = receive(sock, size).decode("ascii")
    if not READ_PATH.fullmatch(path):
        return False
    data = lookup(path)
    if data is None:
        sock.sendall(bytes(4))
        return False
    if type(data) is not bytes or not 1 <= len(data) <= MAX_BYTES:
        return False
    sock.sendall(len(data).to_bytes(4, "big") + data)
    return True
