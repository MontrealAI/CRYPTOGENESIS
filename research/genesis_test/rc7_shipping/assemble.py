"""Assemble the four pinned offline TEST inputs. Do not package any other staging files."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
import runpy
from zipfile import ZipFile, ZipInfo, ZIP_STORED

HERE = Path(__file__).resolve().parent
KIT = "SOVEREIGN-OMEGA-NODE-WALLET-8.8.8rc7-UNSIGNED-TEST.zip"


def assemble(stage, rev, output):
    policy = runpy.run_path(str(HERE / "install.py"))
    require, read = policy["require"], policy["read"]
    require(re.fullmatch("[0-9a-f]{40}", rev), "full Git commit required")
    require(stage.is_absolute() and output.is_absolute(), "absolute paths required")
    stage = stage.resolve(strict=True)
    require(not output.is_symlink(), "linked output directory")
    files = {name: read(HERE, name) for name in policy["TOOLS"]}
    files["SOURCE"] = (rev + "\n").encode("ascii")
    for name in policy["PINS"]:
        original = name.replace("SOVEREIGN-WALLET-", "SOVEREIGN-WALLET-" + rev[:12] + "-")
        files[name] = read(stage, original)
    policy["verify"](files, rev)
    files["SHA256SUMS"] = policy["manifest"](files)
    output.mkdir(mode=0o700, exist_ok=True)
    require(not any(output.iterdir()), "use a new or empty output directory")
    target = output / KIT
    with ZipFile(target, "x", compression=ZIP_STORED) as archive:
        for name, data in sorted(files.items()):
            info = ZipInfo(name, date_time=(2024, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100600 << 16
            info.compress_type = ZIP_STORED
            archive.writestr(info, data)
    with ZipFile(target) as archive:
        require(archive.namelist() == sorted(files) and all(archive.read(n) == b for n,b in files.items()),
                "archive readback")
    line = f"{sha256(target.read_bytes()).hexdigest()}  {KIT}\n"
    with (output / (KIT + ".sha256")).open("xb") as stream:
        stream.write(line.encode("ascii"))
    print(line, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("rev")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    assemble(args.stage, args.rev, args.output)
