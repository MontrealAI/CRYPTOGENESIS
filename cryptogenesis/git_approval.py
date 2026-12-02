"""Apply GENESIS authorization to an exact release commit in a local Git repository."""

import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile

from . import archive, codec, crypto, ledger

OID = re.compile(r"[0-9a-f]{64}")
RELEASE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}")
MAX_COMMIT_BYTES = 64 * 1024


def _git(repository, *args):
    environment = {
        "PATH": os.environ.get("PATH", os.defpath),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ALLOW_PROTOCOL": "",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z",
        "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
    }
    command = ["git", "--no-replace-objects", "-C", os.fspath(repository), *args]
    try:
        return subprocess.run(
            command, env=environment, check=True, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10,
        ).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("cannot inspect the requested local Git object") from exc


def _commit_tree(repository, commit):
    if type(commit) is not str or not OID.fullmatch(commit):
        raise ValueError("approval requires a full SHA-256 commit ID")
    if _git(repository, "rev-parse", "--show-object-format").strip() != b"sha256":
        raise ValueError("approval requires a SHA-256 Git repository")
    size = int(_git(repository, "cat-file", "-s", commit))
    if not 0 < size <= MAX_COMMIT_BYTES:
        raise ValueError("Git commit exceeds the supported size")
    raw = _git(repository, "cat-file", "commit", commit)
    header = f"commit {len(raw)}\0".encode("ascii")
    if len(raw) != size or hashlib.sha256(header + raw).hexdigest() != commit:
        raise ValueError("local Git commit bytes do not match the requested object ID")
    tree = re.fullmatch(rb"tree ([0-9a-f]{64})", raw.split(b"\n", 1)[0])
    if tree is None:
        raise ValueError("Git commit lacks a SHA-256 tree reference")
    identifier = tree[1].decode("ascii")
    if _git(repository, "cat-file", "-t", identifier).strip() != b"tree":
        raise ValueError("Git commit has no corresponding tree object")
    return identifier


def approval_body(repository, project, release, commit, trusted_ledger, approver):
    """Bind one intended project and release to a commit and trusted policy epoch."""
    if not all(type(value) is str and RELEASE_NAME.fullmatch(value) for value in (project, release)):
        raise ValueError("invalid project or release name")
    state = trusted_ledger.state
    account = state["accounts"].get(approver)
    if account is None:
        raise ValueError("trusted release approver is absent from the ledger")
    return {
        "project": project,
        "release": release,
        "commit": commit,
        "tree": _commit_tree(repository, commit),
        "approver": approver,
        "chain_id": trusted_ledger.chain_id,
        "epoch": state["epoch"],
        "policy_version": account["policy"]["version"],
    }


def approval_message(body):
    return b"CRYPTOGENESIS/git-release-approval/v1\x00" + codec.canonical(body)


def verify_approval(repository, project, release, commit, trusted_ledger, approver, envelope):
    """Authorize the pinned commit using a privately held snapshot of a verified ledger head."""
    if type(envelope) is not dict or envelope.keys() != {"body", "signatures"}:
        return False
    snapshot = trusted_ledger.fork()
    expected = approval_body(repository, project, release, commit, snapshot, approver)
    try:
        if type(envelope["body"]) is not dict or codec.canonical(expected) != codec.canonical(envelope["body"]):
            return False
        snapshot.authorize_account_statement(approver, envelope["signatures"], approval_message(expected))
    except (codec.CodecError, ledger.LedgerError):
        return False
    return True


def _fixture_repository(path):
    _git(path, "init", "-q", "--object-format=sha256")
    commits = []
    for version in (1, 2):
        (path / "release.txt").write_text(f"CRYPTOGENESIS reference release {version}\n", encoding="utf-8")
        _git(path, "add", "--", "release.txt")
        _git(
            path, "-c", "user.name=CRYPTOGENESIS test fixture", "-c", "user.email=fixture@example.invalid",
            "-c", f"core.hooksPath={os.devnull}", "-c", "commit.gpgSign=false",
            "commit", "-q", "-m", f"Release {version}",
        )
        commits.append(_git(path, "rev-parse", "HEAD").strip().decode("ascii"))
    return commits


