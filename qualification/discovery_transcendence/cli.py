"""Read-only entry point for independently pinned discovery evidence."""

import argparse
from pathlib import Path
import sqlite3
import sys

from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.research_storage import read_bounded
from sovereign_compute.isolated_vm import WorkerUnavailable

from . import contract as api
from .registry import Registry


def read(path):
    return loads(read_bounded(Path(path), MAX_BYTES))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path, help="path to the discovery SQLite archive")
    parser.add_argument("--trust", type=Path, required=True, help="independently retained public policy and head")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--query", type=Path, help="re-execute the call in this JSON document")
    actions.add_argument("--engine", help="show the descriptor and state of an exact engine pin")
    actions.add_argument("--events", action="store_true", help="stream verified lifecycle events as JSON lines")
    parser.add_argument("--at", help="select an authenticated historical checkpoint in the trusted archive")
    options = parser.parse_args(argv)
    try:
        trusted = read(options.trust)
        api.fields(trusted, "policy head", "trusted archive")
        with Registry(options.journal, trusted["policy"], trusted_head=trusted["head"], readonly=True) as archive:
            if options.at is None or options.at == archive.head:
                render(archive, options)
            else:
                # Keep the historical read in the authenticated chain even if another local process
                # appends or replaces the working file between independent reads.
                if not any(record["pin"] == options.at for record in archive.events()):
                    raise api.DiscoveryError("checkpoint is outside the trusted archive")
                with Registry(options.journal, trusted["policy"], at=options.at, readonly=True) as past:
                    render(past, options)
    except (OSError, ValueError, sqlite3.Error, WorkerUnavailable) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


def render(archive, options):
    if options.events:
        for record in archive.events():
            print(canonical(record).decode("ascii"))
        return
    if options.query is not None:
        result = archive.execute(read(options.query))
    elif options.engine is not None:
        result = archive.describe(options.engine)
    else:
        result = {"status": "VERIFIED", "policy": archive.policy, "head": archive.head, "events": archive.height}
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    sys.exit(main())
