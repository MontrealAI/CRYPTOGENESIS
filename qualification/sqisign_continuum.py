"""Check fresh detached SQIsign signatures across pinned C and Rust implementations."""

from contextlib import ExitStack, contextmanager
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import shutil
from statistics import median
import stat
import subprocess
import tarfile
import tempfile
from time import perf_counter_ns
from zipfile import ZipFile

from cryptogenesis.sovereign_pq import LabError, Sandbox, digest, export_network_filter, lab_output
from cryptogenesis.sovereign_pq_process import limit_build_child

from . import sqisign
from .sqisign_bridge import SANDBOX_BINARY, SQIsignBridge, open_bridge
from .sqisign_interop import compile_rust_fixture, offline_rust_compiler


FIXTURE = Path(__file__).with_name("sqisign-signer")
RUST_REVISION = "bd8bebd36177449c7080eb1310f2f121de352bec"
RUST_ARCHIVE_SHA256 = "409a3750907c7cc931a6d2522556679eab802c7b66208c9f98257aaae4c2d7b8"
ARM_STD_SHA256 = "a603e135d4eb67ababdd193268a69937fa4490bafde592f2c931d17c7567b228"
ARM_TRIPLE = "aarch64-unknown-linux-musl"
ARM_PACKAGE = "rust-std-1.90.0-" + ARM_TRIPLE
EMULATOR_PATH = "/arm64-user-emulator"
KNOWN_ANSWERS = {
    "level1": ("PQCsignKAT_270_SQIsign_p324_3.rsp", sqisign.KAT_SHA256),
    "level3": ("PQCsignKAT_417_SQIsign_p500_27.rsp",
               "986a28c7752428ba0eff2784af4f07b996d259646b192b16407a647a584d7537"),
    "level5": ("PQCsignKAT_549_SQIsign_p664_17.rsp",
               "d3755945811f8eecb8004d1a8c02092311a700f59a4836378d3c54b91f7ec61a"),
}
SCHEME_LIMITS = (
    "Round 3 Level I interoperability is distinct from independent cryptographic or implementation review.",
    "The Rust port retains reference-derived design and verification logic.",
    "Emulator execution measures Arm64 instruction and encoding compatibility only.",
    "Single-host disposable keys and timing observations confer no hardware custody or side-channel assurance.",
)


def _source(checkout, destination):
    with tempfile.TemporaryFile() as archive:
        subprocess.run(
            ["git", "-C", str(checkout), "-c", "tar.umask=0002", "archive", "--format=tar",
             "--prefix=upstream/", RUST_REVISION],
            stdout=archive, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, timeout=25, check=True,
            preexec_fn=limit_build_child,
        )
        archive.seek(0)
        if file_digest(archive, "sha256").hexdigest() != RUST_ARCHIVE_SHA256:
            raise LabError("Rust SQIsign Git archive differs from the pinned release")
        archive.seek(0)
        with tarfile.open(fileobj=archive, mode="r:") as source:
            source.extractall(destination, filter="data")


def _arm_std(archive, destination):
    if not archive.is_file() or archive.is_symlink() or not 0 < archive.stat().st_size <= 40 * 1024**2:
        raise LabError("expected the pinned Rust 1.90.0 Arm64 musl standard-library archive")
    local = destination / (ARM_PACKAGE + ".tar.xz")
    shutil.copyfile(archive, local)
    if digest(local) != ARM_STD_SHA256:
        raise LabError("Arm64 standard-library bytes disagree with the release manifest")
    with tarfile.open(local, mode="r:xz") as source:
        source.extractall(destination, filter="data")
    local.unlink()
    return destination / ARM_PACKAGE / ("rust-std-" + ARM_TRIPLE)


