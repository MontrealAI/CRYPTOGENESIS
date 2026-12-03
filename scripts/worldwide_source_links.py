"""Resolve worldwide guide links to matching objects in immutable Git source snapshots."""

import hashlib
import os
import re
import subprocess
from urllib.parse import quote, unquote, urlsplit

REPOSITORY = "https://github.com/MontrealAI/CRYPTOGENESIS"


def mutable_repository_path(url):
    parts = urlsplit(url)
    if parts.scheme != "https":
        return None
    if parts.netloc == "github.com":
        match = re.fullmatch(
            r"/MontrealAI/CRYPTOGENESIS/(?:blob|tree|raw)/(?:main|master|HEAD)/(.+)",
            parts.path,
            re.IGNORECASE,
        )
    elif parts.netloc == "raw.githubusercontent.com":
        match = re.fullmatch(
            r"/MontrealAI/CRYPTOGENESIS/(?:main|master|HEAD)/(.+)", parts.path, re.IGNORECASE
        )
    else:
        return None
    return (unquote(match[1]), parts.fragment) if match else None


class SourceLinks:
    def __init__(self, root, checkpoint, historical):
        self.root = root
        self.trees = {}
        for revision in dict.fromkeys((checkpoint, historical)):
            if not re.fullmatch("[0-9a-f]{40}", revision):
                raise ValueError("an immutable source checkpoint needs its full 40-character Git commit")
            kind = subprocess.run(
                ["git", "-C", str(root), "cat-file", "-t", revision], check=False, capture_output=True
            )
            if kind.returncode or kind.stdout.strip() != b"commit":
                raise ValueError(
                    f"missing immutable source commit {revision}; fetch that exact commit into the source clone"
                )
            cmd = ["git", "-C", str(root), "ls-tree", "-r", "-t", "-z", revision]
            result = subprocess.run(cmd, check=False, capture_output=True)
            if result.returncode:
                raise ValueError(
                    f"missing immutable source tree {revision}; fetch that exact commit into the source clone"
                )
            entries = {}
            for row in result.stdout.split(b"\0"):
                if row:
                    meta, name = row.split(b"\t", 1)
                    _, kind, oid = meta.decode("ascii").split()
                    entries[os.fsdecode(name)] = (kind, oid)
            self.trees[revision] = entries

    def blob(self, path):
        if path.is_symlink():
            data = os.fsencode(os.readlink(path))
        else:
            data = path.read_bytes()
        return hashlib.sha1(
            b"blob " + str(len(data)).encode("ascii") + b"\0" + data, usedforsecurity=False
        ).hexdigest()

    def directory_matches(self, revision, path):
        # Compare the tracked subtree; working files outside Git are never published by these links.
        result = subprocess.run(
            [
                "git",
                "-C",
                str(self.root),
                "diff",
                "--quiet",
                "--no-ext-diff",
                "--no-textconv",
                revision,
                "--",
                path,
            ],
            check=False,
        )
        if result.returncode not in (0, 1):
            raise ValueError(f"cannot compare tracked source directory {path} with {revision}")
        return result.returncode == 0

    def url(self, path, referring_source):
        relative = path.relative_to(self.root).as_posix()
        source_name = referring_source.relative_to(self.root).as_posix()
        for revision, tree in self.trees.items():
            entry = tree.get(relative)
            if entry is None:
                continue
            kind, oid = entry
            if path.is_file() or path.is_symlink():
                matches = kind == "blob" and self.blob(path) == oid
            elif path.is_dir():
                matches = kind == "tree" and self.directory_matches(revision, relative)
            else:
                # A removed target can be referenced by the exact document that originally linked to it.
                matches = referring_source.is_file() and tree.get(source_name) == (
                    "blob",
                    self.blob(referring_source),
                )
            if matches:
                return f"{REPOSITORY}/{kind}/{revision}/{quote(relative)}"
        raise ValueError(
            f"no immutable source object matches {relative} (linked from {source_name}); record a checkpoint containing those exact inputs"
        )
