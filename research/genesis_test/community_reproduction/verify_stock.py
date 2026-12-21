"""Compare both copies of every original Python module with the pinned Git tree."""
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

repo, kit = map(Path, sys.argv[1:])
source = "f1451c5747db481977bc0b1bf2aac89130108ad7"
tree = "aec0f1238818588b9dffd60c5611fb7d378798bd"


def git(*args, **kwargs):
    return subprocess.check_output(["git", "-C", str(repo), *args], **kwargs)


manifest = json.loads((kit / "MANIFEST.json").read_bytes())
if (manifest["source"] != source or manifest["tree"] != tree or
        git("rev-parse", source + "^{tree}").decode().strip() != tree):
    raise SystemExit("Stock source revision or tree mismatch")

# Same two desktop trial exclusions as the #295 native_runtime/stage.py recipe.
skip = {"qualification/sovereign_key_recovery/desktop_trial/" + name + ".py"
        for name in ("botan_interop", "graphical")}
objects = {}
for entry in git("ls-tree", "-rz", source, "--", "cryptogenesis",
                 "qualification", "sovereign_compute").split(b"\0"):
    if not entry.endswith(b".py"):
        continue
    meta, name = entry.decode().split("\t", 1)
    if name not in skip:
        objects[name] = meta.split()[2]

root = (kit / "candidate/baseline").resolve()
files = sorted(str(p.relative_to(root)) for p in root.rglob("*.py"))
if len(files) != 770 or files != sorted(objects):
    raise SystemExit("Native module inventory mismatch")
paths = "".join(str(root / name) + "\n" for name in files)
ids = git("hash-object", "--no-filters", "--stdin-paths", input=paths.encode())
if ids.decode().splitlines() != [objects[name] for name in files]:
    raise SystemExit("Installed modules differ from original Git blobs")
with ZipFile(kit / "candidate/web/core.zip") as web:
    if sorted(web.namelist()) != files or any(
            web.read(name) != (root / name).read_bytes() for name in files):
        raise SystemExit("Browser core differs from installed modules")
print("PASS original Git objects / installed modules / browser core 770 of 770")