def _known_answers(c_archive, rust_source, rust_root, cargo_cache):
    """Replay the pinned Rust signer's Level I, III and V NIST known answers."""
    candidate = sqisign.identify_archive(c_archive, "broadwell")
    with tempfile.TemporaryDirectory(prefix="sqisign-rust-kat-build-") as build:
        workspace = Path(build).resolve()
        _source(rust_source, workspace)
        pinned_vectors = workspace / "upstream" / "crates" / "kat" / "kat"
        local_zip = workspace / "submission.zip"
        shutil.copyfile(c_archive, local_zip)
        if digest(local_zip) != candidate["sha256"]:
            raise LabError("KAT submission bytes changed after source selection")
        with ZipFile(local_zip) as submission:
            vector_parent = Path(candidate["kat"]).parent
            for name, expected in KNOWN_ANSWERS.values():
                official = submission.read((vector_parent / name).as_posix())
                vector = pinned_vectors / name
                if official != vector.read_bytes() or digest(vector) != expected:
                    raise LabError("Rust signer KAT bytes disagree with the pinned Round 3 submission")
        local_zip.unlink()
        with offline_rust_compiler(workspace, rust_root, cargo_cache) as config:
            compiler, cargo, _ = config
            compiler.run("upstream", [*cargo, "test", "--package", "sqisign-kat", "--test", "kat",
                                       "--release", "--offline", "--locked", "--jobs", "1", "--no-run"], timeout=180)
        choices = [path for path in (workspace / "upstream" / "target" / "release" / "deps").glob("kat-*")
                   if path.is_file() and path.stat().st_mode & stat.S_IXUSR]
        if len(choices) != 1:
            raise LabError("Rust KAT build did not produce exactly one executable test harness")
        binary = lab_output(workspace, choices[0].relative_to(workspace))
        with (tempfile.TemporaryDirectory(prefix="sqisign-rust-kat-run-") as runtime,
              tempfile.TemporaryFile() as policy):
            export_network_filter(policy.fileno())
            sandbox = Sandbox(Path(runtime).resolve(), policy, toolchain_bindings=((binary, "/kat"),))
            sandbox.probe()
            result = sandbox.run(".", ["/usr/bin/env", "RAYON_NUM_THREADS=2", "SQISIGN_KAT_ENTRIES=100",
                                       "/kat", "--test-threads=1"], timeout=420)
        if not all(f"test kat_v3_{level} ... ok" in result.splitlines() for level in KNOWN_ANSWERS):
            raise LabError("Rust signer did not complete the three expected KAT suites")
        return {
            "architecture": "x86_64", "mode": "release, all 100 entries per suite",
            "rust_revision": RUST_REVISION, "harness_binary_sha256": digest(binary),
            "source_distribution_sha256": candidate["sha256"],
            "suites": {level: {"file": name, "sha256": expected, "records": 100, "passed": True}
                       for level, (name, expected) in KNOWN_ANSWERS.items()},
            "scope": "byte-for-byte deterministic key generation and signing, verification and changed-message rejection",
        }


@contextmanager
def _rust_bridge(checkout, rust_root, cargo_cache, *, arm_std=None, emulator=None):
    with (tempfile.TemporaryDirectory(prefix="sqisign-port-build-") as build,
          tempfile.TemporaryDirectory(prefix="sqisign-port-run-") as runtime,
          tempfile.TemporaryFile() as runtime_policy):
        workspace = Path(build).resolve()
        stage = workspace / "fixture"
        shutil.copytree(FIXTURE, stage, ignore=shutil.ignore_patterns("target", "upstream"))
        _source(checkout, stage)
        sysroot = None if arm_std is None else _arm_std(arm_std, workspace)
        toolchain = compile_rust_fixture(workspace, stage.name, rust_root, cargo_cache, arm_sysroot=sysroot)
        binary_dir = Path(stage.name) / "target"
        build_arch = "x86_64"
        if sysroot is not None:
            binary_dir /= ARM_TRIPLE
            build_arch = "aarch64"
        binary = lab_output(workspace, binary_dir / "release" / "cryptogenesis-sqisign-round3-signer")
        with binary.open("rb") as executable:
            header = executable.read(20)
        expected_machine = 183 if sysroot is not None else 62
        if header[:6] != b"\x7fELF\x02\x01" or int.from_bytes(header[18:20], "little") != expected_machine:
            raise LabError("Rust signer executable does not match the requested ELF architecture")
        bindings = [(binary, SANDBOX_BINARY)]
        emulator_record = None
        program = [SANDBOX_BINARY]
        if sysroot is not None:
            bindings.append((emulator.resolve(strict=True), EMULATOR_PATH))
            program.insert(0, EMULATOR_PATH)
        export_network_filter(runtime_policy.fileno())
        sandbox = Sandbox(Path(runtime).resolve(), runtime_policy, toolchain_bindings=bindings)
        sandbox.probe()
        if sysroot is not None:
            version = sandbox.run(".", [EMULATOR_PATH, "--version"], timeout=10).splitlines()[0]
            emulator_record = {"sha256": digest(emulator), "version": version, "sysroot_sha256": ARM_STD_SHA256}
        if (sandbox.run(".", [*program, "architecture"], timeout=10).strip() != build_arch
                or sandbox.run(".", [*program, "sizes"], timeout=10).strip() != "83 270 200"):
            raise LabError("Rust signer disagrees with the architecture or selected parameter set")
        identity = {
            "distribution": "Anchorage Digital sqisign-rs v0.6.40",
            "revision": RUST_REVISION, "git_archive_sha256": RUST_ARCHIVE_SHA256,
            "cargo_lock_sha256": digest(stage / "Cargo.lock"), "harness_sha256": digest(stage / "src" / "main.rs"),
            "license_sha256": {name: digest(stage / "upstream" / name) for name in ("LICENSE-APACHE", "LICENSE-MIT")},
            "binary_sha256": digest(binary), "architecture": build_arch, "emulation": emulator_record,
            **toolchain, "production_qualification": False,
        }
        yield SQIsignBridge(sandbox, identity, program=program)


