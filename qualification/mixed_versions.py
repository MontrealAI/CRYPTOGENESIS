"""Exercise a pinned previous REGENESIS and the current implementation together."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from cryptogenesis import archive, historical_compat, network, wallet

PREVIOUS = "795be81ea89e6ea37a8a0eba515bff799ac220a0"
CURRENT = Path(__file__).resolve().parents[1]
NODE_ENTRY = (
    "from cryptogenesis.node import serve_node; import sys; "
    "serve_node(sys.argv[1], sys.argv[2], 0, sys.argv[3])"
)


def _git(checkout, *arguments):
    return subprocess.check_output(("git", *arguments), cwd=checkout, text=True, timeout=12).strip()


def _python(checkout, *arguments):
    return subprocess.run(
        (sys.executable, "-E", "-s", "-B", *map(str, arguments)),
        cwd=checkout, stdin=subprocess.DEVNULL, capture_output=True, timeout=40,
    )


def _check(condition, description):
    if not condition:
        raise RuntimeError(f"mixed-version qualification failed: {description}")


def _cli(checkout, *arguments):
    result = _python(checkout, "-m", "cryptogenesis", *arguments)
    _check(result.returncode == 0, f"CLI {arguments[0]} in {checkout.name}: {result.stderr.decode('utf-8', 'replace')}")
    return json.loads(result.stdout)


def _public_archive_checks(previous, directory):
    source = CURRENT / historical_compat.DEFAULT_FIXTURES
    manifest = wallet.read_json(source / "manifest.json")
    _check(manifest["sources"]["regenesis"]["commit"] == PREVIOUS, "wrong historical source commit")
    checked = []
    for item in manifest["archives"]:
        path = directory / f"{item['name']}.jsonl"
        path.write_bytes(historical_compat._inflate(source, item))
        observed = [_cli(checkout, "verify", path, "--expected-chain-id", item["chain_id"],
                         "--expected-tip", item["tip"]) for checkout in (previous, CURRENT)]
        _check(all(row["verified"] and (row["height"], row["chain_id"], row["tip"])
                   == (item["height"], item["chain_id"], item["tip"]) for row in observed), item["name"])
        checked.append({"name": item["name"], "height": item["height"], "tip": item["tip"],
                        "archive_sha256": item["archive_sha256"], "both_versions_verified": True})
    return checked


@contextmanager
def _mixed_processes(previous, directory):
    cohorts = {name: "previous" if offset < 2 else "current"
               for offset, name in enumerate(network.VALIDATORS)}
    processes, endpoints = {}, {}
    try:
        for role, version in cohorts.items():
            checkout = previous if version == "previous" else CURRENT
            ready = directory / f"{role}.ready.json"
            process = subprocess.Popen(
                (sys.executable, "-E", "-s", "-B", "-c", NODE_ENTRY, str(directory), role, str(ready)),
                cwd=checkout, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            processes[role] = process
            deadline = time.monotonic() + 20
            while not ready.is_file():
                _check(process.poll() is None and time.monotonic() < deadline, f"{version} {role} did not become ready")
                time.sleep(0.05)
            endpoint = wallet.read_json(ready)["url"]
            status = network.request(endpoint, "/state")
            _check(status["validator"] == role and status["height"] == 0, f"{role} did not start from shared genesis")
            endpoints[role] = endpoint
        wallet.write_json(directory / "endpoints.json", endpoints)
        yield cohorts, endpoints
    finally:
        for process in processes.values():
            if process.poll() is None:
                process.terminate()
        for process in processes.values():
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


def _live(previous, directory, archive_path):
    initial = _cli(previous, "init", "--directory", directory)
    with _mixed_processes(previous, directory) as (cohorts, endpoints):
        rounds = []
        expected_roles = set(cohorts)
        sequence = (
            (previous, ("transfer", "--sender", "alice", "--recipient", "bob", "--amount", "11")),
            (CURRENT, ("transfer", "--sender", "alice", "--recipient", "bob", "--amount", "13")),
            (CURRENT, ("retire", "--family", "elliptic-curve")),
            (previous, ("transfer", "--sender", "alice", "--recipient", "bob", "--amount", "7")),
        )
        for height, (checkout, command) in enumerate(sequence, 1):
            receipt = _cli(checkout, *command, "--directory", directory)
            _check(receipt["height"] == height and receipt["delivery_complete"]
                   and set(receipt["certificate_validators"]) == expected_roles
                   and set(receipt["committed_nodes"]) == expected_roles,
                   f"mixed certificate and delivery at height {height}")
            rounds.append({"height": height, "operation": command[0],
                           "writer": "previous" if checkout == previous else "current",
                           "certificate_validators": receipt["certificate_validators"],
                           "committed_nodes": receipt["committed_nodes"]})
        final, blocks = network.Coordinator(directory).snapshot()
        expected_state = {"alice": 969, "bob": 31}
        _check(final.chain_id == initial["chain_id"] and final.height == 4
               and final.state["retired_families"] == ["elliptic-curve"]
               and {name: account["balance"] for name, account in final.state["accounts"].items()} == expected_state,
               "same historic chain after mixed signing and retirement")
        for peer in endpoints.values():
            status = network.request(peer, "/state")
            _check(status["height"] == final.height and status["tip"] == final.tip
                   and status["state"] == final.state, "a mixed node did not converge to certified state")
        survivors = {"ml-dsa-65", "slh-dsa-sha2-128f"}
        _check(all(set(signatures) == survivors for block in blocks[2:]
                   for signatures in block["certificate"].values()), "retirement and successor votes use both survivors")
        archive.write_archive(archive_path, final.genesis, blocks)
        for checkout in (previous, CURRENT):
            replay = _cli(checkout, "verify", archive_path, "--expected-chain-id", final.chain_id,
                          "--expected-tip", final.tip)
            _check(replay["verified"] and replay["height"] == final.height, "independent mixed archive replay")
        return {"validator_sources": cohorts, "chain_id": final.chain_id, "tip": final.tip,
                "height": final.height, "balances": expected_state, "rounds": rounds,
                "retirement_and_successor_families": sorted(survivors), "both_versions_verified": True}


def _opt_in_rejections(previous, root):
    checks = []
    for name, options in (("pq-only", {"pq_only": True}),
                          ("validator-membership", {"validator_replacement": True})):
        role = network.VALIDATORS[0]
        directory = root / name
        chain_id = network.initialize(directory, **options)
        path = root / f"{name}.jsonl"
        archive.write_archive(path, wallet.read_json(directory / "genesis.json"), [])
        current = _cli(CURRENT, "verify", path, "--expected-chain-id", chain_id, "--expected-tip", chain_id)
        _check(current["verified"] and current["height"] == 0, f"current {name} genesis")
        old_verifier = _python(previous, "-m", "cryptogenesis", "verify", path,
                               "--expected-chain-id", chain_id, "--expected-tip", chain_id)
        old_node = _python(previous, "-m", "cryptogenesis", "node", "--directory", directory,
                           "--validator", role, "--port", 0)
        for operation, result in (("verifier", old_verifier), ("validator", old_node)):
            _check(result.returncode == 1 and not result.stdout
                   and b"genesis has missing or unexpected fields" in result.stderr,
                   f"old {operation} must refuse the {name} genesis before accepting state")
        _check(not (directory / "nodes" / role / "ledger.sqlite3").exists(),
               "previous validator touched durable signing state for an unknown genesis profile")
        checks.append({"profile": name, "chain_id": chain_id, "current_verifier_accepts": True,
                       "previous_verifier_rejects": True, "previous_node_rejects_before_persistence": True})
    return checks


def run(previous):
    previous = Path(previous).resolve(strict=True)
    _check(_git(previous, "rev-parse", "HEAD") == PREVIOUS, "previous checkout is at the wrong commit")
    _check(not _git(previous, "status", "--porcelain", "--untracked-files=all", "--", "cryptogenesis"),
           "previous implementation has local changes")
    with TemporaryDirectory(prefix="cryptogenesis-mixed-versions-") as directory:
        root = Path(directory)
        history = _public_archive_checks(previous, root)
        mixed = _live(previous, root / "compatible", root / "mixed.jsonl")
        rejected = _opt_in_rejections(previous, root)
    return {"status": "passed", "previous_commit": PREVIOUS, "current_commit": _git(CURRENT, "rev-parse", "HEAD"),
            "current_checkout_clean": not _git(CURRENT, "status", "--porcelain", "--untracked-files=normal"),
            "original_archives": history, "mixed_loopback": mixed, "new_profile_rejections": rejected,
            "scope": "Two source versions and four processes on one host. Disposable valueless genesis and keys."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous-checkout", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    result = run(arguments.previous_checkout)
    wallet.write_json(arguments.output, result)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
