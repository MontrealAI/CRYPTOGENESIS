"""Qualify real FAEST-128f v3 signatures with disposable keys."""

import argparse
from contextlib import ExitStack, contextmanager
import json
from pathlib import Path
import platform
import shutil
from statistics import median
import subprocess
import tempfile
from time import perf_counter_ns

from cryptogenesis.sovereign_pq import (
    LabError, Sandbox, digest, export_network_filter, extract_pinned_archive, lab_output, load_lock,
)

from .detached_bridge import DetachedSignatureBridge
from .fetch_pq import _fetch_one


PUBLIC_KEY_BYTES = 32
SECRET_KEY_BYTES = 32
SIGNATURE_BYTES = 5170
HARNESS = Path(__file__).with_suffix(".c")
SANDBOX_BINARY = "/faest-research-bridge"
KAT_COMMAND = "NIST-KATs/PQCgenKAT_sign"
KAT_OUTPUT = {"reference": "PQCsignKAT_faest_128f.rsp", "optimized": "PQCsignKAT_32.rsp"}


def _candidate():
    return next(candidate for candidate in load_lock() if candidate["id"] == "faest")


def _platform(roles):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise LabError("the FAEST bridge currently targets Linux x86-64")
    if "optimized" in roles:
        cpu = Path("/proc/cpuinfo").read_text(encoding="ascii").splitlines()
        features = set(next((line.partition(":")[2].split() for line in cpu if line.startswith("flags")), ()))
        if not {"avx2", "aes", "pclmulqdq", "bmi2"}.issubset(features):
            raise LabError("the optimized FAEST cross-check requires AVX2, AES, PCLMULQDQ and BMI2")


def _build_binary(builder, candidate, role, known_answers):
    directory = candidate[role]
    target = KAT_COMMAND if known_answers else "libfaest.a"
    builder.run(directory, ["make", "--silent", "-j1", "CC=gcc", "CXX=g++", target])
    vectors = None
    if known_answers:
        builder.run(directory, [f"./{KAT_COMMAND}"])
        path = lab_output(builder.workspace, Path(directory) / KAT_OUTPUT[role])
        with path.open("rb") as published:
            records = sum(line.startswith(b"count = ") for line in published)
        actual = digest(path)
        if records != 100 or actual != candidate["kat_sha256"]:
            raise LabError("FAEST known answers disagree with the pinned official vector file")
        vectors = {"records": records, "sha256": actual}

    # Deliberately link no deterministic KAT RNG into the disposable bridge.
    builder.run(directory, ["gcc", "-std=gnu11", "-O3", "-I.", "-flto=auto",
                            "/lab/faest_bridge.c", "libfaest.a", "-lcrypto", "-o", "faest_bridge"])
    return lab_output(builder.workspace, Path(directory) / "faest_bridge"), vectors


@contextmanager
def _open_bridges(archive_path, roles, *, known_answers=False):
    _platform(roles)
    candidate = _candidate()
    with ExitStack() as resources:
        workspace = Path(resources.enter_context(tempfile.TemporaryDirectory(prefix="faest-build-"))).resolve()
        policy = resources.enter_context(tempfile.TemporaryFile())
        export_network_filter(policy.fileno())
        builder = Sandbox(workspace, policy)
        builder.probe()
        vector = extract_pinned_archive(Path(archive_path), candidate, workspace)
        shutil.copyfile(HARNESS, workspace / "faest_bridge.c")
        compiler = builder.run(".", ["gcc", "--version"], timeout=15).splitlines()[0]
        bridges = {}
        for role in roles:
            binary, vectors = _build_binary(builder, candidate, role, known_answers)
            runtime = Path(resources.enter_context(tempfile.TemporaryDirectory(prefix="faest-run-"))).resolve()
            runtime_policy = resources.enter_context(tempfile.TemporaryFile())
            export_network_filter(runtime_policy.fileno())
            sandbox = Sandbox(runtime, runtime_policy, toolchain_bindings=((binary, SANDBOX_BINARY),))
            sandbox.probe()
            if sandbox.run(".", [SANDBOX_BINARY, "sizes"], timeout=15).strip() != "32 32 5170":
                raise LabError("FAEST bridge binary disagrees with the selected parameter set")
            identity = {
                "profile": "FAEST-128f v3.0 NIST Round 3",
                "distribution": "NIST Round 3 submission", "distribution_sha256": candidate["sha256"],
                "distribution_url": candidate["url"], "implementation": role, "source_directory": candidate[role],
                "published_vector_sha256": digest(vector), "harness_sha256": digest(HARNESS),
                "binary_sha256": digest(binary), "compiler": compiler,
                "rng": "Linux getrandom with complete-read and fail-closed policy",
                "production_qualification": False,
            }
            if vectors is not None:
                identity["known_answers"] = vectors
            bridges[role] = DetachedSignatureBridge(
                sandbox, identity, program=(SANDBOX_BINARY,), key_sizes=(PUBLIC_KEY_BYTES, SECRET_KEY_BYTES),
                signature_size=SIGNATURE_BYTES, name="FAEST",
            )
        yield bridges