def _mutated(value):
    return bytes([value[0] ^ 1]) + value[1:]


def _roundtrips(bridges, samples):
    outcomes = []
    preparations = {}
    for origin, signer in bridges.items():
        keygen_times, sign_times = [], []
        transcripts = []
        for index in range(samples):
            message = f"CRYPTOGENESIS/CONTINUUM/sqisign-v3/{origin}/{index}".encode("ascii")
            before = perf_counter_ns()
            public, secret = signer.keygen()
            keygen_done = perf_counter_ns()
            signature = signer.sign(secret, message)
            del secret
            signed_at = perf_counter_ns()
            keygen_times.append(keygen_done - before)
            sign_times.append(signed_at - keygen_done)
            transcripts.append((public, message, signature))
        preparations[origin] = {"keygen_median_ns": int(median(keygen_times)),
                                "sign_median_ns": int(median(sign_times))}
        for receiver, verifier in bridges.items():
            if receiver == origin:
                continue
            verify_times = []
            for index, (public, message, signature) in enumerate(transcripts):
                before = perf_counter_ns()
                if not verifier.verify(public, message, signature):
                    raise LabError(f"fresh SQIsign interoperability failed: {origin} -> {receiver}")
                verify_times.append(perf_counter_ns() - before)
                other_public = transcripts[(index + 1) % samples][0]
                negative_controls = (
                    (other_public, message, signature),
                    (public, _mutated(message), signature),
                    (public, message, _mutated(signature)),
                    (public, message, signature[:-1]),
                )
                if any(verifier.verify(*control) for control in negative_controls):
                    raise LabError(f"SQIsign interoperability rejection control failed: {origin} -> {receiver}")
            outcomes.append({"signed_by": origin, "verified_by": receiver, "valid_signatures": samples,
                             "controls_per_signature": 4, "rejections": 4 * samples,
                             "verify_median_ns": int(median(verify_times))})
    return preparations, outcomes


def qualify(c_archive, rust_source, rust_root, cargo_cache, *, cmake_root=None, arm_std=None, emulator=None,
            samples=3, known_answers=False):
    if type(samples) is not int or not 2 <= samples <= 10:
        raise LabError("round-trip qualification requires between two and ten fresh key samples")
    if (arm_std is None) != (emulator is None):
        raise LabError("provide both the pinned Arm64 musl sysroot archive and a trusted emulator")
    with ExitStack() as stack:
        bridges = {
            "native-c-x86-64": stack.enter_context(open_bridge(c_archive, cmake_root=cmake_root)),
            "rust-x86-64": stack.enter_context(_rust_bridge(rust_source, rust_root, cargo_cache)),
        }
        if arm_std is not None:
            bridges["rust-arm64-emulated"] = stack.enter_context(
                _rust_bridge(rust_source, rust_root, cargo_cache, arm_std=arm_std, emulator=emulator)
            )
        preparations, outcomes = _roundtrips(bridges, samples)
    report = {
        "schema": "cryptogenesis.sqisign-roundtrip.v1",
        "parameter_set": "SQIsign Level I, p324_3", "wire_sizes": {"public_key": 83, "signature": 200},
        "implementations": {name: bridge.identity for name, bridge in bridges.items()},
        "controls": ["different generated public key", "changed message", "changed signature", "truncated signature"],
        "sample_count_per_signer": samples, "preparations": preparations, "roundtrips": outcomes,
        "timing_scope": "wall clock, including isolated process launch and file transport",
        "limits": list(SCHEME_LIMITS), "production_qualification": False,
    }
    if known_answers:
        report["known_answers"] = _known_answers(c_archive, rust_source, rust_root, cargo_cache)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True, help="verified NIST submission or submitters' ZIP")
    parser.add_argument("--rust-source", type=Path, required=True, help="Git checkout containing the pinned signer tag")
    parser.add_argument("--rust-root", type=Path, required=True)
    parser.add_argument("--cargo-cache", type=Path, required=True)
    parser.add_argument("--cmake-root", type=Path)
    parser.add_argument("--arm-std", type=Path)
    parser.add_argument("--arm-emulator", type=Path)
    parser.add_argument("--known-answers", action="store_true", help="also replay all 300 Rust Round 3 vectors")
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.output.exists() or args.output.is_symlink():
            raise LabError("choose a new evidence output")
        result = qualify(args.archive, args.rust_source, args.rust_root, args.cargo_cache, cmake_root=args.cmake_root,
                         arm_std=args.arm_std, emulator=args.arm_emulator, samples=args.samples,
                         known_answers=args.known_answers)
        encoded = json.dumps(result, indent=2, sort_keys=True) + "\n"
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as destination:
            destination.write(encoded)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        parser.exit(2, f"SQIsign round-trip qualification stopped: {error}\n")
    print(encoded, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
