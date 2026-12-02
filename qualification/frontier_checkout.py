"""Materialize the reviewed public research definitions without installing upstream."""
from pathlib import Path
import subprocess
import sys
import tempfile

from cryptogenesis.frontier_adapter import PINS, UPSTREAM_COMMIT
from cryptogenesis.frontier_research import read_bounded, sha256


def verify(folder):
    for filename, expected in PINS.items():
        if sha256(read_bounded(folder / filename, 4 * 1024 * 1024)) != expected:
            raise ValueError(f"pinned upstream file mismatch: {filename}")


def checkout(destination):
    if destination.exists():
        verify(destination)
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as folder:
        repo = Path(folder) / "source"
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        def git(*args):
            subprocess.run(["git", "-C", str(repo), *args], check=True)
        git("remote", "add", "origin", "https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab.git")
        git("config", "remote.origin.promisor", "true")
        git("config", "remote.origin.partialclonefilter", "blob:none")
        git("sparse-checkout", "init", "--no-cone")
        git("sparse-checkout", "set", *("/" + name for name in PINS))
        git("fetch", "--depth=1", "--filter=blob:none", "origin", UPSTREAM_COMMIT)
        git("checkout", "--detach", UPSTREAM_COMMIT)
        verify(repo)
        repo.rename(destination)


if __name__ == "__main__":
    checkout(Path(sys.argv[1]))
