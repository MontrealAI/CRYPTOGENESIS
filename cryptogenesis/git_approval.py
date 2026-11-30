"""Apply GENESIS authorization to an exact release commit in a local Git repository."""

import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile

from . import codec, crypto, ledger

OID = re.compile(r"[0-9a-f]{64}")
RELEASE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}")
APPROVAL = "git-release-approval/v1"
MAX_COMMIT_BYTES = 64 * 1024


def _git(repository, *args):
    environment = {
        "PATH": os.environ.get("PATH", os.defpath),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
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
    return tree[1].decode("ascii")


def approval_body(repository, project, release, commit, trusted_policy):
    """Bind one intended project and release to a commit and trusted policy epoch."""
    if not all(type(value) is str and RELEASE_NAME.fullmatch(value) for value in (project, release)):
        raise ValueError("invalid project or release name")
    return {
        "project": project,
        "release": release,
        "commit": commit,
        "tree": _commit_tree(repository, commit),
        "network": trusted_policy["network"],
        "genesis_hash": trusted_policy["genesis_hash"],
        "epoch": trusted_policy["epoch"],
    }


def verify_approval(repository, project, release, commit, trusted_policy, envelope):
    """Authorize the pinned commit using independently authenticated ledger policy state."""
    if type(envelope) is not dict or envelope.keys() != {"body", "signatures"}:
        return False
    expected = approval_body(repository, project, release, commit, trusted_policy)
    if type(envelope["body"]) is not dict or codec.canonical(expected) != codec.canonical(envelope["body"]):
        return False
    return crypto.verify(
        trusted_policy["council"], codec.message(APPROVAL, expected), envelope["signatures"],
        allowed=trusted_policy["active"], threshold=2,
    )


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
        council, signers = crypto.generate()
        state = ledger.genesis_state({
            "network": "cryptogenesis-git-approval-fixture",
            "validators": {f"validator-{index}": crypto.generate()[0] for index in range(1, 5)},
            "council": council,
            "accounts": {},
        })
        project, release = "cryptogenesis/reference", "v1"
        body = approval_body(repository, project, release, first, state)
        retired = crypto.ALGORITHMS[0]
        survivors = [algorithm for algorithm in state["active"] if algorithm != retired]

        def signed(approval, algorithms):
            return {
                "body": approval,
                "signatures": crypto.sign(signers, codec.message(APPROVAL, approval), algorithms),
            }

        one_family = signed(body, [retired])
        original = signed(body, state["active"][:2])
        retirement = {
            "kind": "retire", "network": state["network"], "genesis_hash": state["genesis_hash"],
            "epoch": state["epoch"], "nonce": 0, "algorithm": retired,
        }
        updated = ledger.transition(state, {
            "body": retirement,
            "signatures": crypto.sign(signers, ledger.tx_message(retirement), survivors),
        })
        new_body = approval_body(repository, project, release, first, updated)
        after = signed(new_body, survivors)
        checks = {
            "single_family_rejected": not verify_approval(repository, project, release, first, state, one_family),
            "two_families_accepted": verify_approval(repository, project, release, first, state, original),
            "different_commit_rejected": not verify_approval(repository, project, release, second, state, original),
            "different_release_rejected": not verify_approval(repository, project, "v2", first, state, original),
            "old_epoch_rejected": not verify_approval(repository, project, release, first, updated, original),
            "retired_family_rejected": not verify_approval(
                repository, project, release, first, updated, signed(new_body, (retired, survivors[0]))
            ),
            "survivors_accepted": verify_approval(repository, project, release, first, updated, after),
        }
    return {
        "git_format": "sha256", "commit": first, "alternate_commit": second,
        "final_epoch": updated["epoch"], "active": updated["active"],
        "checks": checks, "passed": all(checks.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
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
