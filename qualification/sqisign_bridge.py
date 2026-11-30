"""Build and run the real SQIsign Level I NIST bridge in a disposable lab."""

from contextlib import contextmanager
import os
from pathlib import Path
import platform
import shutil
import tempfile
from threading import Lock

from cryptogenesis.sovereign_pq import (
    LabError, Sandbox, digest, export_network_filter, extract_pinned_archive, lab_output,
)

from . import sqisign


PUBLIC_KEY_BYTES = 83
SECRET_KEY_BYTES = 270
SIGNATURE_BYTES = 200
MAX_MESSAGE_BYTES = 1024 * 1024
HARNESS = Path(__file__).with_suffix(".c")
SANDBOX_BINARY = "/sqisign-research-bridge"


def _sized(value, size):
    return isinstance(value, bytes) and len(value) == size


def _message(value):
    return isinstance(value, bytes) and 0 < len(value) <= MAX_MESSAGE_BYTES


class SQIsignBridge:
    """Real disposable signer and verifier without chain or custody authority."""

    def __init__(self, sandbox, identity, *, program=(SANDBOX_BINARY,)):
        self._sandbox = sandbox
        self._lock = Lock()
        self._program = program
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
                    raise LabError("SQIsign bridge produced an unexpected artifact size")
                artifacts.append(data)
            return reply, tuple(artifacts)

    def keygen(self):
        _, (public, secret) = self._operation("keygen", {},
                                             (("key.pub", PUBLIC_KEY_BYTES), ("key.sec", SECRET_KEY_BYTES)))
        return public, secret

    def sign(self, secret, message):
        if not _sized(secret, SECRET_KEY_BYTES) or not _message(message):
            raise ValueError("SQIsign bridge requires a Level I secret key and a bounded nonempty message")
        _, (signature,) = self._operation("sign", {"key.sec": secret, "message.bin": message},
                                          (("signature.bin", SIGNATURE_BYTES),))
        return signature

    def verify(self, public, message, signature):
        if not _sized(public, PUBLIC_KEY_BYTES) or not _message(message) or not _sized(signature, SIGNATURE_BYTES):
            return False
        reply, _ = self._operation("verify", {"key.pub": public, "message.bin": message, "signature.bin": signature}, ())
        if reply not in ("valid", "invalid"):
            raise LabError("SQIsign bridge did not complete a verification decision")
        return reply == "valid"


@contextmanager
def open_bridge(archive_path, *, cmake_root=None):
    """Compile the pinned reference signer and mount only its binary at runtime."""
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise LabError("the SQIsign bridge is currently scoped to Linux x86-64")
    candidate = sqisign.identify_archive(Path(archive_path), "broadwell")
    with (tempfile.TemporaryDirectory(prefix="sqisign-bridge-build-") as scratch,
          tempfile.TemporaryDirectory(prefix="sqisign-bridge-run-") as runtime,
          tempfile.TemporaryFile() as policy):
        export_network_filter(policy.fileno())
        build_workspace = Path(scratch).resolve()
        builder = Sandbox(build_workspace, policy)
        builder.probe()
        extract_pinned_archive(Path(archive_path), candidate, build_workspace)
        reference = build_workspace / candidate["reference"]
        if digest(reference / "LICENSE") != sqisign.LICENSE_SHA256:
            raise LabError("SQIsign bridge submission license differs from the pinned upstream file")
        sqisign._check_build_tree(reference)
        shutil.copyfile(HARNESS, build_workspace / "sqisign_harness.c")
        cmake = sqisign._cmake(build_workspace, cmake_root)
        directory = sqisign._build(builder, cmake, candidate["reference"], "bridge", "ref", 64)
        binary = lab_output(build_workspace, Path(directory) / "build" / "qualification_harness")
        runtime_workspace = Path(runtime).resolve()
        runner = Sandbox(runtime_workspace, policy, toolchain_bindings=((binary, SANDBOX_BINARY),))
        runner.probe()
        if runner.run(".", [SANDBOX_BINARY, "sizes"], timeout=15).strip() != "83 270 200":
            raise LabError("SQIsign bridge binary disagrees with the selected parameter set")
        identity = {
            "profile": "SQIsign 3.0 NIST Level I p324_3 portable-64",
            "distribution": candidate["packaging"], "distribution_sha256": candidate["sha256"],
            "build_tree_sha256": sqisign.BUILD_TREE_SHA256, "harness_sha256": digest(HARNESS),
            "binary_sha256": digest(binary), "compiler": builder.run(".", ["gcc", "--version"], timeout=15).splitlines()[0],
            "production_qualification": False,
        }
        yield SQIsignBridge(runner, identity)
