"""Use enrolled native signing keys through authenticated local device brokers."""

from dataclasses import dataclass
import os
from pathlib import Path
import secrets
import socket
import stat
from struct import pack, unpack
from time import monotonic

from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.crypto import CryptoError, MAX_MESSAGE_BYTES
from cryptogenesis.ledger import _integer, _object
from cryptogenesis.wallet import _read_regular


SCHEMA = "cryptogenesis.native-device-signing.v1"
EVIDENCE_SCHEMA = "cryptogenesis.native-device-signing.v2"
FRAME_LIMIT = 32 * 1024
DEADLINE_SECONDS = 10


def _read(connection, length, deadline):
    data = bytearray()
    while len(data) < length:
        connection.settimeout(max(0, deadline - monotonic()))
        part = connection.recv(length - len(data))
        if not part:
            raise CryptoError("the device broker closed an incomplete response")
        data.extend(part)
    return bytes(data)


@dataclass(frozen=True)
class DeviceKey:
    algorithm: str
    public_key: str
    socket_path: str
    uid: int

    def sign(self, backend, message, *, evidence=None):
        if type(message) is not bytes or not 1 <= len(message) <= MAX_MESSAGE_BYTES:
            raise CryptoError("invalid device signing message")
        identity = secrets.token_hex(32)
        fields = {"schema": SCHEMA, "request": identity, "algorithm": self.algorithm,
                  "public_key": self.public_key, "message_length": len(message)}
        proof = b""
        if evidence is not None:
            proof = canonical(evidence)
            if len(proof) > MAX_BYTES:
                raise CryptoError("native device evidence exceeds its frame bound")
            fields.update(schema=EVIDENCE_SCHEMA, evidence_length=len(proof))
        header = canonical(fields)
        deadline = monotonic() + DEADLINE_SECONDS
        try:
            if not stat.S_ISSOCK(os.lstat(self.socket_path).st_mode):
                raise CryptoError("pinned device broker path must be a Unix socket")
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
                connection.settimeout(DEADLINE_SECONDS)
                connection.connect(self.socket_path)
                _, uid, _ = unpack("=iII", connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
                if uid != self.uid:
                    raise CryptoError("native signing broker does not have the pinned local identity")
                connection.settimeout(max(0, deadline - monotonic()))
                connection.sendall(pack("!I", len(header)) + header + message + proof)
                length, = unpack("!I", _read(connection, 4, deadline))
                if not 1 <= length <= FRAME_LIMIT:
                    raise CryptoError("native signing broker response exceeds its bound")
                result = _object(loads(_read(connection, length, deadline)),
                                 {"schema", "request", "signature"}, "device broker response")
        except CryptoError:
            raise
        except (OSError, ValueError) as error:
            raise CryptoError("the enrolled device broker is unavailable or returned an invalid response") from error
        if (result["schema"] != fields["schema"] or result["request"] != identity
                or not backend.verify(self.algorithm, self.public_key, result["signature"], message)):
            raise CryptoError("device signature does not match the enrolled key and exact request")
        return result["signature"]


def load_devices(path, policy):
    document = _object(_read_regular(Path(path), private=True), {"schema", "keys"}, "native device registry")
    entries = _object(document["keys"], set(policy["keys"]), "native device routes")
    if document["schema"] != SCHEMA:
        raise CryptoError("unsupported native device registry")
    keys = {}
    for algorithm, public in policy["keys"].items():
        route = _object(entries[algorithm], {"public_key", "socket", "uid"}, "native device route")
        address = route["socket"]
        if (route["public_key"] != public or type(address) is not str or not address.isascii()
                or not address.startswith("/") or not 1 < len(address) <= 103 or "\0" in address
                or Path(address).as_posix() != address or ".." in Path(address).parts):
            raise CryptoError("native device route does not match the certified policy or a local socket")
        uid = _integer(route["uid"], 0, 2**31 - 1, "local device broker UID")
        keys[algorithm] = DeviceKey(algorithm, public, address, uid)
    if len({key.socket_path for key in keys.values()}) != len(keys):
        raise CryptoError("each native signature family requires its own broker endpoint")
    return keys
