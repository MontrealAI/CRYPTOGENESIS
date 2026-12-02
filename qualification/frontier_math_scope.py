"""Verify pinned proof inventory and independently check the deployed-degree scope."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory, TemporaryFile

from cryptogenesis.sovereign_pq import LabError, export_network_filter


UPSTREAM = "487d55985d80f85f6b749248c513ec43eae38336"
TREE = "99e0a309c52d080a579c0915974a52f658759209"
TOOLCHAIN = "leanprover/lean4:v4.34.1"
LINUX_X86_64_RELEASE_SHA256 = "47bf4bbd78f70c2e9670598ab7124d92b6efb7330ff33e5fbb4030f6fd72e4e4"
LINUX_X86_64_BINARY_SHA256 = "e8baaa71855a616dc351028f3ad2200051b0671f423a1696a100e809302d5550"
MATHLIB = "d13f23b723b8a846827a245b89c10fc7d3f11612"
AXIOMS = {"propext", "Quot.sound", "Classical.choice"}
CONFIGS = {"paper1": ("Paper1", 185), "papers2to4": ("Papers2to4", 137), "machine": ("Machine", 63)}
CHALLENGE_NAMES = re.compile(r"^theorem\s+([^\s:(\[{]+)", re.MULTILINE)
PROOF_SOURCE = Path(__file__).with_suffix(".lean")
THRESHOLD_DEGREE = 2**30
DEPLOYED_DEGREE = 256
PROOF_THEOREMS = (
    "FrontierMathScope.deployedDegreeOutsidePremise",
    "FrontierMathScope.largeDegreePremiseDoesNotImplyDeployedClaim",
)


def git(repository, *arguments):
    return subprocess.run(
        ["git", "--no-replace-objects", "-C", str(repository), *arguments],
        stdout=subprocess.PIPE, check=True, timeout=30,
    ).stdout


def challenge_names(text, *, machine):
    names = CHALLENGE_NAMES.findall(text)
    return [
        name.removeprefix("_root_.") if name.startswith("_root_.") or not machine
        else "Crypto.Complexity." + name
        for name in names
    ]


def mldsa_like_minimum_degree(text):
    _, start, remainder = text.partition("namespace MLDSALike\n")
    section, end, _ = remainder.partition("end MLDSALike")
    if not start or not end:
        raise LabError("the pinned ML-DSA-like namespace was not found")
    scoped = section.split("def KeyRecoveryInFamiliesTheorem : Prop :=\n", 1)
    if len(scoped) != 2:
        raise LabError("the pinned large-degree ML-DSA-like statement was not found")
    premise = re.search(r"∀ n ≥ 2 \^ (\d+)\s*,", scoped[1])
    if premise is None or int(premise[1]) != 30:
        raise LabError("the pinned large-degree ML-DSA-like premise did not match the scope certificate")
    return THRESHOLD_DEGREE


def audit_inventory(repository):
    if git(repository, "rev-parse", f"{UPSTREAM}:lattices").decode().strip() != TREE:
        raise LabError("the lattice source tree did not match the reviewed identity")
    files = {}

    def source(path):
        contents = git(repository, "cat-file", "blob", f"{UPSTREAM}:{path}")
        files[path] = sha256(contents).hexdigest()
        return contents

    if source("lattices/lean-toolchain").decode().strip() != TOOLCHAIN:
        raise LabError("the pinned Lean toolchain changed")
    packages = json.loads(source("lattices/lake-manifest.json"))["packages"]
    dependencies = {package["name"]: package["rev"] for package in packages}
    if dependencies.get("mathlib") != MATHLIB or len(dependencies) != len(packages):
        raise LabError("the pinned dependency identities are inconsistent")
    configurations = {}
    all_names = set()
    for config, (module, expected) in CONFIGS.items():
        raw = json.loads(source(f"lattices/comparator-{config}.json"))
        names = raw["theorem_names"]
        challenge = source(f"lattices/Challenge/{module}.lean").decode()
        solution = source(f"lattices/Solution/{module}.lean").decode()
        solution_text = re.sub(r"/\-.*?\-/", "", solution, flags=re.DOTALL)
        imports = [line for line in solution_text.splitlines() if line.strip()]
        if (raw["challenge_module"] != f"Challenge.{module}" or raw["solution_module"] != f"Solution.{module}"
                or raw["enable_nanoda"] is not True or set(raw["permitted_axioms"]) != AXIOMS
                or len(names) != expected or len(set(names)) != expected or all_names.intersection(names)
                or names != challenge_names(challenge, machine=config == "machine")
                or not imports or not all(re.fullmatch(r"import [\w.]+", line) for line in imports)):
            raise LabError(f"the pinned Comparator selection disagrees with its sources for {config}")
        all_names.update(names)
        configurations[config] = {"selected_statements": expected, "solution_imports": len(imports)}

    directives = re.findall(r"^#print axioms (\S+)\s*$", source("lattices/scripts/PrintAxioms.lean").decode(), re.M)
    if len(directives) != len(all_names) or set(directives) != all_names:
        raise LabError("the publisher axiom inventory does not cover the selected statements")
    degree = mldsa_like_minimum_degree(source("lattices/PaperDefs/P01/Cases.lean").decode())
    for path in (
        ".github/scripts/comparator-check.sh", ".github/pins/lattices.env", "lattices/lakefile.toml",
        "lattices/README.md", "lattices/docs/departures.md",
        "lattices/papers/01-quasi-polynomial-quantum-algorithms.pdf",
        "lattices/papers/02-search-svp-to-sis-and-lwe.pdf",
        "lattices/papers/03-converse-of-the-dual-attack.pdf",
        "lattices/papers/04-pke-from-gapsvp-classical.pdf",
    ):
        source(path)
    return {
        "upstream_commit": UPSTREAM,
        "lattices_tree": TREE,
        "reviewed_file_sha256": files,
        "lean_toolchain_pin": TOOLCHAIN,
        "dependency_commit_pins": dependencies,
        "comparator_configurations": configurations,
        "comparator_covered_statements": len(all_names),
        "publisher_axiom_directives": len(directives),
        "configured_axiom_allowlist": sorted(AXIOMS),
        "configured_secondary_kernel": "nanoda",
        "explicit_minimum_ring_degree_in_reviewed_scheme_statement": degree,
        "standardized_mldsa65_ring_degree": DEPLOYED_DEGREE,
    }


def verify_local_scope(lean_root):
    lean_root = lean_root.resolve()
    binary = lean_root / "bin" / "lean"
    if not binary.is_file() or not (lean_root / "lib" / "lean" / "Init.olean").is_file():
        raise LabError("provide the trusted matching Lean installation")
    binary_digest = sha256(binary.read_bytes()).hexdigest()
    if binary_digest != LINUX_X86_64_BINARY_SHA256:
        raise LabError("the Lean executable did not match the official x86-64 Linux release")
    sandbox_binary = "/lean/bin/lean"
    arguments = [sandbox_binary, "-j", "1", "-s", "16384", "-DwarningAsError=true"]
    with TemporaryDirectory(prefix="frontier-math-scope-") as directory, TemporaryFile() as policy:
        workspace = Path(directory)
        source = PROOF_SOURCE.read_bytes()
        (workspace / "Scope.lean").write_bytes(source)
        (workspace / "FalseScope.lean").write_text(
            "theorem falseScope : (2 ^ 30 : Nat) ≤ 256 := by decide\n", encoding="utf-8",
        )
        export_network_filter(policy.fileno())
        command = [
            "bwrap", "--die-with-parent", "--new-session", "--unshare-user", "--unshare-pid",
            "--unshare-uts", "--unshare-ipc", "--cap-drop", "ALL", "--clearenv",
            "--ro-bind", "/usr", "/usr", "--ro-bind", "/lib", "/lib", "--ro-bind", "/lib64", "/lib64",
            "--symlink", "usr/bin", "/bin", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
            "--ro-bind", str(workspace), "/lab", "--ro-bind", str(lean_root), "/lean",
            "--setenv", "PATH", "/usr/bin:/bin", "--setenv", "HOME", "/lab", "--setenv", "LC_ALL", "C",
            "--setenv", "LEAN_NUM_THREADS", "1", "--setenv", "LEAN_STACK_SIZE_KB", "16384",
            "--chdir", "/lab", "--seccomp", str(policy.fileno()),
            "--", "/usr/bin/prlimit", "--as=4294967296:4294967296", "--cpu=20:20", "--core=0:0", "--",
        ]

        def checked(arguments):
            policy.seek(0)
            return subprocess.run(command + arguments, pass_fds=(policy.fileno(),), stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, timeout=30, check=False)

        probe = checked(["python3", "-c", "import errno, os, socket\n"
                         "assert not os.path.exists('/workspace') and not os.path.exists('/home/agent')\n"
                         "for family in (socket.AF_INET, socket.AF_INET6, socket.AF_UNIX):\n"
                         " try: socket.socket(family, socket.SOCK_STREAM)\n"
                         " except OSError as error: assert error.errno == errno.EPERM\n"
                         " else: raise RuntimeError('socket was permitted')\n"])
        if probe.returncode != 0:
            raise LabError("proof sandbox probe failed: " + probe.stdout.strip())
        identification = checked([sandbox_binary, "--version"])
        version = identification.stdout.strip()
        if identification.returncode != 0 or not version.startswith("Lean (version 4.34.1,"):
            raise LabError("the Lean executable did not match the pinned version")
        valid = checked([*arguments, "Scope.lean"])
        if valid.returncode != 0:
            raise LabError("local scope certificate could not be checked: " + valid.stdout.strip())
        if valid.stdout.splitlines() != [f"'{name}' does not depend on any axioms" for name in PROOF_THEOREMS]:
            raise LabError("local scope certificate axioms were unexpected: " + valid.stdout.strip())
        invalid = checked([*arguments, "FalseScope.lean"])
        if invalid.returncode != 1 or not all(word in invalid.stdout for word in ("FalseScope.lean", "decide", "false")):
            raise LabError("Lean did not reject the false applicability control by proof checking")
    return {
        "status": "VERIFIED",
        "lean_version": version,
        "lean_binary_sha256": binary_digest,
        "official_release_archive_sha256": LINUX_X86_64_RELEASE_SHA256,
        "proof_sha256": sha256(source).hexdigest(),
        "axiom_free_theorems": list(PROOF_THEOREMS),
        "false_applicability_control_rejected": True,
        "isolation": "socket-denying namespace sandbox with read-only proof input and Lean toolchain",
        "limits": {"virtual_memory_bytes": 4294967296, "cpu_seconds": 20, "wall_seconds_per_command": 30},
        "scope": "locally authored degree-premise arithmetic and logical non-implication",
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path, help="local Git repository with the reviewed upstream commit")
    parser.add_argument("--lean-root", type=Path, help="trusted pinned Lean installation for the optional local certificate")
    args = parser.parse_args()
    inventory = audit_inventory(args.snapshot)
    proof = verify_local_scope(args.lean_root) if args.lean_root else {"status": "NOT VERIFIED"}
    print(json.dumps({
        "schema": "cryptogenesis.frontier-math-scope.v1",
        "source_inventory_status": "VERIFIED",
        "published_proof_replay_status": "NOT VERIFIED",
        "inventory": inventory,
        "independent_local_certificate": proof,
        "qualification_authority": "advisory only",
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
