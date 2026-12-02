"""Replay the local arithmetic scope certificate in Lean and nanoda."""

from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import subprocess
from tempfile import TemporaryDirectory, TemporaryFile

from cryptogenesis.sovereign_pq import LabError, export_network_filter
from qualification.frontier_math_scope import (
    LINUX_X86_64_BINARY_SHA256,
    PROOF_SOURCE,
    PROOF_THEOREMS,
    UPSTREAM,
    audit_inventory,
    git,
)


EXPORTER_PIN = "076e8e57707e813375e8f9da8bf989799ace9680"
NANODA_PIN = "0da9f98feadd3a0a2ef4b3dbcf52a298a6fef929"
LEAN_COMMIT = "5045d0056413266e57c625dcd7c365b10e377c52"
VIRTUAL_MEMORY_LIMIT = 6 * 1024**3
OUTPUT_LIMIT = 8 * 1024**2
CONTROL = "fabricatedDegreePremise"
CONTROL_SOURCE = (
    f"axiom {CONTROL} : (2 ^ 30 : Nat) ≤ 256\n"
    f"theorem unsoundControl : (2 ^ 30 : Nat) ≤ 256 := {CONTROL}\n"
)


def assess_resources(workspace):
    """Assess the publisher's approximate full-replay resource envelope."""
    disk = os.statvfs(workspace)
    meminfo = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":", 1)
        if key in {"MemTotal", "MemAvailable", "SwapTotal"}:
            meminfo[key] = int(value.split()[0]) * 1024
    return {
        "architecture": platform.machine(),
        "cpu_affinity_count": len(os.sched_getaffinity(0)),
        "free_bytes_in_workspace": disk.f_bavail * disk.f_frsize,
        "memory_bytes": meminfo["MemTotal"],
        "available_memory_bytes": meminfo["MemAvailable"],
        "swap_bytes": meminfo["SwapTotal"],
        "publisher_estimates": {
            "workspace_bytes": 21_000_000_000,
            "lake_memory_bytes": 12_000_000_000,
            "comparator_peak_memory_bytes": 14_000_000_000,
        },
    }


def _sandbox(workspace, lean_root, nanoda, policy):
    return [
        "bwrap", "--die-with-parent", "--new-session", "--unshare-user", "--unshare-pid",
        "--unshare-uts", "--unshare-ipc", "--cap-drop", "ALL", "--clearenv",
        "--ro-bind", "/usr", "/usr", "--ro-bind", "/lib", "/lib", "--ro-bind", "/lib64", "/lib64",
        "--symlink", "usr/bin", "/bin", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
        "--bind", str(workspace), "/lab", "--ro-bind", str(lean_root), "/lean",
        "--ro-bind", str(nanoda), "/nanoda", "--setenv", "PATH", "/lean/bin:/usr/bin:/bin",
        "--setenv", "HOME", "/lab", "--setenv", "LC_ALL", "C", "--setenv", "LEAN_PATH", "/lab",
        "--setenv", "LEAN_NUM_THREADS", "1", "--setenv", "LEAN_STACK_SIZE_KB", "16384",
        "--chdir", "/lab", "--seccomp", str(policy.fileno()), "--", "/usr/bin/prlimit",
        f"--as={VIRTUAL_MEMORY_LIMIT}:{VIRTUAL_MEMORY_LIMIT}", "--cpu=30:30",
        f"--fsize={OUTPUT_LIMIT}:{OUTPUT_LIMIT}", "--core=0:0", "--",
    ]


def _run(command, policy, arguments, *, expected=0, timeout=60):
    policy.seek(0)
    with TemporaryFile() as out, TemporaryFile() as err:
        result = subprocess.run(
            [*command, *arguments], pass_fds=(policy.fileno(),), stdin=subprocess.DEVNULL,
            stdout=out, stderr=err, check=False, timeout=timeout,
        )
        out.seek(0)
        err.seek(0)
        stdout, stderr = out.read(OUTPUT_LIMIT + 1), err.read(OUTPUT_LIMIT + 1)
    if result.returncode != expected or len(stdout) > OUTPUT_LIMIT or len(stderr) > OUTPUT_LIMIT:
        raise LabError(
            f"proof stage {arguments[0]} exited {result.returncode} "
            f"with unexpected result: {(stderr or stdout)[-1000:].decode(errors='replace')}"
        )
    return stdout, stderr


