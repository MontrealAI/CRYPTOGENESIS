"""Replay the frozen ERC-1155 evidence using an installed CRYPTOGENESIS package."""

from importlib import import_module, metadata
from pathlib import Path
from runpy import run_path
import sys


def main():
    harness = Path(__file__).resolve().parent
    source = (harness / "source").resolve()
    try:
        distribution = metadata.distribution("cryptogenesis-omega")
    except metadata.PackageNotFoundError as exc:
        raise SystemExit("Install the authenticated CRYPTOGENESIS wheel before replay") from exc
    installed = Path(distribution.locate_file("")).resolve()
    if installed.is_relative_to(source):
        raise SystemExit("Use a CRYPTOGENESIS installation outside the pinned source checkout")

    # The frozen driver adds the source checkout to sys.path. Load the installed
    # packages first so all of their child modules come from the installation.
    for name in ("cryptogenesis", "qualification", "sovereign_compute"):
        expected = (installed / name).resolve()
        paths = tuple(Path(path).resolve() for path in import_module(name).__path__)
        if paths != (expected,) or expected.is_relative_to(source):
            raise SystemExit(f"{name} is outside the installed CRYPTOGENESIS distribution")

    driver = harness / "native_port.py"
    sys.argv = [str(driver), "verify", *sys.argv[1:]]
    run_path(str(driver), run_name="__main__")


if __name__ == "__main__":
    main()
