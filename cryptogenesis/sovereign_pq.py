"""Reproduce NIST Round 3 signature tests in an offline research sandbox."""

from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import errno
from hashlib import file_digest
import json
from pathlib import Path, PurePosixPath
import platform
import resource
import shutil
import stat
from statistics import median
import subprocess
import tempfile
from zipfile import ZipFile

LAB = Path(__file__).resolve().parent.parent / "research" / "sovereign_pq"
MAX_ARCHIVE_BYTES = 100 * 1024 * 1024
MAX_EXTRACTED_BYTES = 100 * 1024 * 1024
BUILD_TIMEOUT = 180
BLOCKED_SYSCALLS = (
    "socket", "socketpair", "connect", "bind", "listen", "accept", "accept4",
    "io_uring_setup", "ptrace", "bpf",
)


class LabError(ValueError):
    """A pinned input, build, isolation check or evidence gate failed."""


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


def export_network_filter(fd):
    library = ctypes.util.find_library("seccomp")
    if library is None:
        raise LabError("sandbox requires libseccomp")
    seccomp = ctypes.CDLL(library)
    seccomp.seccomp_init.argtypes = [ctypes.c_uint32]
    seccomp.seccomp_init.restype = ctypes.c_void_p
    seccomp.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    seccomp.seccomp_syscall_resolve_name.restype = ctypes.c_int
    seccomp.seccomp_rule_add.argtypes = [
        ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint,
    ]
    seccomp.seccomp_export_bpf.argtypes = [ctypes.c_void_p, ctypes.c_int]
    seccomp.seccomp_release.argtypes = [ctypes.c_void_p]
    default_allow, reject = 0x7FFF0000, 0x00050000 | errno.EPERM
    policy = seccomp.seccomp_init(default_allow)
    if not policy:
        raise LabError("unable to initialize the network-denial policy")
    try:
        for name in BLOCKED_SYSCALLS:
            number = seccomp.seccomp_syscall_resolve_name(name.encode("ascii"))
            if number < 0 or seccomp.seccomp_rule_add(policy, reject, number, 0) != 0:
                raise LabError(f"could not block research sandbox syscall {name}")
        if seccomp.seccomp_export_bpf(policy, fd) != 0:
            raise LabError("unable to export the network-denial policy")
    finally:
        seccomp.seccomp_release(policy)


MAX_VIRTUAL_MEMORY = 2 * 1024**3
MAX_CHILD_FILE = 128 * 1024**2


def _limit_build_child():
    for kind, limit in ((resource.RLIMIT_AS, MAX_VIRTUAL_MEMORY),
                        (resource.RLIMIT_FSIZE, MAX_CHILD_FILE),
                        (resource.RLIMIT_CORE, 0)):
        _, hard = resource.getrlimit(kind)
        bound = limit if hard == resource.RLIM_INFINITY else min(limit, hard)
        resource.setrlimit(kind, (bound, bound))


class Sandbox:
    def __init__(self, workspace, policy):
        self.workspace = workspace
        self.policy = policy

    def run(self, relative_directory, arguments, *, timeout=BUILD_TIMEOUT):
        # Mount no home directory, repository, credentials, or ordinary /etc.
        command = [
            "bwrap", "--die-with-parent", "--new-session", "--unshare-user",
            "--unshare-pid", "--unshare-uts", "--unshare-ipc", "--cap-drop", "ALL", "--clearenv",
            "--ro-bind", "/usr", "/usr", "--ro-bind", "/lib", "/lib",
            "--ro-bind", "/lib64", "/lib64", "--symlink", "usr/bin", "/bin",
            "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
            "--bind", str(self.workspace), "/lab",
            "--setenv", "PATH", "/usr/bin:/bin", "--setenv", "LC_ALL", "C",
            "--setenv", "HOME", "/lab", "--setenv", "TMPDIR", "/tmp",
            "--setenv", "OPENSSL_CONF", "/dev/null",
            "--chdir", str(PurePosixPath("/lab") / relative_directory),
        ]
        self.policy.seek(0)
        command.extend(("--seccomp", str(self.policy.fileno()), "--", *arguments))
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            process = subprocess.run(
                command, pass_fds=(self.policy.fileno(),), cwd=self.workspace,
                stdin=subprocess.DEVNULL, stdout=out, stderr=err, timeout=timeout, check=False,
                preexec_fn=_limit_build_child,
            )
            if process.returncode != 0:
                err.seek(max(0, err.tell() - 2500))
                detail = err.read(2500).decode("utf-8", errors="replace").strip()
                raise LabError(f"{arguments[0]} exited {process.returncode}: {detail}")
            if out.tell() > 2 * 1024**2:
                raise LabError("sandbox response exceeds its output budget")
            out.seek(0)
            return out.read().decode("utf-8", errors="strict")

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


def qualify_candidate(sandbox, candidate, expected_kat, samples):
    builds = {}
    for role in ("reference", "optimized"):
        directory = candidate[role]
        build = faest_build if candidate["id"] == "faest" else sdith_build
        native_kat, generated = build(sandbox, directory, role)
        sandbox.run(directory, [native_kat])
        regenerated = sandbox.workspace / directory / generated
        records = sum(line.startswith(b"count = ") for line in regenerated.read_bytes().splitlines())
        actual = digest(regenerated)
        if records != 100 or actual != expected_kat:
            raise LabError(f"{role} output ({records} records, sha256 {actual}) disagrees with pinned vectors")
        builds[role] = {
            "kat_records": records, "kat_sha256": actual,
            **observations(sandbox.run(directory, ["./harness", str(samples), role]), samples),
        }
    for sender, receiver in (("reference", "optimized"), ("optimized", "reference")):
        origin = sandbox.workspace / candidate[sender]
        target = sandbox.workspace / candidate[receiver]
        for suffix in ("pk", "sm"):
            shutil.copyfile(origin / f"sample.{suffix}", target / f"peer.{suffix}")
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


def qualify(archives, *, samples=15):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise LabError("this qualification runner requires Linux x86-64")
    if type(samples) is not int or not 1 <= samples <= 100:
        raise LabError("samples must be between 1 and 100")
    for tool in ("bwrap", "make", "gcc", "g++", "ar"):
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
    with tempfile.NamedTemporaryFile(mode="w+b") as policy:
        export_network_filter(policy.fileno())
        for candidate in load_lock():
            with tempfile.TemporaryDirectory(prefix="sovereign-pq-") as temporary:
                workspace = Path(temporary)
                shutil.copyfile(LAB / "harness.c", workspace / "harness.c")
                sandbox = Sandbox(workspace, policy)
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
    args = argp.parse_args(argv)
    try:
        if args.output is not None and (args.output.exists() or args.output.is_symlink()):
            raise LabError("choose a new evidence output")
        report = qualify(args.archives, samples=args.samples)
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
