"""Build and run the real SQIsign Level I NIST bridge in a disposable lab."""

from contextlib import contextmanager
from pathlib import Path
import platform
import shutil
import tempfile

from cryptogenesis.sovereign_pq import (
    LabError, Sandbox, digest, export_network_filter, extract_pinned_archive, lab_output,
)

from . import sqisign
from .detached_bridge import DetachedSignatureBridge, MAX_MESSAGE_BYTES


PUBLIC_KEY_BYTES = 83
SECRET_KEY_BYTES = 270
SIGNATURE_BYTES = 200
HARNESS = Path(__file__).with_suffix(".c")
SANDBOX_BINARY = "/sqisign-research-bridge"


class SQIsignBridge(DetachedSignatureBridge):
    """Real disposable signer and verifier without chain or custody authority."""

    def __init__(self, sandbox, identity, *, program=(SANDBOX_BINARY,)):
        super().__init__(sandbox, identity, program=program, key_sizes=(PUBLIC_KEY_BYTES, SECRET_KEY_BYTES),
                         signature_size=SIGNATURE_BYTES, name="SQIsign")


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
