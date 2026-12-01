"""Audit and use public-only reference builds of the pinned research reserves."""

import argparse
from contextlib import ExitStack, contextmanager
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory, TemporaryFile

from cryptogenesis.sovereign_pq import (
    LabError, Sandbox, digest, elf64_machine, export_network_filter, extract_pinned_archive, lab_output,
)

from . import faest_bridge, sqisign, sqisign_bridge
from .detached_bridge import DetachedSignatureVerifier
from .unified_campaign import verify_campaign
from .unified_network import CachedCrypto


HARNESS = Path(__file__).with_name("reserve_verify.c")
SANDBOX_BINARY = "/reserve-public-verifier"
FAEST_FLAGS = "-std=gnu11 -O3 -ffunction-sections -fdata-sections"
DISALLOWED_SYMBOL = re.compile(
    r"(?:^|_)(?:keypair|keygen|randombytes(?:_[\w]+)?|rand_bytes|getrandom|"
    r"getentropy|RAND_bytes|RAND_priv_bytes|private_key|sign(?:_signature|_with_randomness)?)(?:\.|$)"
)
RUNTIME_PROBE = """
import errno, os, subprocess, sys
binary = sys.argv[1]
for command in ('keygen', 'sign'):
    reply = subprocess.run([binary, command], capture_output=True, timeout=5)
    if reply.returncode != 2 or reply.stdout or reply.stderr:
        raise ValueError('public verifier did not reject ' + command)
try:
    with open('qualification-write-probe', 'x'):
        pass
except OSError as error:
    if error.errno != errno.EROFS:
        raise
else:
    raise ValueError('public request workspace is writable')
if os.listdir('.'):
    raise ValueError('public verifier produced an unexpected file')
"""


def _inspect(builder, binary, architecture, verification_entry):
    if elf64_machine(binary) != sqisign.ELF_MACHINES[architecture]:
        raise LabError("public verifier ELF architecture does not match the host")
    path = str(Path("/lab") / binary.relative_to(builder.workspace))
    listing = builder.run(".", ["nm", "-a", "-P", path], timeout=15)
    symbols = {}
    for line in listing.splitlines():
        name, kind, *_ = line.split()
        symbols[name.split("@", 1)[0]] = kind
    forbidden = sorted(name for name in symbols if DISALLOWED_SYMBOL.search(name))
    if symbols.get(verification_entry) not in ("T", "t"):
        raise LabError(f"public verifier lacks its pinned verification symbol {verification_entry}")
    if forbidden:
        raise LabError("public verifier retains a signing or entropy symbol: " + ", ".join(forbidden))
    dynamic = builder.run(".", ["readelf", "-d", "--wide", path], timeout=15)
    libraries = sorted(re.findall(r"\(NEEDED\).*\[([^\]]+)\]", dynamic))
    if libraries != ["libc.so.6"] or re.search(r"\((?:RUNPATH|RPATH)\)", dynamic):
        raise LabError("public verifier has an unexpected dynamic dependency or search path")
    return {"elf_machine": elf64_machine(binary), "verification_entry": verification_entry,
            "inspected_symbols": len(symbols), "signing_and_entropy_symbol_matches": forbidden,
            "dynamic_libraries": libraries}


def _build_sqisign(builder, archive, cmake_root):
    candidate = sqisign.identify_archive(archive, "broadwell")
    # This build uses only portable reference sources in either supported architecture.
    candidate = {**candidate, "optimized": candidate["reference"]}
    vector = extract_pinned_archive(archive, candidate, builder.workspace)
    reference = builder.workspace / candidate["reference"]
    if digest(reference / "LICENSE") != sqisign.LICENSE_SHA256:
        raise LabError("SQIsign public verifier license does not match the pinned submission")
    sqisign._check_build_tree(reference)
    shutil.copyfile(HARNESS, builder.workspace / "sqisign_harness.c")
    cmake = sqisign._cmake(builder.workspace, cmake_root)
    directory = sqisign._build(builder, cmake, candidate["reference"], "verify", "ref", 64, signing=False)
    binary = lab_output(builder.workspace, Path(directory) / "build" / "qualification_harness")
    return binary, {"profile": "SQIsign 3.0 p324_3 portable-64", "archive_sha256": candidate["sha256"],
                    "build_tree_sha256": sqisign.BUILD_TREE_SHA256, "published_vector_sha256": digest(vector),
                    "signing_build_option": "ENABLE_SIGN=OFF"}


def _build_faest(builder, archive):
    candidate = faest_bridge._candidate()
    directory = candidate["reference"]
    vector = extract_pinned_archive(archive, {**candidate, "optimized": directory}, builder.workspace)
    shutil.copyfile(HARNESS, builder.workspace / "reserve_verify.c")
    # The FAEST AES and vector translation units have overlapping compiler memory peaks.
    # Serialize this public build so restarting an observer competes less with live peers.
    builder.run(directory, ["make", "--silent", "-j1", "CC=gcc", f"CFLAGS={FAEST_FLAGS}",
                            "CPPFLAGS=-I. -Isha3 -DNDEBUG -DFAEST_EXPORT=", "libfaest.a"])
    builder.run(directory, ["gcc", *FAEST_FLAGS.split(), "-I.", "/lab/reserve_verify.c", "libfaest.a",
                            "-Wl,--gc-sections", "-o", "reserve_verify"])
    binary = lab_output(builder.workspace, Path(directory) / "reserve_verify")
    return binary, {"profile": "FAEST-128f v3.0", "archive_sha256": candidate["sha256"],
                    "published_vector_sha256": digest(vector), "hash_implementation": "bundled Keccak",
                    "signing_build_option": "garbage-collect unused function and data sections"}


