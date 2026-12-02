"""Reproduce the SQIsign Round 3 submission in the SOVEREIGN research sandbox."""

from __future__ import annotations

import argparse
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
import platform
import shutil
from subprocess import TimeoutExpired
import tempfile

from cryptogenesis.sovereign_pq import (
    DockerSandbox, LabError, Sandbox, digest, elf64_machine, export_network_filter, extract_pinned_archive, lab_output,
    observations,
)

from .fetch_pq import _check_digest, _download
from .sqisign_interop import build_rust_verifier, qualify_rust_verifier

SUBMISSION = "https://csrc.nist.gov/csrc/media/Projects/pqc-dig-sig/documents/sqisign.zip"
SPECIFICATION = "https://csrc.nist.gov/csrc/media/Projects/pqc-dig-sig/documents/sqisign_specification.pdf"
ARCHIVE_SHA256 = "c2136c49a103f94b69e1a79b3385ad087184b0daee08954ad6807e860edf2261"
KAT_NAME = "PQCsignKAT_270_SQIsign_p324_3.rsp"
KAT_SHA256 = "b632c926c72692f850a71b7f7bb338fb1aeee0d9f3362aa35a8ac6255ca3155b"
LICENSE_SHA256 = "c6596eb7be8581c18be736c846fb9173b69eccf6ef94c5135893ec56bd92ba08"
PUBLISHER_REVISION = "6d017708db403bf83977fa70770fc4f7f9e9ff21"
PUBLISHER_ARCHIVE = "sqisign-nist-v3.github.zip"
PUBLISHER_URL = "https://codeload.github.com/SQISign/the-sqisign/zip/" + PUBLISHER_REVISION
PUBLISHER_SHA256 = "95308dd39f618e19ff8c9334989426f958a56e3dd64b829906e35c089865d07f"
BUILD_TREE_SHA256 = "5404c825a9bfea3f6ffc4bfddec88a4777414bb3f1f58c0a0ce9c16705511096"
BUILD_TREE_COUNT = 345
OUT_OF_SCOPE_TESTS = {"mp_test_utils.h", "mp_test_utils.c", "test_mp.c", "bench_mp.c"}
REFERENCE = "SQIsign/Reference_Implementation"
TARGET = "p324_3"
HARNESS = Path(__file__).with_name("sqisign_harness.c")
ARCHITECTURES = {"x86_64": "broadwell", "aarch64": "arm64"}
ELF_MACHINES = {"x86_64": 62, "aarch64": 183}
RUN_TIMEOUT = 180


def source_lock(implementation):
    if implementation not in ARCHITECTURES.values():
        raise LabError("unrecognized SQIsign optimization target")
    return {
        "id": "sqisign", "archive": "sqisign.zip", "sha256": ARCHIVE_SHA256,
        "kat": f"SQIsign/KAT/{KAT_NAME}", "kat_sha256": KAT_SHA256,
        "reference": REFERENCE, "optimized": "SQIsign/Additional_Implementations/" + implementation,
        "url": SUBMISSION, "packaging": "NIST Round 3 submission",
    }


def publisher_lock():
    directory = f"the-sqisign-{PUBLISHER_REVISION}"
    return {
        "id": "sqisign-publisher", "archive": PUBLISHER_ARCHIVE, "sha256": PUBLISHER_SHA256,
        "kat": f"{directory}/KAT/{KAT_NAME}", "kat_sha256": KAT_SHA256,
        "reference": directory, "optimized": directory,
        "url": PUBLISHER_URL, "packaging": "submitters' pinned nist-v3 Git archive",
        "revision": PUBLISHER_REVISION,
    }


def identify_archive(path, implementation):
    for candidate in (source_lock(implementation), publisher_lock()):
        try:
            _check_digest(path, candidate)
        except ValueError:
            continue
        return candidate
    raise LabError("archive bytes do not match the NIST or submitters' pinned distribution")


def fetch_archive(path):
    """Acquire one of the two public hash-pinned source distributions."""
    path = Path(path)
    if path.exists() or path.is_symlink():
        identify_archive(path, "broadwell")
        return path
    path.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
    mirror = path.with_name(PUBLISHER_ARCHIVE)
    if mirror.exists() or mirror.is_symlink():
        _check_digest(mirror, publisher_lock())
        return mirror
    with tempfile.TemporaryDirectory(prefix="sqisign-download-", dir=path.parent) as folder:
        errors = []
        for candidate, destination in ((source_lock("broadwell"), path), (publisher_lock(), mirror)):
            download = Path(folder) / "archive.zip"
            try:
                _download(candidate, download)
                _check_digest(download, candidate)
            except (OSError, ValueError) as exc:
                errors.append(str(exc))
                download.unlink(missing_ok=True)
                continue
            try:
                destination.hardlink_to(download)
            except FileExistsError:
                _check_digest(destination, candidate)
            return destination
    raise LabError("could not obtain a pinned SQIsign distribution: " + "; ".join(errors))


