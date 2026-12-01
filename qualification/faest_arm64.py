"""Execute the FAEST reference and optimized implementations on emulated AArch64."""

import argparse
from contextlib import ExitStack, contextmanager
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from cryptogenesis.sovereign_pq import (
    LabError, Sandbox, digest, elf64_machine, export_network_filter, extract_pinned_archive, lab_output,
)

from . import faest_bridge
from .detached_bridge import DetachedSignatureBridge


TOOLCHAIN_PATH = "/arm-toolchain"
EMULATOR_PATH = "/arm-emulator"
ELF_AARCH64 = 183
BRIDGE = faest_bridge.SANDBOX_BINARY
OPTIMIZED_SOURCE = "nist_submission_round3/Additional_Implementations/aarch64/faest_128f"
OPTIMIZED_BUILD_SECONDS = 360


def _build_arm64(builder, source_directory, optimized, *, env=(), gcc="gcc", gxx="g++", linker_flags=()):
    arch = "-march=armv8-a+crypto"
    if optimized:
        # Retain the submitted Arm code within the bounded build budget.
        builder.run(source_directory, [
            *env, "make", "--silent", "-j2", f"CC={gcc}", f"CFLAGS=-O1 -std=gnu11 {arch}",
            f"CXX={gxx}", f"CXXFLAGS=-O1 -std=c++23 {arch}",
            "CPPFLAGS=-I. -Isha3 -D_GNU_SOURCE -DNDEBUG", "libfaest.a",
        ], timeout=OPTIMIZED_BUILD_SECONDS)
        builder.run(source_directory, [
            *env, gcc, "-std=gnu11", "-O1", arch, "-I.", "-c", "/lab/faest_bridge.c", "-o", "bridge.o",
        ])
        builder.run(source_directory, [
            *env, gxx, *linker_flags, "-static", "bridge.o", "libfaest.a", "-o", "faest_bridge",
        ])
    else:
        builder.run(source_directory, [
            *env, "make", "--silent", "-j2", f"CC={gcc}", f"CFLAGS=-O3 -std=gnu11 {arch}",
            "CPPFLAGS=-I. -Isha3 -D_GNU_SOURCE -DNDEBUG", "libfaest.a",
        ])
        builder.run(source_directory, [
            *env, gcc, "-std=gnu11", "-O3", "-static", arch, "-I.", "/lab/faest_bridge.c",
            "libfaest.a", "-o", "faest_bridge",
        ])
    binary = lab_output(builder.workspace, Path(source_directory) / "faest_bridge")
    if elf64_machine(binary) != ELF_AARCH64:
        raise LabError("FAEST Arm64 binary has an unexpected ELF machine")
    return binary


@contextmanager
def _arm_bridge(archive, toolchain, emulator, implementation="reference"):
    candidate = faest_bridge._candidate()
    optimized = implementation == "optimized"
    source_directory = OPTIMIZED_SOURCE if optimized else candidate["reference"]
    root = toolchain.resolve(strict=True)
    subtrees = ("usr/bin", "usr/lib", "usr/libexec", "usr/aarch64-linux-gnu")
    mounts = tuple((root / path, f"{TOOLCHAIN_PATH}/{path}") for path in subtrees)
    gcc = f"{TOOLCHAIN_PATH}/usr/bin/aarch64-linux-gnu-gcc-14"
    gxx = f"{TOOLCHAIN_PATH}/usr/bin/aarch64-linux-gnu-g++-14"
    path = f"{TOOLCHAIN_PATH}/usr/bin:/usr/bin:/bin"
    loader = f"{TOOLCHAIN_PATH}/usr/lib/x86_64-linux-gnu"
    env = ["/usr/bin/env", f"PATH={path}", f"LD_LIBRARY_PATH={loader}"]
    with ExitStack() as resources:
        build = Path(resources.enter_context(tempfile.TemporaryDirectory(prefix="faest-arm64-build-"))).resolve()
        policy = resources.enter_context(tempfile.TemporaryFile())
        export_network_filter(policy.fileno())
        builder = Sandbox(build, policy, toolchain_bindings=mounts)
        builder.probe()
        compiler = builder.run(".", [*env, gcc, "--version"], timeout=15).splitlines()[0]
        vector = extract_pinned_archive(archive, {**candidate, "optimized": source_directory}, build)
        shutil.copyfile(faest_bridge.HARNESS, build / "faest_bridge.c")
        binary = _build_arm64(builder, source_directory, optimized, env=env, gcc=gcc, gxx=gxx,
                              linker_flags=(f"--sysroot={TOOLCHAIN_PATH}",))

        runtime = Path(resources.enter_context(tempfile.TemporaryDirectory(prefix="faest-arm64-run-"))).resolve()
        runtime_policy = resources.enter_context(tempfile.TemporaryFile())
        export_network_filter(runtime_policy.fileno())
        sandbox = Sandbox(runtime, runtime_policy, toolchain_bindings=(
            (binary, BRIDGE), (emulator.resolve(strict=True), EMULATOR_PATH),
        ))
        sandbox.probe()
        program = [EMULATOR_PATH, "-cpu", "max", BRIDGE]
        if sandbox.run(".", [*program, "sizes"], timeout=15).strip() != "32 32 5170":
            raise LabError("emulated FAEST binary disagrees with the selected parameter set")
        identity = {
            "profile": candidate["parameter_set"], "submission_sha256": candidate["sha256"],
            "source_directory": source_directory, "compiler": compiler,
            "target": "AArch64 Linux static, Armv8-A with crypto extensions",
            "binary_sha256": digest(binary), "harness_sha256": digest(faest_bridge.HARNESS),
            "emulator_version": sandbox.run(".", [EMULATOR_PATH, "--version"], timeout=15).splitlines()[0],
            "emulator_sha256": digest(emulator), "production_qualification": False,
        }
        if optimized:
            identity.update({"implementation": "optimized", "optimization": "-O1"})
        bridge = DetachedSignatureBridge(sandbox, identity, program=program, key_sizes=(32, 32),
                                         signature_size=faest_bridge.SIGNATURE_BYTES, name="FAEST Arm64")
        yield bridge, vector


