"""Reproduce NIST Round 3 signature tests in an offline research sandbox."""

from __future__ import annotations

import argparse
from contextlib import nullcontext
from hashlib import file_digest
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import stat
from statistics import median
import subprocess
import tempfile
from time import monotonic
from uuid import uuid4
from zipfile import ZipFile

from .sovereign_pq_process import (
    LabError, MAX_CHILD_FILE, MAX_VIRTUAL_MEMORY, export_network_filter, limit_build_child,
)

LAB = Path(__file__).resolve().parent.parent / "research" / "sovereign_pq"
MAX_ARCHIVE_BYTES = 100 * 1024 * 1024
MAX_EXTRACTED_BYTES = 100 * 1024 * 1024
BUILD_TIMEOUT = 180
DOCKER_MEMORY_BYTES = 2 * 1024**3
DOCKER_TMP_BYTES = 128 * 1024**2
DOCKER_CPUS = 2
DOCKER_PIDS = 128
DOCKER_CLEANUP_TIMEOUT = 15


def digest(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def load_lock():
    lock = json.loads((LAB / "sources.json").read_text(encoding="utf-8"))
    if lock["schema"] != "cryptogenesis.sovereign-pq-sources.v1":
        raise LabError("unsupported PQ source lock")
    return lock["candidates"]


def extract_pinned_archive(path, candidate, workspace):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_ARCHIVE_BYTES:
        raise LabError("provide a bounded, regular NIST submission ZIP")
    # Test and extract the exact same private copy.
    local = workspace / candidate["archive"]
    shutil.copyfile(path, local)
    if digest(local) != candidate["sha256"]:
        raise LabError(f"{candidate['id']} archive SHA-256 does not match the source lock")
    directories = tuple(PurePosixPath(candidate[role]) for role in ("reference", "optimized"))
    kat_path = PurePosixPath(candidate["kat"])
    bytes_written = 0
    paths = set()
    with ZipFile(local) as submission:
        for entry in submission.infolist():
            path_in_zip = PurePosixPath(entry.filename)
            if entry.is_dir() or (path_in_zip != kat_path and
                                  not any(path_in_zip.is_relative_to(base) for base in directories)):
                continue
            kind = stat.S_IFMT(entry.external_attr >> 16)
            if (path_in_zip.is_absolute() or ".." in path_in_zip.parts
                    or kind not in (0, stat.S_IFREG) or path_in_zip in paths):
                raise LabError("submission contains an invalid or duplicate selected file")
            bytes_written += entry.file_size
            if bytes_written > MAX_EXTRACTED_BYTES:
                raise LabError("selected submission material exceeds the extraction budget")
            paths.add(path_in_zip)
            destination = workspace.joinpath(*path_in_zip.parts)
            destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with submission.open(entry) as source, destination.open("xb") as output:
                shutil.copyfileobj(source, output)
    local.unlink()
    if kat_path not in paths or any(not any(path.is_relative_to(base) for path in paths)
                                    for base in directories):
        raise LabError("pinned archive is missing a required implementation or vector")
    kat = workspace / kat_path
    if digest(kat) != candidate["kat_sha256"]:
        raise LabError("published KAT bytes differ from the vector lock")
    return kat


def _capture(command, *, workspace, timeout, label, pass_fds=()):
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        process = subprocess.run(
            command, pass_fds=pass_fds, cwd=workspace,
            stdin=subprocess.DEVNULL, stdout=out, stderr=err, timeout=timeout, check=False,
            preexec_fn=limit_build_child,
        )
        if process.returncode != 0:
            err.seek(max(0, err.tell() - 2500))
            detail = err.read(2500).decode("utf-8", errors="replace").strip()
            raise LabError(f"{label} exited {process.returncode}: {detail}")
        if out.tell() > 2 * 1024**2:
            raise LabError("sandbox response exceeds its output budget")
        out.seek(0)
        return out.read().decode("utf-8", errors="strict")


class Sandbox:
    def __init__(self, workspace, policy, *, toolchain_bindings=(), read_only_workspace=False):
        self.workspace = workspace
        self.policy = policy
        self.toolchain_bindings = toolchain_bindings
        self.read_only_workspace = read_only_workspace

    def run(self, relative_directory, arguments, *, timeout=BUILD_TIMEOUT):
        # Mount no home directory, repository, credentials, or ordinary /etc.
        library64 = ("--ro-bind", "/lib64", "/lib64") if Path("/lib64").is_dir() else ()
        command = [
            "bwrap", "--die-with-parent", "--new-session", "--unshare-user",
            "--unshare-pid", "--unshare-uts", "--unshare-ipc", "--cap-drop", "ALL", "--clearenv",
            "--ro-bind", "/usr", "/usr", "--ro-bind", "/lib", "/lib",
            *library64, "--symlink", "usr/bin", "/bin",
            "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
            "--ro-bind" if self.read_only_workspace else "--bind", str(self.workspace), "/lab",
            "--setenv", "PATH", "/usr/bin:/bin", "--setenv", "LC_ALL", "C",
            "--setenv", "HOME", "/lab", "--setenv", "TMPDIR", "/tmp",
            "--setenv", "OPENSSL_CONF", "/dev/null",
            "--chdir", str(PurePosixPath("/lab") / relative_directory),
        ]
        for source, target in self.toolchain_bindings:
            command.extend(("--ro-bind", str(source), target))
        self.policy.seek(0)
        command.extend(("--seccomp", str(self.policy.fileno()), "--", *arguments))
        return _capture(command, workspace=self.workspace, timeout=timeout, label=arguments[0],
                        pass_fds=(self.policy.fileno(),))

    def probe(self):
        probe = (
            "import os,socket,errno\n"
            "assert not os.path.exists('/workspace') and os.environ['HOME']=='/lab'\n"
            "for kind in (socket.AF_INET, socket.AF_INET6, socket.AF_UNIX):\n"
            " try:\n"
            "  socket.socket(kind, socket.SOCK_STREAM)\n"
            " except OSError as error:\n"
            "  assert error.errno == errno.EPERM\n"
            " else:\n"
            "  raise RuntimeError('sandbox unexpectedly permits a socket')\n"
        )
        self.run(".", ["python3", "-c", probe], timeout=15)


def _validate_docker_image(image):
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
        raise LabError("use an immutable local Docker image ID from docker build --iidfile")


class DockerSandbox(Sandbox):
    def __init__(self, workspace, image, *, toolchain_bindings=()):
        _validate_docker_image(image)
        self.uid, self.gid = os.getuid(), os.getgid()
        if not self.uid or not self.gid:
            raise LabError("run the Docker research lab as an ordinary nonroot user")
        self.workspace = workspace
        self.image = image
        self.toolchain_bindings = toolchain_bindings

    def run(self, relative_directory, arguments, *, timeout=BUILD_TIMEOUT):
        name = f"sovereign-pq-{uuid4().hex}"
        mounts = [argument for source, target in self.toolchain_bindings for argument in (
            "--mount", f"type=bind,src={source},dst={target},readonly,bind-propagation=rprivate",
        )]
        command = [
            "docker", "create", "--name", name, "--pull=never", "--network=none", "--ipc=none",
            "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--log-driver=none", f"--memory={DOCKER_MEMORY_BYTES}",
            f"--memory-swap={DOCKER_MEMORY_BYTES}", f"--cpus={DOCKER_CPUS}",
            f"--pids-limit={DOCKER_PIDS}", f"--tmpfs=/tmp:rw,noexec,nosuid,nodev,mode=1777,size={DOCKER_TMP_BYTES}",
            f"--user={self.uid}:{self.gid}",
            "--mount", f"type=bind,src={self.workspace},dst=/lab,bind-propagation=rprivate",
            *mounts,
            "--workdir", str(PurePosixPath("/lab") / relative_directory),
            "--entrypoint=/usr/local/bin/python3", self.image, "-I", "/opt/sovereign-pq/entry.py", *arguments,
        ]
        deadline = monotonic() + timeout
        try:
            _capture(command, workspace=self.workspace, timeout=timeout, label="docker create")
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(arguments, timeout)
            return _capture(["docker", "start", "--attach", name], workspace=self.workspace,
                            timeout=remaining, label=arguments[0])
        finally:
            # The attached client can exit before its workload. Remove the named container even on timeout.
            try:
                _capture(["docker", "rm", "--force", name], workspace=self.workspace,
                         timeout=DOCKER_CLEANUP_TIMEOUT, label="docker rm")
            except LabError as exc:
                if "No such container" not in str(exc):
                    raise

    def probe(self):
        super().probe()
        # The shared socket probe must succeed before any public candidate source is extracted.
        checks = (
            "import os\n"
            "assert os.getuid() != 0 and os.getgid() != 0\n"
            "assert not os.path.exists('/var/run/docker.sock')\n"
            "assert os.statvfs('/').f_flag & os.ST_RDONLY\n"
            "assert not os.statvfs('/lab').f_flag & os.ST_RDONLY\n"
            "with open('/proc/self/status', encoding='ascii') as status:\n"
            " fields = dict(line.partition(':')[::2] for line in status)\n"
            "assert int(fields['CapEff'], 16) == 0\n"
            "assert int(fields['NoNewPrivs']) == 1 and int(fields['Seccomp']) == 2\n"
            # Linux reports the number of installed filters separately from their operating mode.
            "assert int(fields['Seccomp_filters']) >= 2\n"
        )
        self.run(".", ["python3", "-c", checks], timeout=15)


def faest_build(sandbox, directory, role):
    sandbox.run(directory, ["make", "--silent", "-j1",
                            "CC=gcc", "CXX=g++", "NIST-KATs/PQCgenKAT_sign"])
    harness = ["gcc", "-std=gnu11", "-O3", "-I.", "-INIST-KATs",
               "-c", "/lab/harness.c", "-o", "harness.o"]
    sandbox.run(directory, harness)
    rng = "NIST-KATs/rng.c.o" if role == "reference" else "NIST-KATs/rng.o"
    if role == "reference":
        random = ["-DHAVE_RANDOMBYTES", "randomness.c"]
    else:
        random = ["randomness_randombytes.o"]
    sandbox.run(directory, ["gcc", "-flto=auto", "harness.o", rng, "libfaest.a",
                            *random, "-lcrypto", "-o", "harness"])
    kat = "PQCsignKAT_faest_128f.rsp" if role == "reference" else "PQCsignKAT_32.rsp"
    return "./NIST-KATs/PQCgenKAT_sign", kat


def sdith_build(sandbox, directory, role):
    source = sandbox.workspace / directory
    core = sorted(str(path.relative_to(source)) for path in (source / "src").glob("*.c"))
    aes = ["lib/aes/" + name for name in (
        "rijndael256.c", "aes_ansi_littleendian_ref.c", "aes128_ctrle_special_ref.c",
        "rijndael256_ctrle_special_ref.c",
    )]
    keccak = sorted(str(path.relative_to(source)) for path in (source / "lib" / "sha3").glob("*.c"))
    if role == "reference":
        flags = ["-DONLY_REF_IMPLEMENTATION"]
        keccak_dir = "lib/sha3/opt64"
        algorithms = [f"{keccak_dir}/KeccakP-1600-{name}.c"
                      for name in ("opt64", "times4-on1")]
    else:
        flags = ["-maes", "-mavx2", "-mpclmul"]
        keccak_dir = "lib/sha3/avx2"
        algorithms = [f"{keccak_dir}/KeccakP-1600-AVX2.s",
                      f"{keccak_dir}/KeccakP-1600-times4-SIMD256.c"]
        aes.extend("lib/aes/" + name for name in (
            "rijndael256_avx.c", "aes128_ctrle_special_avx2.c", "rijndael256_ctrle_special_avx2.c",
        ))
    includes = ["-I" + name for name in ("src", "generator", "lib/aes", "lib/sha3", keccak_dir)]
    source_files = [*core, *aes, *keccak, *algorithms, "generator/rng.c", "generator/sign.c"]
    common = ["gcc", "-std=gnu11", "-O3", "-DNDEBUG", *flags, *includes, *source_files]
    sandbox.run(directory, [*common, "generator/PQCgenKAT_sign.c", "-lcrypto", "-lm",
                            "-o", "PQCgenKAT"])
    sandbox.run(directory, [*common, "/lab/harness.c", "-lcrypto", "-lm", "-o", "harness"])
    return "./PQCgenKAT", "PQCsignKAT_147.rsp"


def observations(output, samples):
    rows = [tuple(map(int, line.split())) for line in output.splitlines()]
    if len(rows) != samples + 1 or any(len(row) != 3 or min(row) <= 0 for row in rows):
        raise LabError("native qualification did not return the expected measurements")
    public_key, signature, transcript = rows[0]
    times = rows[1:]
    return {
        "public_key_bytes": public_key, "signature_bytes": signature, "transcript_bytes": transcript,
        "samples_ns": [{"keygen": keygen, "sign": sign, "verify": verify}
                       for keygen, sign, verify in times],
        "median_ns": {name: int(median(row[index] for row in times))
                      for index, name in enumerate(("keygen", "sign", "verify"))},
    }


def lab_output(workspace, relative_path):
    # The sandbox has exited before the host reads an output. Reject redirected paths
    # and special files, including any symlink in the artifact's parents.
    path = workspace / relative_path
    if path.resolve(strict=True) != path:
        raise LabError("sandbox output path was redirected")
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_CHILD_FILE:
        raise LabError("sandbox output must be a bounded regular file")
    return path


def elf64_machine(path):
    """Read the machine field of a little-endian ELF64 executable."""
    with path.open("rb") as executable:
        header = executable.read(20)
    if len(header) != 20 or header[:6] != b"\x7fELF\x02\x01":
        raise LabError("reserve executable must be a little-endian ELF64 file")
    return int.from_bytes(header[18:20], "little")


def qualify_candidate(sandbox, candidate, expected_kat, samples):
    builds = {}
    for role in ("reference", "optimized"):
        directory = candidate[role]
        build = faest_build if candidate["id"] == "faest" else sdith_build
        native_kat, generated = build(sandbox, directory, role)
        sandbox.run(directory, [native_kat])
        regenerated = lab_output(sandbox.workspace, Path(directory) / generated)
        with regenerated.open("rb") as vectors:
            records = sum(line.startswith(b"count = ") for line in vectors)
        actual = digest(regenerated)
        if records != 100 or actual != expected_kat:
            raise LabError(f"{role} output ({records} records, sha256 {actual}) disagrees with pinned vectors")
        builds[role] = {
            "kat_records": records, "kat_sha256": actual,
            **observations(sandbox.run(directory, ["./harness", str(samples), role]), samples),
        }
    for sender, receiver in (("reference", "optimized"), ("optimized", "reference")):
        target = sandbox.workspace / candidate[receiver]
        if target.resolve(strict=True) != target:
            raise LabError("sandbox receiver directory was redirected")
        for suffix in ("pk", "sm"):
            origin = lab_output(sandbox.workspace, Path(candidate[sender]) / f"sample.{suffix}")
            with origin.open("rb") as source, (target / f"peer.{suffix}").open("xb") as output:
                shutil.copyfileobj(source, output)
        sandbox.run(candidate[receiver], ["./harness", "cross-verify"])
    return {
        "id": candidate["id"], "parameter_set": candidate["parameter_set"], "submission": candidate["url"],
        "archive_sha256": candidate["sha256"], "source_packaging": "NIST Round 3 submission",
        "verdict": "reproduced-research-only", "implementations": builds,
        "defensive_checks": {
            "reference_signature_verified_by_optimized": True,
            "optimized_signature_verified_by_reference": True,
            "synthetic_signature_wrong_key_rejected_by_both": True,
            "synthetic_signature_changed_message_rejected_by_both": True,
            "synthetic_signature_changed_signature_rejected_by_both": True,
        },
    }


def qualify(archives, *, samples=15, docker_image=None):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise LabError("this qualification runner requires Linux x86-64")
    if type(samples) is not int or not 1 <= samples <= 100:
        raise LabError("samples must be between 1 and 100")
    if docker_image is not None:
        _validate_docker_image(docker_image)
    tools = ("docker",) if docker_image is not None else ("bwrap", "make", "gcc", "g++", "ar")
    for tool in tools:
        if not shutil.which(tool):
            raise LabError(f"research sandbox tool unavailable: {tool}")
    cpuinfo = Path("/proc/cpuinfo").read_text(encoding="ascii").splitlines()
    features = set(next((line.split(":", 1)[1].split() for line in cpuinfo if line.startswith("flags")), ()))
    if not {"avx2", "aes", "pclmulqdq", "bmi2"}.issubset(features):
        raise LabError("optimized cross-check requires AVX2, AES, PCLMULQDQ and BMI2")
    report = {
        "schema": "cryptogenesis.sovereign-pq-evidence.v1",
        "scope": "disposable synthetic transcripts and public NIST submission vectors",
        "isolation": "bubblewrap private mount, user and PID namespaces; seccomp-denied sockets",
        "resource_limits": {"per_process_address_bytes": MAX_VIRTUAL_MEMORY, "per_file_bytes": MAX_CHILD_FILE,
                            "command_timeout_seconds": BUILD_TIMEOUT, "core_file_bytes": 0},
        "platform": platform.platform(),
        "cpu": next((line.split(":", 1)[1].strip() for line in cpuinfo if line.startswith("model name")), "unknown"),
        "candidate_selection": ["FAEST-128f", "SDitH-CAT1-SHORT"],
        "live_registry_enabled": False,
        "qualified_for_production": False,
        "samples_per_build": samples,
        "results": [],
    }
    if docker_image is not None:
        report["isolation"] = "restricted Docker namespaces; additive seccomp-denied sockets"
        report["docker_image_id"] = docker_image
        report["resource_limits"].update({
            "container_memory_bytes": DOCKER_MEMORY_BYTES, "container_swap_bytes": 0,
            "container_cpus": DOCKER_CPUS, "container_pids": DOCKER_PIDS,
            "container_tmpfs_bytes": DOCKER_TMP_BYTES, "container_cleanup_timeout_seconds": DOCKER_CLEANUP_TIMEOUT,
        })
    policy_file = nullcontext() if docker_image is not None else tempfile.NamedTemporaryFile(mode="w+b")
    with policy_file as policy:
        if policy is not None:
            export_network_filter(policy.fileno())
        for candidate in load_lock():
            temp_root = "/tmp" if docker_image is not None else None
            with tempfile.TemporaryDirectory(prefix="sovereign-pq-", dir=temp_root) as temporary:
                workspace = Path(temporary).resolve()
                shutil.copyfile(LAB / "harness.c", workspace / "harness.c")
                if docker_image is None:
                    sandbox = Sandbox(workspace, policy)
                else:
                    sandbox = DockerSandbox(workspace, docker_image)
                sandbox.probe()
                report["compiler"] = sandbox.run(".", ["gcc", "--version"], timeout=15).splitlines()[0]
                report["openssl"] = sandbox.run(".", ["openssl", "version"], timeout=15).strip()
                try:
                    extract_pinned_archive(archives / candidate["archive"], candidate, workspace)
                    observed = qualify_candidate(sandbox, candidate, candidate["kat_sha256"], samples)
                except (LabError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
                    failed = {"id": candidate["id"], "parameter_set": candidate["parameter_set"],
                              "verdict": "not-reproduced", "reason": str(exc)}
                    report["results"].append(failed)
                else:
                    report["results"].append(observed)
    return report


def main(argv=None):
    argp = argparse.ArgumentParser(description=__doc__)
    argp.add_argument("--archives", required=True, type=Path, help="directory of exact submission ZIPs")
    argp.add_argument("--samples", type=int, default=15)
    argp.add_argument("--output", type=Path, help="new JSON evidence file")
    argp.add_argument("--docker-image", help="immutable local research-toolchain image ID (sha256:...)")
    args = argp.parse_args(argv)
    try:
        if args.output is not None and (args.output.exists() or args.output.is_symlink()):
            raise LabError("choose a new evidence output")
        report = qualify(args.archives, samples=args.samples, docker_image=args.docker_image)
        rendered = json.dumps(report, indent=2) + "\n"
        if args.output is None:
            print(rendered, end="")
        else:
            with args.output.open("x", encoding="utf-8") as result:
                result.write(rendered)
            print(f"Public evidence: {args.output}")
        return 0 if all(item["verdict"] == "reproduced-research-only" for item in report["results"]) else 1
    except (LabError, OSError, subprocess.TimeoutExpired) as exc:
        argp.exit(2, f"PQ research qualification: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