def _export_inventory(export):
    records = (json.loads(line) for line in export.splitlines())
    metadata = next(records)["meta"]
    if (metadata["lean"]["githash"] != LEAN_COMMIT or metadata["lean"]["version"] != "4.34.1"
            or metadata["format"]["version"] != "3.1.0"):
        raise LabError("the export declares an unexpected Lean revision or format")
    names = {0: ()}
    theorems, axioms = {}, set()
    for index, record in enumerate(records, 1):
        if "str" in record:
            item = record["str"]
            names[record["in"]] = (*names[item["pre"]], item["str"])
        elif "num" in record:
            item = record["num"]
            names[record["in"]] = (*names[item["pre"]], str(item["i"]))
        elif "thm" in record:
            theorems[".".join(names[record["thm"]["name"]])] = (index, record)
        elif "axiom" in record:
            axioms.add(".".join(names[record["axiom"]["name"]]))
    return metadata, theorems, axioms


def _wrong_proof_term(export, theorems, targets=PROOF_THEOREMS):
    _, first = theorems[targets[0]]
    index, second = theorems[targets[1]]
    proof = first["thm"]["value"]
    if second["thm"]["value"] == proof:
        raise LabError("the type-checking control did not change the proof term")
    second["thm"]["value"] = proof
    lines = export.splitlines(keepends=True)
    lines[index] = (json.dumps(second, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
    return b"".join(lines)


def replay(snapshot, lean_root, exporter, nanoda_source, nanoda_bin, nanoda_sha256, workspace):
    inventory = audit_inventory(snapshot)
    lean_root, nanoda_bin = lean_root.resolve(strict=True), nanoda_bin.resolve(strict=True)
    lean_binary_pin = sha256((lean_root / "bin" / "lean").read_bytes()).hexdigest()
    nanoda_binary_pin = sha256(nanoda_bin.read_bytes()).hexdigest()
    if lean_binary_pin != LINUX_X86_64_BINARY_SHA256 or nanoda_binary_pin != nanoda_sha256:
        raise LabError("the worker binaries do not match their supplied trust pins")
    if git(nanoda_source, "rev-parse", "HEAD").decode().strip() != NANODA_PIN:
        raise LabError("nanoda source must be checked out at the publisher's revision")
    lock_pin = sha256(git(nanoda_source, "cat-file", "blob", f"{NANODA_PIN}:Cargo.lock")).hexdigest()
    resources = assess_resources(workspace)
    with TemporaryDirectory(prefix="frontier-dual-kernel-", dir=workspace) as scratch, TemporaryFile() as policy:
        room = Path(scratch)
        export_network_filter(policy.fileno())
        command = _sandbox(room, lean_root, nanoda_bin, policy)
        probe = (
            "import errno, os, socket\n"
            "assert not os.path.exists('/workspace') and not os.path.exists('/home/agent')\n"
            "for family in (socket.AF_INET, socket.AF_INET6, socket.AF_UNIX):\n"
            " try: socket.socket(family, socket.SOCK_STREAM)\n"
            " except OSError as error: assert error.errno == errno.EPERM\n"
            " else: raise RuntimeError('socket permitted')\n"
        )
        _run(command, policy, ["/usr/bin/python3", "-c", probe])
        exporter_pins = {}
        for name in ("Main.lean", "Export.lean"):
            raw = git(exporter, "cat-file", "blob", f"{EXPORTER_PIN}:{name}")
            (room / name).write_bytes(raw)
            exporter_pins[name] = sha256(raw).hexdigest()
        proof_source = PROOF_SOURCE.read_bytes()
        (room / "Scope.lean").write_bytes(proof_source)
        (room / "Control.lean").write_text(CONTROL_SOURCE, encoding="utf-8")
        lean = ["/lean/bin/lean", "-j", "1", "-s", "16384", "-DwarningAsError=true"]
        output, errors = _run(command, policy, [*lean, "-o", "Scope.olean", "Scope.lean"])
        if errors or output.decode().splitlines() != [
                f"'{name}' does not depend on any axioms" for name in PROOF_THEOREMS]:
            raise LabError("Lean did not return the two expected axiom-free statements")
        _run(command, policy, [*lean, "-o", "Control.olean", "Control.lean"])
        _run(command, policy, [*lean, "-o", "Export.olean", "Export.lean"])
        results = {}
        for label, targets, allow_rejection in (
                ("Scope", PROOF_THEOREMS, False), ("Control", ("unsoundControl",), True)):
            export, errors = _run(command, policy, [*lean, "--run", "Main.lean", label, "--", *targets])
            if errors:
                raise LabError("exporter returned unexpected diagnostics")
            metadata, names, axioms = _export_inventory(export)
            if not set(targets) <= names.keys() or axioms != ({CONTROL} if allow_rejection else set()):
                raise LabError("the certificate export omitted a requested theorem or has unexpected axioms")
            (room / "proof.ndjson").write_bytes(export)
            (room / "nanoda.json").write_text(json.dumps({
                "export_file_path": "/lab/proof.ndjson", "num_threads": 1,
                "permitted_axioms": [], "unpermitted_axiom_hard_error": True,
                "nat_extension": True, "string_extension": True,
                "print_axioms": False, "print_success_message": True,
            }), encoding="utf-8")
            out, err = _run(command, policy, ["/nanoda", "nanoda.json"], expected=int(allow_rejection))
            if allow_rejection:
                if out or f'unpermitted axiom "{CONTROL}"' not in err.decode():
                    raise LabError("nanoda did not reject the fabricated axiom for the expected reason")
                outcome = {"fabricated_axiom_rejected": CONTROL}
            else:
                match = re.fullmatch(rb"Checked (\d+) declarations with no errors\s*", out)
                if err or not match or int(match[1]) < len(targets):
                    raise LabError("nanoda did not affirm the expected successful axiom-free replay")
                outcome = {"declarations_checked": int(match[1])}
                false_term = _wrong_proof_term(export, names)
                (room / "proof.ndjson").write_bytes(false_term)
                false_out, false_err = _run(command, policy, ["/nanoda", "nanoda.json"], expected=101)
                if (false_out or b"tc.rs:" not in false_err
                        or b"assertion failed: self.def_eq(u, v)" not in false_err):
                    raise LabError("nanoda did not reject the wrong proof term in its type checker")
                outcome["wrong_proof_term_control"] = {
                    "rejected_by": "nanoda definitional equality", "export_sha256": sha256(false_term).hexdigest(),
                }
            results[label] = {
                **outcome, "export_sha256": sha256(export).hexdigest(), "bytes": len(export),
                "targets": list(targets), "export_metadata": metadata,
            }
    return {
        "schema": "cryptogenesis.frontier-kernel-replay.v1",
        "source": {"upstream": UPSTREAM, "lattices_tree": inventory["lattices_tree"]},
        "local_scope_replay": "VERIFIED", "published_proof_replay": "NOT RUN",
        "local_scope_proof_sha256": sha256(proof_source).hexdigest(),
        "lean_binary_sha256": lean_binary_pin,
        "lean4export_source": {"commit": EXPORTER_PIN, "file_sha256": exporter_pins},
        "nanoda": {"source_commit": NANODA_PIN, "cargo_lock_sha256": lock_pin, "binary_sha256": nanoda_binary_pin},
        "verification": results, "worker": resources,
        "isolation": {
            "socket_probe": "denied IPv4, IPv6 and Unix sockets",
            "virtual_memory_limit_bytes": VIRTUAL_MEMORY_LIMIT,
            "cpu_seconds_per_command": 30,
            "wall_seconds_per_command": 60,
            "file_output_limit_bytes": OUTPUT_LIMIT,
        },
    }


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    for name in ("snapshot", "lean-root", "exporter", "nanoda-source", "nanoda-bin", "workspace"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--nanoda-sha256", required=True, help="independently trusted local build identity")
    args = parser.parse_args(argv)
    try:
        report = replay(**vars(args))
    except (LabError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, f"proof replay refused: {error}\n")
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
