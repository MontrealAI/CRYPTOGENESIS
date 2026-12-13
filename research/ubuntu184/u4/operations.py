"""Read-only U4 admission helpers. Empty objections are never participation evidence."""
from __future__ import annotations

from importlib import import_module
import os
from pathlib import Path
import platform
import resource
import shutil
import sys


# Values belong to the U2 pinned component wheel, not to eligible populations.
# Check the installed constants again before startup.
NATIVE_FLOOR = 4
FULL_ROSTER_LIMIT = 49
# The U2 reader only verifies committee index zero. Mainnet preset values.
SLOTS_PER_EPOCH = 32
TARGET_COMMITTEE_SIZE = 128


def assess(n: int, native_stacks: int, eth_stacks: int, native_signers: int,
           eth_signers: int, adapter: str) -> list[str]:
    """Check the available single-host adapters, independent of any campaign ladder."""
    inputs = dict(identities=n, native_stacks=native_stacks, eth_stacks=eth_stacks,
                  native_signers=native_signers, eth_signers=eth_signers)
    errors = [f"{key} must be a positive integer" for key, value in inputs.items()
              if type(value) is not int or value < 1]
    if adapter not in ("full", "rotating"):
        errors.append("native adapter must be full or rotating")
    if errors:
        return errors
    if adapter == "full" and not NATIVE_FLOOR <= n <= FULL_ROSTER_LIMIT:
        errors.append(f"full TEST genesis admits {NATIVE_FLOOR}..{FULL_ROSTER_LIMIT} voting "
                      f"identities, requested {n}. Select a qualified rotating profile explicitly.")
    if adapter == "rotating" and n < 7:
        errors.append(f"installed rotating campaign requires at least 7 eligible roles, requested {n}")
    if native_stacks != n:
        errors.append(f"native {adapter} requires {n} peer states for {n} roles, requested {native_stacks}")
    if native_signers != n:
        errors.append(f"native operator custody requires {n} distinct signer processes, requested {native_signers}")
    if eth_stacks != 1:
        errors.append(f"Ethereum fixture implements one private EL/BN pair with zero external peers, "
                      f"requested {eth_stacks} stacks")
    if eth_signers != 1:
        errors.append(f"Ethereum fixture implements one VC with one slashing database, requested {eth_signers}")
    committees = max(1, min(64, n // SLOTS_PER_EPOCH // TARGET_COMMITTEE_SIZE))
    if committees > 1:
        errors.append(f"Ethereum verifier requires one committee per slot, preset assigns {committees}")
    return errors


def eth_launcher(source: str, cpu_count: int) -> str:
    """Render both live and replay launchers from the same U1 source and U3 CPU pin."""
    if type(cpu_count) is not int or cpu_count < 1:
        raise ValueError("Ethereum worker allowance must be a positive CPU count")
    for key in ("GOMAXPROCS", "RAYON_NUM_THREADS", "TOKIO_WORKER_THREADS"):
        expected = f"{key}='2'"
        if source.count(expected) != 1:
            raise ValueError(f"unexpected W1 launcher declaration for {key}")
        source = source.replace(expected, f"{key}='{cpu_count}'")
    # Linux namespace inventory where netlink is unavailable.
    source = source.replace("{name for _, name in socket.if_nameindex()}",
        "{line.split(':')[0].strip() for line in Path('/proc/net/dev').read_text().splitlines()[2:]}")
    compile(source, "eth_net.py", "exec")
    return source


def _capacity(n, limits, free, available, nofile, ancestors):
    """Necessary lower bounds. Services can use more threads and descriptors at runtime."""
    errors = []
    budget = limits["memory"]
    reserve = limits["min_available_outside_budget"]
    if available < budget + reserve:
        errors.append(f"MemAvailable {available} below arm plus incumbent reserve {budget+reserve} bytes")
    # Growth is a live ceiling. Charge the forecast and reserve, not all slack.
    if free < limits["min_free"] or free < limits["stop_free"]+limits.get("expected_growth",limits["growth"]):
        errors.append(f"SSD free {free} bytes cannot cover the initial floor and registered growth reserve")
    # guardian_genesis.reserve and LiveNetwork allocate all role listeners together.
    if nofile != resource.RLIM_INFINITY and nofile < n + 3:
        errors.append(f"descriptor soft limit {nofile} cannot hold {n} listeners plus standard streams")
    # One driver plus at least one process and one listener thread per role.
    # Arms run serially. The second term is the Ethereum driver, launcher, EL, BN and VC.
    tasks = max(1 + 2*n, 5)
    for label, attrs in ancestors:
        if attrs.get("cpu.max", "max").split()[0] != "max":
            errors.append(f"{label} imposes a CPU quota despite the matched no-quota envelope")
        for key in ("memory.max", "memory.high"):
            cap = attrs.get(key, "max")
            if cap != "max" and int(cap) < budget:
                errors.append(f"{label} {key} {cap} below requested {budget} bytes")
        if attrs.get("pids.max", "max") != "max":
            left = int(attrs["pids.max"]) - int(attrs["pids.current"])
            if left < tasks:
                errors.append(f"{label} has {left} task slots, at least {tasks} required before startup")
    return errors


def _cgroups():
    mount = Path("/sys/fs/cgroup")
    entries = [s[3:] for s in Path("/proc/self/cgroup").read_text().splitlines()
               if s.startswith("0::")]
    if len(entries) != 1:
        raise ValueError("expected a single cgroup v2 path")
    leaf = (mount / entries[0].lstrip("/")).resolve(strict=True)
    if not leaf.is_relative_to(mount) or leaf == mount:
        raise ValueError("fresh cgroup v2 unit required")
    for level, path in enumerate((leaf, *leaf.parents)):
        if path == mount:
            return
        attrs = {}
        for key in ("cpu.max", "memory.high", "memory.max", "pids.max", "pids.current"):
            entry = path/key
            if entry.exists():
                attrs[key] = entry.read_text().strip()
        yield "scope" if level == 0 else f"ancestor {level}", attrs


def _installation():
    """Load only the already pin-checked isolated install. No signers or RPCs."""
    errors = []
    if shutil.which("openssl") is None:
        errors.append("OpenSSL command is unavailable for mTLS fixture enrollment")
    probes = (("cryptogenesis.ledger", ("VALIDATORS", "COMPONENT_TEST_LIMIT")),
              ("qualification.remote_component_consensus", ("RemoteComponentNetwork",)),
              ("sovereign_compute.native", ("engine",)),
              ("py_ecc.bls", ("G2ProofOfPossession",)),
              ("web3", ("Web3",)), ("eth_account", ("Account",)), ("trie", ("HexaryTrie",)))
    for name, attrs in probes:
        try:
            module = import_module(name)
            values = [getattr(module, k) for k in attrs]
            if name == "cryptogenesis.ledger" and values != [NATIVE_FLOOR, FULL_ROSTER_LIMIT]:
                errors.append("installed component bounds differ from pinned U4 admission rules")
            if name == "sovereign_compute.native":
                module.engine()  # Loads the actual pinned Wasmtime engine, no work submitted.
        except (ImportError, AttributeError, ValueError, OSError, RuntimeError) as exc:
            problem = f"{name} load failed ({type(exc).__name__})"
            if name == "sovereign_compute.native":
                problem += ", check pinned Wasmtime and native Compute"
            errors.append(problem)
    return errors


def preflight(root: Path, cfg: dict) -> list[str]:
    """Supplement U2 scope, asset and sustained noise checks before dispatch.

    Call in the isolated single-arm supervisor after it verifies the wheel and clients.
    Private paths and cgroup identifiers are intentionally omitted from errors.
    """
    release = platform.freedesktop_os_release()
    if (release.get("ID"), release.get("VERSION_ID")) != ("ubuntu", "24.04"):
        return ["requires approved physical Ubuntu 24.04 workstation, no substitute host"]
    if not sys.flags.isolated or not __debug__ or os.geteuid() == 0:
        return ["use isolated, unoptimized Python under the unprivileged Ubuntu owner"]
    if (not root.is_absolute() or str(root) != os.environ.get("APPROVED_SSD_WORKSPACE")
            or root.resolve() != root or not root.is_dir()):
        return ["approved Ubuntu SSD workspace unavailable or redirected"]
    try:
        disk = os.statvfs(root)
        free = disk.f_bavail*disk.f_frsize
        memory = next(line for line in Path("/proc/meminfo").read_text().splitlines()
                      if line.startswith("MemAvailable:"))
        available = int(memory.split()[1])*1024
        nofile = resource.getrlimit(resource.RLIMIT_NOFILE)[0]
        issues = _capacity(cfg["n"], cfg["limits"], free, available, nofile, _cgroups())
    except (OSError, ValueError, KeyError, IndexError, StopIteration) as exc:
        return [f"cannot verify scope hierarchy, CPU, RAM, task or SSD allowance ({type(exc).__name__})"]
    return issues + _installation()