def _check_build_tree(root):
    files = []
    for entry in sorted(root.rglob("*"), key=lambda item: item.relative_to(root).as_posix()):
        relative = entry.relative_to(root).as_posix()
        if relative not in ("CMakeLists.txt", "LICENSE") and not relative.startswith((".cmake/", "apps/", "include/", "src/", "test/")):
            continue
        if not entry.is_file() or (relative.startswith("src/mp/ref/lvlx/test/") and entry.name in OUT_OF_SCOPE_TESTS):
            continue
        content = entry.read_bytes()
        if relative == "CMakeLists.txt":
            # NIST's optimized packaging changes a default that this runner always sets explicitly.
            for target in (b"broadwell", b"arm64"):
                content = content.replace(b'SET(SQISIGN_BUILD_TYPE "' + target + b'")',
                                          b'SET(SQISIGN_BUILD_TYPE "ref")')
        files.append(f"{sha256(content).hexdigest()}  {relative}\n")
    actual = sha256("".join(files).encode("utf-8")).hexdigest()
    if len(files) != BUILD_TREE_COUNT or actual != BUILD_TREE_SHA256:
        raise LabError("pinned submission and submitters' build-input manifest disagree")


def _cmake(workspace, supplied_root):
    if supplied_root is None:
        if not Path("/usr/bin/cmake").is_file():
            raise LabError("install system CMake in /usr/bin or supply a trusted --cmake-root")
        return "/usr/bin/cmake"
    system = Path(supplied_root).resolve(strict=True)
    binary = system / "bin" / "cmake"
    modules = sorted((system / "share").glob("cmake-*"))
    if not binary.is_file() or len(modules) != 1 or not (modules[0] / "Modules").is_dir():
        raise LabError("expected a CMake installation containing bin/cmake and share/cmake-*/Modules")
    staged = workspace / "cmake-toolchain"
    (staged / "bin").mkdir(parents=True)
    (staged / "share").mkdir()
    shutil.copy2(binary, staged / "bin" / "cmake")
    shutil.copytree(modules[0], staged / "share" / modules[0].name)
    return "/lab/cmake-toolchain/bin/cmake"


def _wrapper(workspace, source, label, implementation, *, signing=True):
    # Build a local harness against the submission's native NIST API target.
    # The package sources remain byte-identical to the selected archive files.
    directory = workspace / label
    directory.mkdir()
    signing_definition = "ENABLE_SIGN " if signing else ""
    (directory / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.13)\n"
        "project(SQIsignQualification LANGUAGES C ASM)\n"
        f'add_subdirectory("/lab/{source}" sqisign)\n'
        'add_executable(qualification_harness "/lab/sqisign_harness.c")\n'
        f"target_compile_definitions(qualification_harness PRIVATE {signing_definition}SQISIGN_BUILD_TYPE_{implementation.upper()})\n"
        f"target_link_libraries(qualification_harness PRIVATE sqisign_{TARGET}_nistapi)\n",
        encoding="ascii",
    )
    return label


def _build(sandbox, cmake, source, label, implementation, radix, *, signing=True):
    directory = _wrapper(sandbox.workspace, source, label, implementation, signing=signing)
    verifier_flags = () if signing else (
        "-DENABLE_SIGN=OFF", "-DCMAKE_C_FLAGS=-ffunction-sections -fdata-sections",
        "-DCMAKE_EXE_LINKER_FLAGS=-Wl,--gc-sections",
    )
    sandbox.run(directory, [cmake, "-S", ".", "-B", "build", "-G", "Unix Makefiles",
                            "-DCMAKE_C_COMPILER=/usr/bin/gcc", "-DCMAKE_BUILD_TYPE=Release",
                            "-DENABLE_STRICT=OFF", "-DENABLE_TESTS=OFF", "-DBUILD_TESTING=OFF",
                            f"-DSQISIGN_BUILD_TYPE={implementation}", f"-DGF_RADIX={radix}", *verifier_flags])
    targets = (f"PQCgenKAT_sign_{TARGET}", "qualification_harness") if signing else ("qualification_harness",)
    sandbox.run(directory, [cmake, "--build", "build", "--parallel", "2", "--target",
                            *targets])
    return directory


def _check_kat(path, workspace=None):
    home = path.parent if workspace is None else workspace
    path = lab_output(home, path.relative_to(home))
    if path.stat().st_size > 2 * 1024**2:
        raise LabError("SQIsign KAT output missing or exceeds the response budget")
    sequence = [line for line in path.read_bytes().splitlines() if line.startswith(b"count = ")]
    if sequence != [f"count = {index}".encode("ascii") for index in range(100)] or digest(path) != KAT_SHA256:
        raise LabError("native SQIsign vectors differ from the pinned NIST submission")
    return 100


