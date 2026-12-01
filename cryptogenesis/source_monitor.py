"""Poll fixed public sources and atomically advance one advisory observation cursor."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
from functools import partial
import json
import os
from pathlib import Path
import stat
import tempfile

from .codec import canonical, loads
from .public_observations import SOURCE_SCHEMA, fetch_public_source, observe_sources
from .research_storage import HEX, directory, read_bounded, retain, retained

CURSOR_SCHEMA = "cryptogenesis.research.source-cursor.v1"
ADVISORY_SCHEMA = "cryptogenesis.research.source-review.v1"


class MonitorBusy(ValueError):
    """A cooperating process is already observing sources in this state directory."""


def private_state(path):
    root = directory(Path(path))
    metadata = root.stat()
    if metadata.st_uid != os.getuid() or metadata.st_mode & 0o077:
        raise ValueError("the monitor state must be a private directory owned by the observer")
    return root


@contextmanager
def lock(root):
    flags = os.O_WRONLY | os.O_CREAT | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(root / ".monitor.lock", flags, 0o600)
    try:
        opened = os.fstat(descriptor)
        if not stat.S_ISREG(opened.st_mode) or opened.st_uid != os.getuid() or opened.st_mode & 0o077:
            raise ValueError("the monitor lock must be a protected observer-owned file")
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise MonitorBusy("another observer run already holds the lock") from error
        yield
    finally:
        os.close(descriptor)


def save_cursor(root, data):
    cursor = root / "cursor.json"
    if cursor.is_symlink():
        raise ValueError("the monitor cursor cannot be a symbolic link")
    fd, temporary = tempfile.mkstemp(prefix=".cursor-", dir=root)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(canonical(data))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, cursor)
        descriptor = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    finally:
        Path(temporary).unlink(missing_ok=True)


def checked_receipt(root, receipt):
    observation = retained(root / "source-observations", receipt)
    if (
        type(observation) is not dict or observation.get("schema") != SOURCE_SCHEMA
        or type(observation.get("sources")) is not dict
    ):
        raise ValueError("cursor does not refer to a source observation")
    return observation


def load_cursor(root):
    try:
        cursor = loads(read_bounded(root / "cursor.json", 4096))
    except FileNotFoundError:
        return None
    if (type(cursor) is not dict or set(cursor) != {"schema", "observation", "latest_advisory"}
            or cursor["schema"] != CURSOR_SCHEMA):
        raise ValueError("invalid source-monitor cursor")
    checked_receipt(root, cursor["observation"])
    previous = cursor["latest_advisory"]
    if previous is not None:
        advisory = retained(root / "advisories", previous)
        if type(advisory) is not dict or advisory.get("schema") != ADVISORY_SCHEMA:
            raise ValueError("cursor does not refer to a source review advisory")
        checked_receipt(root, advisory["observations"]["after"])
    return cursor


def review_advisory(root, result):
    """Derive the advisory from recorded observations without writing to the store."""
    changes = {
        name: {"url": row["url"], "previous_sha256": row["last_observed_sha256"],
               "prior_successful_receipt": row["last_observed_receipt"], "observed_sha256": row["sha256"]}
        for name, row in result["sources"].items() if row["change"] == "review_source_change"
    }
    if not changes:
        return None
    for name, change in changes.items():
        previous = checked_receipt(root, change["prior_successful_receipt"])["sources"].get(name)
        if (type(previous) is not dict or previous.get("status") != "observed"
                or previous.get("url") != change["url"] or previous.get("sha256") != change["previous_sha256"]):
            raise ValueError("a source change no longer has its prior successful evidence")
    return {
        "schema": ADVISORY_SCHEMA, "status": "human-review-required", "approval_authority": False,
        "title": "Review a changed primary source before considering a dependency or portfolio change",
        "observations": {"before": result["prior_receipt"], "after": result["receipt_sha256"]},
        "changed_sources": changes,
        "question": "Does publisher-confirmed content change the deployed dependency inventory or a stated cryptographic assumption?",
        "assumptions": [
            "HTTPS retrieval records response identity and time. A changed hash may come from formatting or site infrastructure.",
            "Source bytes are never executed or treated as instructions. Dependencies and standards require separate human review.",
        ],
        "acceptance": [
            "Verify the published revision directly and document affected versions, platforms and security assumptions.",
            "Test the current dependency and candidate fix under identical signed histories, known-answer vectors and archive-policy checks.",
            "Retain adverse evidence and resolve any state or verdict mismatch before requesting independent review.",
        ],
        "reproduce": ["python", "-m", "cryptogenesis.source_monitor", "--state", "OBSERVER_STATE",
                      "--show-observation", result["receipt_sha256"]],
        "deployment": "No automatic protocol change or production deployment is authorized.",
    }


def make_advisory(root, result):
    proposal = review_advisory(root, result)
    return retain(root / "advisories", proposal) if proposal else None


def poll(state, *, initial_receipt=None, fetch=fetch_public_source):
    root = private_state(state)
    with lock(root):
        cursor = load_cursor(root)
        if cursor is not None and initial_receipt is not None:
            raise ValueError("an established monitor cannot be reset to a supplied receipt")
        previous = cursor["observation"] if cursor else initial_receipt
        if previous is not None:
            checked_receipt(root, previous)
        observation = observe_sources(root, previous, fetch=fetch)
        new_advisory = make_advisory(root, observation)
        latest = new_advisory or (cursor["latest_advisory"] if cursor else None)
        save_cursor(root, {"schema": CURSOR_SCHEMA, "observation": observation["receipt_sha256"],
                           "latest_advisory": latest})
        return {
            "status": "observed" if any(row["status"] == "observed" for row in observation["sources"].values())
                      else "all-sources-unavailable",
            "observation": observation["receipt_sha256"], "previous_observation": previous,
            "advisory": new_advisory, "latest_advisory": latest,
            "source_outcomes": {name: row["change"] for name, row in observation["sources"].items()},
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--loopback-proxy-port", type=int, metavar="PORT",
                        help="use an operator-designated local HTTPS CONNECT proxy for the fixed public sources")
    commands = parser.add_mutually_exclusive_group()
    commands.add_argument("--initial-receipt", metavar="SHA256", help="adopt an existing observation only on first run")
    commands.add_argument("--show-observation", metavar="SHA256")
    commands.add_argument("--show-advisory", metavar="SHA256")
    options = parser.parse_args(argv)
    try:
        if options.show_observation:
            result = checked_receipt(private_state(options.state), options.show_observation)
        elif options.show_advisory:
            result = retained(private_state(options.state) / "advisories", options.show_advisory)
            if type(result) is not dict or result.get("schema") != ADVISORY_SCHEMA:
                raise ValueError("the identified artifact is not a source review advisory")
        else:
            fetch = partial(fetch_public_source, loopback_proxy_port=options.loopback_proxy_port)
            result = poll(options.state, initial_receipt=options.initial_receipt, fetch=fetch)
    except MonitorBusy:
        result = {"status": "already-running"}
    except (OSError, ValueError) as error:
        parser.exit(1, f"source monitor: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return int(result.get("status") == "all-sources-unavailable")


if __name__ == "__main__":
    raise SystemExit(main())
