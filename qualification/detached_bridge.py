"""Private transport for one disposable detached-signature operation."""

import os
from pathlib import Path
import tempfile
from threading import Lock

from cryptogenesis.sovereign_pq import LabError, lab_output


MAX_MESSAGE_BYTES = 1024 * 1024


def _sized(value, size):
    return isinstance(value, bytes) and len(value) == size


def _message(value):
    return isinstance(value, bytes) and 0 < len(value) <= MAX_MESSAGE_BYTES


class DetachedSignatureVerifier:
    """Verify with a fixed executable and a new directory for each public request."""

    def __init__(self, sandbox, identity, *, program, public_size, signature_size, name):
        self._sandbox = sandbox
        self._lock = Lock()
        self._program = program
        self._public_size = public_size
        self._signature_size = signature_size
        self._name = name
        self.identity = identity

    def _operation(self, verb, supplied, expected):
        workspace = self._sandbox.workspace
        # The shared sandbox filter descriptor is rewound for each invocation.
        with self._lock, tempfile.TemporaryDirectory(prefix="operation-", dir=workspace) as folder:
            directory = Path(folder)
            for name, content in supplied.items():
                fd = os.open(directory / name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                with os.fdopen(fd, "wb") as pending:
                    pending.write(content)
            reply = self._sandbox.run(directory.name, [*self._program, verb], timeout=30).strip()
            artifacts = []
            for name, length in expected:
                output = lab_output(workspace, Path(directory.name) / name)
                with output.open("rb") as payload:
                    data = payload.read(length + 1)
                if len(data) != length:
                    raise LabError(f"{self._name} bridge produced an unexpected artifact size")
                artifacts.append(data)
            return reply, tuple(artifacts)

    def verify(self, public, message, signature):
        if not _sized(public, self._public_size) or not _message(message) or not _sized(signature, self._signature_size):
            return False
        supplied = {"key.pub": public, "message.bin": message, "signature.bin": signature}
        reply, _ = self._operation("verify", supplied, ())
        if reply not in ("valid", "invalid"):
            raise LabError(f"{self._name} bridge did not complete a verification decision")
        return reply == "valid"


class DetachedSignatureBridge(DetachedSignatureVerifier):
    """Extend the disposable verifier transport with explicit signing operations."""

    def __init__(self, sandbox, identity, *, program, key_sizes, signature_size, name):
        public_size, self._secret_size = key_sizes
        super().__init__(sandbox, identity, program=program, public_size=public_size,
                         signature_size=signature_size, name=name)

    def keygen(self):
        _, (public, secret) = self._operation("keygen", {},
                                             (("key.pub", self._public_size), ("key.sec", self._secret_size)))
        return public, secret

    def sign(self, secret, message):
        if not _sized(secret, self._secret_size) or not _message(message):
            raise ValueError(f"{self._name} bridge requires its pinned secret-key size and a bounded nonempty message")
        _, (signature,) = self._operation("sign", {"key.sec": secret, "message.bin": message},
                                          (("signature.bin", self._signature_size),))
        return signature
