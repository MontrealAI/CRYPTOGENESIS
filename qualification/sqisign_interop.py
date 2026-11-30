"""Check the native SQIsign round-3 encodings with a separately packaged Rust port."""

from hashlib import sha256
from pathlib import Path
import re
import shutil
from struct import pack
import tempfile

from cryptogenesis.sovereign_pq import LabError, Sandbox, export_network_filter, lab_output


CRATE = Path(__file__).with_name("sqisign-verifier")
PUBLIC_KEY_BYTES = 83
SIGNATURE_BYTES = 200
NATIVE_MESSAGE_BYTES = 384
PUBLIC_VECTOR_COUNT = 100
VERIFIER_VERSION = "0.6.1"
VERIFIER_CHECKSUM = "83c878f84d15b6219a3022b8671a9763e4b8ec900ad83bb69935caac5184a95b"
DEFENSIVE_CONTROLS = (
    "wrong_public_key_rejected",
    "changed_message_rejected",
    "truncated_signature_rejected",
    "truncated_public_key_rejected",
)


def _record(key, signature, message):
    if len(key) != PUBLIC_KEY_BYTES or len(signature) != SIGNATURE_BYTES or not 0 < len(message) <= 3300:
        raise LabError("SQIsign fixture sizes disagree with the selected parameter set")
    return pack(">I", len(message)) + key + signature + message


def _public_vectors(vector):
    lines = vector.read_text(encoding="ascii")
    records = []
    for expected_index, section in enumerate(lines.strip().split("\n\n")[1:]):
        fields = dict(line.split(" = ", 1) for line in section.splitlines())
        message = bytes.fromhex(fields["msg"])
        signed = bytes.fromhex(fields["sm"])
        if (int(fields["count"]) != expected_index or int(fields["mlen"]) != len(message)
                or int(fields["smlen"]) != len(signed) or signed[SIGNATURE_BYTES:] != message):
            raise LabError("SQIsign vector fields disagree")
        records.append(_record(bytes.fromhex(fields["pk"]), signed[:SIGNATURE_BYTES], message))
    if len(records) != PUBLIC_VECTOR_COUNT:
        raise LabError("SQIsign vector count disagrees with the pinned submission")
    return b"".join(records)


def _bounded_input(workspace, path, size):
    source = lab_output(workspace, path)
    with source.open("rb") as stream:
        content = stream.read(size + 1)
    if len(content) != size:
        raise LabError("native transcript sizes disagree with the selected parameter set")
    return content


def _fresh_transcripts(workspace, labels):
    for label in labels:
        key = _bounded_input(workspace, Path(label) / "sample.pk", PUBLIC_KEY_BYTES)
        signed = _bounded_input(workspace, Path(label) / "sample.sm", SIGNATURE_BYTES + NATIVE_MESSAGE_BYTES)
        yield _record(key, signed[:SIGNATURE_BYTES], signed[SIGNATURE_BYTES:])


def build_rust_verifier(sandbox, rust_root, cargo_cache):
    """Build the pinned verifier port before running the native experiments."""
    workspace = sandbox.workspace
    if not (rust_root / "bin" / "rustc").is_file() or not (rust_root / "bin" / "cargo").is_file():
        raise LabError("provide a trusted Rust distribution with bin/cargo and bin/rustc")
    if not (rust_root / "lib" / "rustlib").is_dir() or not (cargo_cache / "registry").is_dir():
        raise LabError("provide the compiled Rust sysroot and the pre-fetched Cargo registry cache")

    verifier = workspace / "separate-verifier"
    shutil.copytree(CRATE, verifier, ignore=shutil.ignore_patterns("target"))
    file_lock = verifier / "Cargo.lock"
    lock_bytes = file_lock.read_bytes()
    lock_entry = (
        f'name = "sqisign-verify"\nversion = "{VERIFIER_VERSION}"\n'
        rf'source = "[^"\n]+"\nchecksum = "{VERIFIER_CHECKSUM}"'
    )
    if re.search(lock_entry, lock_bytes.decode("utf-8")) is None:
        raise LabError("the Rust verifier's registry package does not match the source pin")
    shutil.copytree(cargo_cache / "registry", workspace / "cargo-cache" / "registry",
                    ignore=shutil.ignore_patterns("src"))

    toolchain = "/rust-toolchain/bin"
    cargo = ["/usr/bin/env", "CARGO_HOME=/lab/cargo-cache",
             f"PATH={toolchain}:/usr/bin:/bin", f"RUSTC={toolchain}/rustc", "RUSTFLAGS=-Clinker=/usr/bin/gcc",
             f"{toolchain}/cargo"]
    with tempfile.TemporaryFile() as policy:
        export_network_filter(policy.fileno(), allow_local_socketpairs=True)
        bindings = tuple((rust_root.resolve() / name, f"/rust-toolchain/{name}") for name in ("bin", "lib"))
        compiler = Sandbox(workspace, policy, toolchain_bindings=bindings)
        compiler.probe()
        rustc_version = compiler.run("separate-verifier", [f"{toolchain}/rustc", "--version"]).strip()
        cargo_version = compiler.run("separate-verifier", cargo + ["--version"]).strip()
        compiler.run("separate-verifier", cargo + ["build", "--jobs", "1", "--release", "--locked", "--offline"], timeout=180)
    return {
        "distribution": "sqisign-verify",
        "version": VERIFIER_VERSION,
        "registry_package_sha256": VERIFIER_CHECKSUM,
        "cargo_lock_sha256": sha256(lock_bytes).hexdigest(),
        "rustc": rustc_version,
        "cargo": cargo_version,
        "arithmetic": "portable Rust kernels",
        "compiler_ipc": "anonymous AF_UNIX socketpairs",
    }


def qualify_rust_verifier(sandbox, vector, native_workspace, labels):
    """Verify public native vectors and fresh synthetic transcripts without a second signer."""
    workspace = sandbox.workspace
    verifier = workspace / "separate-verifier"
    (verifier / "published.bin").write_bytes(_public_vectors(vector))
    (verifier / "fresh.bin").write_bytes(b"".join(_fresh_transcripts(native_workspace, labels)))
    executable = "./target/release/cryptogenesis-sqisign-round3-check"
    groups = {"published": PUBLIC_VECTOR_COUNT, "fresh": len(labels)}
    for name, expected in groups.items():
        response = sandbox.run("separate-verifier", [executable, name + ".bin"], timeout=120)
        if response.strip() != str(expected):
            raise LabError("Rust verifier's executed record count disagrees with the qualification fixture")
    return {
        "published_level_i_signatures_verified": groups["published"],
        "fresh_c_signatures_verified": list(labels),
        "rejections_per_control": sum(groups.values()),
        "defensive_controls": list(DEFENSIVE_CONTROLS),
        "scope": "separately packaged Rust port of the NIST submission verifier, one-way interoperability on one host",
        "production_qualification": False,
    }
