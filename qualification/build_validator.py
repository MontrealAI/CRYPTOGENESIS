"""Build the native Linux validator with the committed Python state machine."""
import argparse
import os
from pathlib import Path
import shlex
import subprocess
import sys
import sysconfig
import tempfile
import zipfile


MAIN = """import sys
usage = "usage: sovereign-validator {doctor|serve --directory DIR|node --directory DIR --validator ID --port N|verify ARCHIVE [OPTIONS]}"
if sys.argv[1:] in (["--help"], ["-h"]):
    print(usage)
    sys.exit(0)
if sys.argv[1:2] == ["serve"]:
    from cryptogenesis.multihost import main
elif sys.argv[1:2] in (["doctor"], ["verify"], ["node"]):
    from cryptogenesis.cli import main
else:
    print(usage, file=sys.stderr)
    sys.exit(2)
raise SystemExit(main())
"""


def git(*args):
    return subprocess.check_output(["git", *args])


def build(output, git_ref="HEAD"):
    if not sys.platform.startswith("linux"):
        raise RuntimeError("the validator ELF build requires Linux")
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    config = Path(sys.executable).parent / f"python{sys.version_info.major}.{sys.version_info.minor}-config"
    embed = subprocess.check_output([str(config), "--embed", "--ldflags"], text=True)
    paths = git("ls-tree", "-r", "--name-only", git_ref, "cryptogenesis").decode().splitlines()
    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        root = Path(temporary)
        source = root / "validator.c"
        exe = root / "validator"
        source.write_bytes(git("show", git_ref + ":deploy/validator-main.c"))
        subprocess.run(["cc", "-O2", "-fPIE", "-pie", "-Wl,-z,relro,-z,now", "-I" + sysconfig.get_path("include"),
                        str(source), "-o", str(exe), *shlex.split(embed)], check=True)
        with zipfile.ZipFile(exe, "a", compression=zipfile.ZIP_STORED) as code:
            def add(name, data):
                info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.external_attr = 0o100644 << 16
                code.writestr(info, data)
            add("__main__.py", MAIN.encode("ascii"))
            for path in sorted(paths):
                if path.endswith(".py"):
                    add(path, git("show", git_ref + ":" + path))
        os.chmod(exe, 0o755)
        os.link(exe, output)
    print(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    build(parser.parse_args().output)