@contextmanager
def open_bridge(archive_path):
    """Yield the isolated NIST reference FAEST-128f detached bridge."""
    with _open_bridges(archive_path, ("reference",)) as bridges:
        yield bridges["reference"]


def _changed(value):
    return bytes((value[0] ^ 1,)) + value[1:]


def _cross_sign(signer, verifier, samples, direction):
    signatures = []
    timing = {"keygen": [], "sign": [], "verify": []}
    for number in range(samples):
        message = f"CRYPTOGENESIS/CONTINUUM/FAEST-128f/research/{direction}/{number}".encode("ascii")
        started = perf_counter_ns()
        public, secret = signer.keygen()
        keyed = perf_counter_ns()
        signature = signer.sign(secret, message)
        signed = perf_counter_ns()
        timing["keygen"].append(keyed - started)
        timing["sign"].append(signed - keyed)
        signatures.append((public, message, signature))
        del secret
    for index, (public, message, signature) in enumerate(signatures):
        start = perf_counter_ns()
        if not verifier.verify(public, message, signature):
            raise LabError(f"fresh FAEST interoperability failed in {direction}")
        timing["verify"].append(perf_counter_ns() - start)
        other_public = signatures[(index + 1) % samples][0]
        controls = (
            (other_public, message, signature),
            (public, _changed(message), signature),
            (public, message, _changed(signature)),
            (public, message, signature[:-1]),
        )
        if any(verifier.verify(*control) for control in controls):
            raise LabError(f"FAEST interoperability rejection control failed in {direction}")
    return {"valid_signatures": samples, "expected_rejections": samples * 4,
            "wall_clock_median_ns": {name: int(median(values)) for name, values in timing.items()}}


def qualify(archive_path, *, samples=3):
    if type(samples) is not int or not 2 <= samples <= 10:
        raise LabError("FAEST cross-signing requires between two and ten fresh keys per implementation")
    with _open_bridges(archive_path, ("reference", "optimized"), known_answers=True) as bridges:
        outcomes = {f"{source}-to-{target}": _cross_sign(bridges[source], bridges[target], samples,
                                                      f"{source}-to-{target}")
                    for source, target in (("reference", "optimized"), ("optimized", "reference"))}
        return {
            "schema": "cryptogenesis.faest-detached-qualification.v1",
            "platform": "Linux x86-64", "native_arm64": "not-tested",
            "raw_sizes": {"public_key": PUBLIC_KEY_BYTES, "secret_key": SECRET_KEY_BYTES, "signature": SIGNATURE_BYTES},
            "implementations": {role: bridge.identity for role, bridge in bridges.items()},
            "directions": outcomes,
            "controls": ["different fresh valid key", "changed message", "changed signature", "truncated signature"],
            "timing_scope": "wall clock including private operation transport and process startup",
            "provenance_scope": "separate implementation paths within the same NIST submission",
            "assumptions": ["AES-based one-way function and VOLE-in-the-head transcript",
                            "shared software, hash, entropy, host, and operator risks require separate assessment"],
            "production_qualification": False,
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--fetch", action="store_true", help="retrieve the pinned official archive into its named directory")
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.output.exists() or args.output.is_symlink():
            raise LabError("choose a new FAEST report output")
        if args.fetch:
            candidate = _candidate()
            if args.archive.name != candidate["archive"]:
                raise LabError("FAEST source download destination must be named faest.zip")
            args.archive.parent.mkdir(parents=True, exist_ok=True)
            _fetch_one(args.archive.parent, candidate)
        report = qualify(args.archive, samples=args.samples)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as destination:
            json.dump(report, destination, indent=2, sort_keys=True)
            destination.write("\n")
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        parser.exit(2, f"FAEST qualification stopped: {error}\n")
    print(args.output)


if __name__ == "__main__":
    main()
