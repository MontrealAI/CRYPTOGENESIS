"""An operator-local signed-envelope boundary between the public relay and peer mailbox."""

from argparse import ArgumentParser
import os
from pathlib import Path
import socket
from socketserver import BaseRequestHandler
import stat
from struct import pack, unpack
from time import monotonic

from cryptogenesis.codec import canonical, loads
from cryptogenesis.ledger import _integer, _object
from cryptogenesis.submission import ACCOUNT_OPERATIONS, MAX_ENVELOPE, transaction_id

from .live_admission import submit
from .native_signer import _read


SCHEMA = "cryptogenesis.public-intake.v1"
DEADLINE = 20


def _authorize(item):
    _object(item, {"body", "signatures", "proof", "approvals"}, "public signed envelope")
    if type(item["body"]) is not dict or item["body"].get("kind") not in ACCOUNT_OPERATIONS or item["approvals"] != {}:
        raise ValueError("public intake only accepts signed account operations")


def process(directory, request):
    _object(request, {"schema", "envelope"}, "public relay request")
    if request["schema"] != SCHEMA:
        raise ValueError("unsupported public intake protocol")
    item = request["envelope"]
    _authorize(item)
    if len(canonical(item)) > MAX_ENVELOPE:
        raise ValueError("public envelope exceeds the route limit")
    response = submit(directory, item, standard=True)
    return {"schema": SCHEMA, "id": transaction_id(item), "accepted": response.get("accepted") is True}


class IntakeClient:
    def __init__(self, path, uid):
        self.path = Path(path)
        self.uid = _integer(uid, 0, 2**31 - 1, "intake service UID")
        if not self.path.is_absolute() or len(os.fsencode(self.path)) > 103:
            raise ValueError("use an absolute operator-local intake socket")

    def offer(self, item):
        _authorize(item)
        if not stat.S_ISSOCK(self.path.lstat().st_mode):
            raise ValueError("intake endpoint is not a local Unix socket")
        packet = canonical({"schema": SCHEMA, "envelope": item})
        if len(packet) > MAX_ENVELOPE + 256:
            raise ValueError("public intake request exceeds its wire bound")
        deadline = monotonic() + DEADLINE
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(DEADLINE)
            connection.connect(str(self.path))
            _, uid, _ = unpack("=iII", connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            if uid != self.uid:
                raise ValueError("intake server does not have the pinned operating identity")
            connection.sendall(pack("!I", len(packet)) + packet)
            length, = unpack("!I", _read(connection, 4, deadline))
            size = _integer(length, 1, 1024, "intake receipt length")
            result = _object(loads(_read(connection, size, deadline)), {"schema", "id", "accepted"}, "intake receipt")
        if result["schema"] != SCHEMA or result["id"] != transaction_id(item) or type(result["accepted"]) is not bool:
            raise ValueError("intake receipt differs from the offered envelope")
        return result


class Handler(BaseRequestHandler):
    def handle(self):
        try:
            _, uid, _ = unpack("=iII", self.request.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            if uid != self.server.relay_uid:
                return
            deadline = monotonic() + DEADLINE
            length, = unpack("!I", _read(self.request, 4, deadline))
            size = _integer(length, 1, MAX_ENVELOPE + 256, "public envelope frame")
            request = loads(_read(self.request, size, deadline))
            record = canonical(process(self.server.role_directory, request))
            self.request.sendall(pack("!I", len(record)) + record)
        except (OSError, ValueError, KeyError, TypeError):
            return


def main(argv=None):
    from socketserver import UnixStreamServer

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--role-directory", type=Path, required=True)
    parser.add_argument("--socket", type=Path, required=True)
    parser.add_argument("--relay-uid", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        with UnixStreamServer(str(args.socket), Handler) as server:
            args.socket.chmod(0o660)
            server.relay_uid = _integer(args.relay_uid, 0, 2**31 - 1, "public relay UID")
            server.role_directory = args.role_directory
            try:
                server.serve_forever()
            finally:
                args.socket.unlink(missing_ok=True)
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
