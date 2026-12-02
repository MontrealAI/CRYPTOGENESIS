"""Qualify the pinned FAEST v3 reference and optimized builds on native Linux Arm64."""

import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import platform
import shutil
import subprocess
from tempfile import TemporaryDirectory, TemporaryFile

from cryptogenesis.sovereign_pq import DockerSandbox, LabError, Sandbox, digest, export_network_filter, extract_pinned_archive

from . import faest_bridge
from .detached_bridge import DetachedSignatureBridge
from .faest_arm64 import OPTIMIZED_SOURCE, _build_arm64, _verify_vectors
from .fetch_pq import _fetch_one


def _require_arm64():
    if platform.system() != "Linux" or platform.machine() != "aarch64":
        raise LabError("native FAEST qualification requires Linux Arm64")
    cpu = Path("/proc/cpuinfo").read_text(encoding="ascii").splitlines()
    features = set(next((line.partition(":")[2].split() for line in cpu if line.startswith("Features")), ()))
    if not {"asimd", "aes", "pmull"}.issubset(features):
        raise LabError("native optimized FAEST requires Arm NEON, AES and PMULL")


def _sandbox(resources, docker_image, prefix, *, bindings=()):
    workspace = Path(resources.enter_context(TemporaryDirectory(prefix=prefix))).resolve()
    if docker_image is not None:
        sandbox = DockerSandbox(workspace, docker_image, toolchain_bindings=bindings)
    else:
        policy = resources.enter_context(TemporaryFile())
        export_network_filter(policy.fileno())
        sandbox = Sandbox(workspace, policy, toolchain_bindings=bindings)
    sandbox.probe()
    if sandbox.run(".", ["uname", "-m"], timeout=15).strip() != "aarch64":
        raise LabError("FAEST sandbox architecture disagrees with the native Arm64 host")
    return sandbox


def qualify(archive, *, samples=3, docker_image=None, fetch=False):
    _require_arm64()
    if type(samples) is not int or not 2 <= samples <= 10:
        raise LabError("FAEST cross-signing requires between two and ten fresh keys per implementation")
    candidate = {**faest_bridge._candidate(), "optimized": OPTIMIZED_SOURCE}
    if fetch:
        if archive.name != candidate["archive"]:
            raise LabError("FAEST source download destination must be named faest.zip")
        archive.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        _fetch_one(archive.parent, candidate)
    with ExitStack() as resources:
        builder = _sandbox(resources, docker_image, "faest-native-arm64-build-")
        vector = extract_pinned_archive(archive, candidate, builder.workspace)
        shutil.copyfile(faest_bridge.HARNESS, builder.workspace / "faest_bridge.c")
        compilers = {name: builder.run(".", [name, "--version"], timeout=15).splitlines()[0]
                     for name in ("gcc", "g++")}
        variants = {}
        for name in ("reference", "optimized"):
            binary = _build_arm64(builder, candidate[name], name == "optimized")
            command = faest_bridge.SANDBOX_BINARY
            runtime = _sandbox(resources, docker_image, "faest-native-arm64-run-", bindings=((binary, command),))
            if runtime.run(".", [command, "sizes"], timeout=15).strip() != "32 32 5170":
                raise LabError("native Arm64 FAEST binary disagrees with the selected parameter set")
            variants[name] = DetachedSignatureBridge(
                runtime, {
                    "source_directory": candidate[name],
                    "binary_sha256": digest(binary),
                    "implementation": name,
                    "optimization": "-O1" if name == "optimized" else "-O3",
                }, program=(command,), key_sizes=(faest_bridge.PUBLIC_KEY_BYTES, faest_bridge.SECRET_KEY_BYTES),
                signature_size=faest_bridge.SIGNATURE_BYTES, name="FAEST Arm64",
            )
        return {
            "schema": "cryptogenesis.faest-native-arm64-qualification.v1",
            "parameter_set": candidate["parameter_set"],
            "submission": {"url": candidate["url"], "sha256": candidate["sha256"]},
            "harness_sha256": digest(faest_bridge.HARNESS),
            "platform": {"system": "Linux", "architecture": "aarch64", "target": "Armv8-A with crypto extensions"},
            "compilers": compilers,
            "sandbox": {
                "backend": "docker" if docker_image else "bubblewrap",
                "docker_image_id": docker_image,
                "network_probe_denied_inet_inet6_unix": True,
                "resource_bounded": True,
            },
            "implementations": {name: {**bridge.identity, "known_answers": _verify_vectors(bridge, vector)}
                                for name, bridge in variants.items()},
            "directions": {f"{origin}-to-{target}": faest_bridge._cross_sign(
                variants[origin], variants[target], samples, f"native-arm64-{origin}-to-{target}",
            ) for origin, target in (("reference", "optimized"), ("optimized", "reference"))},
            "key_scope": "fresh disposable keys only",
            "scope": "two variants of the same pinned submission executed directly on Linux Arm64",
            "production_qualification": False,
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--fetch", action="store_true", help="obtain the hash-pinned public submission")
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--docker-image", help="immutable local research-toolchain image ID (sha256:...)")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.output.exists() or args.output.is_symlink():
            raise LabError("choose a new native Arm64 evidence output")
        report = qualify(args.archive, samples=args.samples, docker_image=args.docker_image, fetch=args.fetch)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as destination:
            json.dump(report, destination, indent=2, sort_keys=True)
            destination.write("\n")
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"Native Arm64 FAEST qualification stopped: {exc}\n")
    print(args.output)


if __name__ == "__main__":
    main()
