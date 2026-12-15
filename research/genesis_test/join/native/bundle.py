"""Build the identical pinned Python module archive from a checkout or source export."""
import hashlib, sys, zipfile
from pathlib import Path

SOURCE = "e555d866a85fbebf918fcf0761ec62bbf0dba388"
SHA256 = "61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd"
root = Path(sys.argv[1]).resolve()
output = Path("web/core.zip")
skip = {"qualification/sovereign_key_recovery/desktop_trial/"+n+".py" for n in ("botan_interop","graphical")}
with zipfile.ZipFile(output.with_suffix(".part"),"w",zipfile.ZIP_DEFLATED) as z:
    for package in ("qualification","cryptogenesis","sovereign_compute"):
        for path in sorted((root/package).rglob("*.py")):
            name = path.relative_to(root).as_posix()
            if name in skip:
                continue
            info = zipfile.ZipInfo(name)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info,path.read_bytes())
part = output.with_suffix(".part")
if hashlib.sha256(part.read_bytes()).hexdigest()!=SHA256:
    part.unlink()
    raise SystemExit("Core mismatch. Use the pinned tree, CPython 3.12.16 and zlib 1.4")
part.replace(output)
print(SOURCE,SHA256)