def _transfer_public_transcript(workspace, origin, target):
    target_path = workspace / target
    if target_path.resolve(strict=True) != target_path:
        raise LabError("native SQIsign transcript receiver path was redirected")
    for suffix, expected in (("pk", 83), ("sm", 584)):
        source = lab_output(workspace, Path(origin) / ("sample." + suffix))
        with source.open("rb") as data:
            payload = data.read(expected + 1)
        if len(payload) != expected:
            raise LabError("native SQIsign transcript has an unexpected length")
        destination = target_path / ("peer." + suffix)
        destination.unlink(missing_ok=True)
        with destination.open("xb") as output:
            output.write(payload)


def qualify(path, *, samples=5, cmake_root=None, docker_image=None, rust_root=None, cargo_cache=None):
    architecture = platform.machine()
    if platform.system() != "Linux" or architecture not in ARCHITECTURES:
        raise LabError("this SQIsign qualification profile requires native Linux x86-64 or Arm64")
    if type(samples) is not int or not 1 <= samples <= 25:
        raise LabError("samples must be an integer between 1 and 25")
    if docker_image is not None and cmake_root is not None:
        raise LabError("Docker qualification uses the toolchain image's CMake")
    if (rust_root is None) != (cargo_cache is None):
        raise LabError("the separate verifier needs --rust-root and --cargo-cache together")
    if docker_image is not None and rust_root is not None:
        raise LabError("the separate verifier currently uses the local bubblewrap sandbox")
    if architecture != "x86_64" and rust_root is not None:
        raise LabError("the separate Rust verifier input profile requires Linux x86-64")
    tools = ("docker",) if docker_image is not None else ("bwrap", "gcc", "make")
    for tool in tools:
        if not shutil.which(tool):
            raise LabError(f"research tool unavailable: {tool}")
    target = ARCHITECTURES[architecture]
    cpuinfo = Path("/proc/cpuinfo").read_text(encoding="ascii").splitlines()
    processor = next((line.partition(":")[2].strip() for line in cpuinfo if line.startswith("model name")), None)
    if architecture == "x86_64":
        flags = set(next((line.partition(":")[2].split() for line in cpuinfo if line.startswith("flags")), ()))
        if not {"adx", "bmi2", "avx2"}.issubset(flags):
            raise LabError("Broadwell qualification requires ADX, BMI2 and AVX2")
    candidate = identify_archive(Path(path), target)
    builds = (("portable-64", candidate["reference"], "ref", 64),
              ("portable-32-radix", candidate["reference"], "ref", 32),
              ("optimized-native", candidate["optimized"], target, 64))
    outcomes = {}
    policy_file = nullcontext() if docker_image is not None else tempfile.TemporaryFile()
    temp_root = "/tmp" if docker_image is not None else None
    verifier_directory = nullcontext() if rust_root is None else tempfile.TemporaryDirectory(prefix="sqisign-verifier-")
    with (tempfile.TemporaryDirectory(prefix="sovereign-sqisign-", dir=temp_root) as scratch,
          policy_file as policy, verifier_directory as verifier_scratch):
        workspace = Path(scratch).resolve()
        if docker_image is None:
            cmake = _cmake(workspace, cmake_root)
            export_network_filter(policy.fileno())
            sandbox = Sandbox(workspace, policy)
        else:
            cmake = "/usr/bin/cmake"
            sandbox = DockerSandbox(workspace, docker_image)
        sandbox.probe()
        if sandbox.run(".", ["uname", "-m"], timeout=15).strip() != architecture:
            raise LabError("SQIsign sandbox architecture disagrees with the host")
        rust_evidence = None
        if verifier_scratch is not None:
            verifier_sandbox = Sandbox(Path(verifier_scratch).resolve(), policy)
            verifier_sandbox.probe()
            rust_evidence = build_rust_verifier(verifier_sandbox, rust_root, cargo_cache)
        vector = extract_pinned_archive(Path(path), candidate, workspace)
        _check_kat(vector, workspace)
        for source in {candidate["reference"], candidate["optimized"]}:
            if digest(workspace / source / "LICENSE") != LICENSE_SHA256:
                raise LabError("submission license differs from the pinned upstream file")
            _check_build_tree(workspace / source)
        shutil.copyfile(HARNESS, workspace / "sqisign_harness.c")
        toolchain = {
            "cmake": sandbox.run(".", [cmake, "--version"], timeout=15).splitlines()[0],
            "compiler": sandbox.run(".", ["gcc", "--version"], timeout=15).splitlines()[0],
        }
        for label, source, implementation, radix in builds:
            directory = _build(sandbox, cmake, source, label, implementation, radix)
            kat_executable = f"build/sqisign/apps/PQCgenKAT_sign_{TARGET}"
            harness_executable = "build/qualification_harness"
            executables = {
                role: lab_output(workspace, Path(directory) / executable)
                for role, executable in (("kat", kat_executable), ("harness", harness_executable))
            }
            if any(elf64_machine(path) != ELF_MACHINES[architecture] for path in executables.values()):
                raise LabError("SQIsign executable architecture disagrees with the host")
            sandbox.run(directory, ["./" + kat_executable], timeout=RUN_TIMEOUT)
            regenerated = lab_output(workspace, Path(directory) / KAT_NAME)
            count = _check_kat(regenerated, workspace)
            results = sandbox.run(directory, ["./" + harness_executable, str(samples)], timeout=RUN_TIMEOUT)
            measured = observations(results, samples)
            if (measured["public_key_bytes"], measured["signature_bytes"], measured["transcript_bytes"]) != (83, 200, 384):
                raise LabError("native key, signature or transcript size differs from the chosen parameter set")
            outcomes[label] = {"implementation": implementation, "field_radix": radix,
                               "kat_records": count, "kat_sha256": digest(regenerated),
                               "binary_sha256": {role: digest(path) for role, path in executables.items()}, **measured}
        crosschecks = []
        for origin in outcomes:
            for destination in outcomes:
                if origin == destination:
                    continue
                _transfer_public_transcript(workspace, origin, destination)
                sandbox.run(destination, ["./build/qualification_harness", "cross-verify"], timeout=RUN_TIMEOUT)
                crosschecks.append({"signed_by": origin, "verified_by": destination, "passed": True})
        if rust_evidence is not None:
            _check_kat(vector, workspace)
            rust_evidence.update(qualify_rust_verifier(verifier_sandbox, vector, workspace, tuple(outcomes)))
    report = {
        "schema": "cryptogenesis.sqisign-evidence.v1", "verdict": "research-only-native-reproduction",
        "candidate": "SQIsign 3.0", "parameter_set": "NIST Level I (p324_3)",
        "source": {"submission": SUBMISSION, "specification": SPECIFICATION, "sha256": candidate["sha256"],
                   "packaging": candidate["packaging"], "retrieval_url": candidate["url"],
                   "publisher_revision": candidate.get("revision"), "build_tree_sha256": BUILD_TREE_SHA256,
                   "build_tree_count": BUILD_TREE_COUNT, "license": "Apache-2.0 with included notices",
                   "license_sha256": LICENSE_SHA256},
        "platform": {"system": platform.system(), "architecture": architecture,
                     "cpu_model": processor, "optimization_target": target, **toolchain},
        "sandbox": {"backend": "bubblewrap" if docker_image is None else "docker",
                    "docker_image_id": docker_image, "network_probe_denied_inet_inet6_unix": True,
                    "resource_bounded": True},
        "implementations": outcomes, "fresh_native_cross_verification": crosschecks,
        "defensive_controls": {name: True for name in ("wrong_key_rejected", "changed_signature_rejected",
                                                       "changed_message_rejected", "truncated_signed_message_rejected")},
        "scope": "one host architecture; two portable field radix modes and one native optimized supplied implementation",
        "provenance": "pinned upstream sources and native system randomness for fresh synthetic transcripts",
        "production_qualification": False,
    }
    if rust_evidence is not None:
        report["separate_verifier"] = rust_evidence
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--fetch", action="store_true", help="fetch a pinned NIST or submitter archive if missing")
    parser.add_argument("--cmake-root", type=Path, help="trusted local CMake distribution, if /usr/bin/cmake is absent")
    parser.add_argument("--docker-image", help="immutable local research-toolchain image ID (sha256:...)")
    parser.add_argument("--rust-root", type=Path, help="trusted standalone Rust distribution with cargo and rustc")
    parser.add_argument("--cargo-cache", type=Path, help="CARGO_HOME pre-fetched against the verifier lockfile")
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.output is not None and (args.output.exists() or args.output.is_symlink()):
            raise LabError("choose a new evidence output")
        source = fetch_archive(args.archive) if args.fetch else args.archive
        result = qualify(source, samples=args.samples, cmake_root=args.cmake_root, docker_image=args.docker_image,
                         rust_root=args.rust_root, cargo_cache=args.cargo_cache)
    except (ValueError, OSError, TimeoutExpired) as exc:
        parser.exit(2, f"SQIsign qualification stopped: {exc}\n")
    output = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as destination:
            destination.write(output)
    print(output, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
