"""Build a Linux repair from the byte-exact RC7 unsigned offline TEST kit."""
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import sys
from zipfile import ZipFile

BASE = "460cdcaead57d310e65ea8651ba21573a489d888ba2a394d756e4f082443e1fc"
EXPECTED = "0c22b91841a9b5d1b93a25bd8e946a23e5c5f1faf26bb7b8e255fce07d540516"
KIT = "SOVEREIGN-OMEGA-NODE-WALLET-8.8.8rc7-Linux-fix1-UNSIGNED-TEST.zip"
SOURCE = "629ff7ea3f0a60fb6fbcefb4d3803de4ae0be136"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def build(original, output):
    data = original.read_bytes()
    require(sha256(data).hexdigest() == BASE, "Expected the original RC7 offline TEST ZIP")
    buf = BytesIO()
    with ZipFile(BytesIO(data)) as old:
        names = old.namelist()
        require(len(names) == len(set(names)) == 9, "Archive inventory")
        items = {key: old.read(key) for key in names}
        require(items["SOURCE"] == (SOURCE + "\n").encode(), "Source mismatch")
        items["install.py"] = Path(__file__).with_name("install.py").read_bytes()
        items["SHA256SUMS"] = "".join(f"{sha256(items[n]).hexdigest()}  {n}\n" for n in sorted(items)
                                       if n != "SHA256SUMS").encode("ascii")
        with ZipFile(buf, "w") as fixed:
            for name in names:
                fixed.writestr(old.getinfo(name), items[name])
        with ZipFile(buf) as check:
            require(check.namelist() == names and all(check.read(k) == items[k] for k in names), "Readback")
    result = buf.getvalue()
    require(sha256(result).hexdigest() == EXPECTED, "Unexpected replacement archive")
    output.mkdir(mode=0o700)
    with (output / KIT).open("xb") as stream:
        stream.write(result)
    (output / (KIT + ".sha256")).write_text(f"{EXPECTED}  {KIT}\n", encoding="ascii")
    print("PASS", EXPECTED, KIT, "only install.py and SHA256SUMS changed")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("python -IB rebuild.py ORIGINAL_ZIP NEW_OUTPUT_DIRECTORY")
    os.umask(0o077)
    build(Path(sys.argv[1]), Path(sys.argv[2]))