def exercise():
    """Build two local Git commits and verify approvals through a family retirement."""
    with tempfile.TemporaryDirectory(prefix="cryptogenesis-git-approval-") as directory:
        repository = Path(directory)
        first, second = _fixture_repository(repository)
        backend = crypto.OpenSSLCrypto()
        approver = "release-approver"
        validators = tuple(f"validator-{index}" for index in range(1, 5))
        wallets = {
            actor: {algorithm: backend.generate(algorithm) for algorithm in crypto.DEFAULT_ALGORITHMS}
            for actor in (approver, *validators)
        }
        genesis = ledger.make_genesis(
            {approver: {"balance": 0, "policy": ledger.make_policy(wallets[approver].values())}},
            {actor: ledger.make_policy(wallets[actor].values()) for actor in validators},
            "CRYPTOGENESIS Git approval fixture",
            survivor_only_retirement=True,
        )
        initial = ledger.Ledger(genesis, backend)
        project, release = "cryptogenesis/reference", "v1"
        body = approval_body(repository, project, release, first, initial, approver)
        retired = crypto.DEFAULT_ALGORITHMS[0]
        survivors = [algorithm for algorithm in crypto.DEFAULT_ALGORITHMS if algorithm != retired]

        def signatures(actor, message, algorithms):
            return {algorithm: backend.sign(wallets[actor][algorithm], message) for algorithm in algorithms}

        def signed(approval, algorithms):
            return {"body": approval, "signatures": signatures(approver, approval_message(approval), algorithms)}

        one_family = signed(body, [retired])
        original = signed(body, crypto.DEFAULT_ALGORITHMS[:2])
        updated = initial.fork()
        family = crypto.ALGORITHMS[retired].family
        retirement = updated.transaction("retire_family", "governance", {"family": family})
        approvals = {actor: signatures(actor, ledger.tx_message(retirement), survivors) for actor in validators[:3]}
        block = updated.prepare_block([ledger.envelope(retirement, approvals=approvals)])
        certificate = {actor: signatures(actor, ledger.block_message(block), survivors) for actor in validators[:3]}
        updated.commit({"body": block, "certificate": certificate})
        new_body = approval_body(repository, project, release, first, updated, approver)
        after = signed(new_body, survivors)

        def verify(chain, release_name, commit, approval):
            return verify_approval(repository, project, release_name, commit, chain, approver, approval)

        checks = {
            "single_family_rejected": not verify(initial, release, first, one_family),
            "two_families_accepted": verify(initial, release, first, original),
            "different_commit_rejected": not verify(initial, release, second, original),
            "different_release_rejected": not verify(initial, "v2", first, original),
            "old_epoch_rejected": not verify(updated, release, first, original),
            "retired_family_rejected": not verify(
                updated, release, first, signed(new_body, (retired, survivors[0]))
            ),
            "survivors_accepted": verify(updated, release, first, after),
        }
    return {
        "git_format": "sha256", "commit": first, "alternate_commit": second,
        "final_epoch": updated.state["epoch"], "certified_head": updated.tip, "active": survivors,
        "checks": checks, "passed": all(checks.values()),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    commands = parser.add_subparsers(dest="command")
    gate = commands.add_parser("verify", help="verify a detached approval against a pinned archived head")
    gate.add_argument("--repo", type=Path, required=True)
    gate.add_argument("--project", required=True)
    gate.add_argument("--release", required=True)
    gate.add_argument("--commit", required=True)
    gate.add_argument("--approver", required=True)
    gate.add_argument("--approval", type=Path, required=True)
    gate.add_argument("--archive", type=Path, required=True)
    gate.add_argument("--expected-chain-id", required=True)
    gate.add_argument("--expected-tip", required=True)
    args = parser.parse_args(argv)
    if args.command == "verify":
        try:
            chain = archive.verify_archive(args.archive, expected_chain_id=args.expected_chain_id,
                                           expected_tip=args.expected_tip)
            with args.approval.open("rb") as stream:
                envelope = codec.loads(stream.read(codec.MAX_BYTES + 1))
            passed = verify_approval(args.repo, args.project, args.release, args.commit, chain,
                                     args.approver, envelope)
        except (OSError, ValueError) as exc:
            parser.exit(2, f"{exc}\n")
        evidence = {"commit": args.commit, "release": args.release, "certified_head": chain.tip, "passed": passed}
    else:
        evidence = exercise()
    rendered = codec.canonical(evidence) + b"\n"
    if args.output is None:
        print(rendered.decode("utf-8").strip())
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(rendered)
    return 0 if evidence["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