def _verify_vectors(bridge, path):
    count = 0
    for section in path.read_text(encoding="ascii").strip().split("\n\n")[1:]:
        fields = dict(line.split(" = ", 1) for line in section.splitlines())
        size = int(fields["mlen"])
        message = bytes.fromhex(fields["msg"])
        signed_message = bytes.fromhex(fields["sm"])
        if (int(fields["count"]) != count or size != len(message) or signed_message[:size] != message
                or len(signed_message) != int(fields["smlen"])):
            raise LabError("published FAEST transcript fields disagree")
        if not bridge.verify(bytes.fromhex(fields["pk"]), message, signed_message[size:]):
            raise LabError("FAEST verifier rejected a published signature")
        count += 1
    if count != 100:
        raise LabError("unexpected number of pinned FAEST records")
    return {"published_signatures_verified": count, "source_sha256": digest(path)}


def qualify(archive, toolchain, emulator, *, samples=3, implementation="reference"):
    if type(samples) is not int or not 2 <= samples <= 10:
        raise LabError("FAEST cross-signing requires between two and ten fresh keys per implementation")
    if implementation not in ("reference", "optimized"):
        raise LabError("choose a submitted reference or optimized Arm64 implementation")
    with (faest_bridge.open_bridge(archive) as native,
          _arm_bridge(archive, toolchain, emulator, implementation) as (arm, vector)):
        arm_name = f"{implementation}-arm64-emulated"
        return {
            "schema": "cryptogenesis.faest-arm64-qualification.v1",
            "scope": "bidirectional detached signatures, one x86-64 host with Arm64 emulation",
            "implementations": {"reference-x86-64": native.identity, arm_name: arm.identity},
            "directions": {
                "x86-64-to-arm64": faest_bridge._cross_sign(native, arm, samples, "x86-64-to-arm64"),
                "arm64-to-x86-64": faest_bridge._cross_sign(arm, native, samples, "arm64-to-x86-64"),
            },
            "known_answers": _verify_vectors(arm, vector),
            "native_arm64": False, "production_qualification": False,
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--arm-toolchain", type=Path, required=True, help="extracted Debian GCC 14 cross-toolchain root")
    parser.add_argument("--arm-emulator", type=Path, required=True, help="trusted qemu-aarch64 executable")
    parser.add_argument("--implementation", choices=("reference", "optimized"), default="reference")
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.output.exists() or args.output.is_symlink():
            raise LabError("choose a new Arm64 FAEST report output")
        report = qualify(args.archive, args.arm_toolchain, args.arm_emulator, samples=args.samples,
                         implementation=args.implementation)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as destination:
            json.dump(report, destination, indent=2, sort_keys=True)
            destination.write("\n")
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        parser.exit(2, f"Arm64 FAEST qualification stopped: {error}\n")
    print(args.output)


if __name__ == "__main__":
    main()