@contextmanager
def open_verifiers(sqisign_archive, faest_archive, *, cmake_root=None):
    architecture = platform.machine()
    if platform.system() != "Linux" or architecture not in sqisign.ELF_MACHINES:
        raise LabError("public reserve verifier requires Linux x86-64 or Arm64")
    builds = (
        ("SQIsign", sqisign_bridge, f"sqisign_{sqisign.TARGET}_ref_crypto_sign_verify", _build_sqisign,
         (sqisign_archive, cmake_root)),
        ("FAEST", faest_bridge, "faest_128f_verify", _build_faest, (faest_archive,)),
    )
    with ExitStack() as resources:
        verifiers = []
        for name, parameters, entry, build, arguments in builds:
            root = Path(resources.enter_context(TemporaryDirectory(prefix="public-reserve-build-"))).resolve()
            runtime = Path(resources.enter_context(TemporaryDirectory(prefix="public-reserve-run-"))).resolve()
            policy = resources.enter_context(TemporaryFile())
            export_network_filter(policy.fileno())
            builder = Sandbox(root, policy)
            builder.probe()
            binary, identity = build(builder, *arguments)
            identity.update({
                "compiler": builder.run(".", ["gcc", "--version"], timeout=15).splitlines()[0],
                "binary_sha256": digest(binary), "harness_sha256": digest(HARNESS),
                "build_inspection": _inspect(builder, binary, architecture, entry),
                "system": "Linux", "architecture": architecture, "production_qualification": False,
            })
            sandbox = Sandbox(runtime, policy, toolchain_bindings=((binary, SANDBOX_BINARY),), read_only_workspace=True)
            sandbox.probe()
            sizes = sandbox.run(".", [SANDBOX_BINARY, "sizes"], timeout=15).strip()
            if sizes != f"{parameters.PUBLIC_KEY_BYTES} {parameters.SIGNATURE_BYTES}":
                raise LabError("public verifier binary disagrees with the selected parameter set")
            sandbox.run(".", ["python3", "-I", "-c", RUNTIME_PROBE, SANDBOX_BINARY], timeout=15)
            identity["runtime_checks"] = {"keygen_rejected": True, "sign_rejected": True,
                                          "read_only_request_directory": True, "socket_probe_passed": True}
            verifiers.append(DetachedSignatureVerifier(sandbox, identity, program=(SANDBOX_BINARY,),
                                                       public_size=parameters.PUBLIC_KEY_BYTES,
                                                       signature_size=parameters.SIGNATURE_BYTES, name=name))
        yield tuple(verifiers)


class _ReplayCrypto(CachedCrypto):
    def generate(self, algorithm):
        raise LabError("public archive replay cannot generate signing keys")

    def sign(self, key, message):
        raise LabError("public archive replay cannot sign")


def qualify(sqisign_archive, faest_archive, campaigns, *, cmake_root=None):
    if not 1 <= len(campaigns) <= 4:
        raise LabError("choose one to four public campaigns")
    with open_verifiers(sqisign_archive, faest_archive, cmake_root=cmake_root) as (sqisign_verifier, faest_verifier):
        crypto = _ReplayCrypto(sqisign_verifier, faest_verifier)
        records = []
        for directory, chain_id, tip in campaigns:
            result = verify_campaign(directory, crypto, chain_id, tip)
            record_fields = ("chain_id", "tip", "height", "validators", "quorum", "balances", "retirements", "receipt")
            records.append({**{field: result[field] for field in record_fields},
                            "ledger_sha256": digest(directory / "ledger.jsonl")})
        return {
            "schema": "cryptogenesis.reserve-public-verifier.v1", "replay_cases": records,
            "providers": {"sqisign": sqisign_verifier.identity, "faest": faest_verifier.identity,
                          "incumbents": crypto.standard.version},
            "scope": "public archive verification and inspected trust boundaries of pinned reference binaries",
            "production_qualification": False,
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sqisign-archive", required=True, type=Path)
    parser.add_argument("--faest-archive", required=True, type=Path)
    parser.add_argument("--cmake-root", type=Path)
    parser.add_argument("--campaign", required=True, action="append", nargs=3, metavar=("DIRECTORY", "CHAIN_ID", "TIP"))
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        if args.output.exists() or args.output.is_symlink():
            raise LabError("choose a new evidence output")
        campaigns = [(Path(directory), chain_id, tip) for directory, chain_id, tip in args.campaign]
        report = qualify(args.sqisign_archive, args.faest_archive, campaigns, cmake_root=args.cmake_root)
        args.output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2, sort_keys=True)
            output.write("\n")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"public reserve verification stopped: {exc}\n")
    print(args.output)


if __name__ == "__main__":
    main()
