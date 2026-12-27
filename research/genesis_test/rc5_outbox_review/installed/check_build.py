"""Rebuild independently, verify every RECORD entry and require stale-input refusal."""
from base64 import urlsafe_b64encode
import csv
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from build import FILENAME, INFO, PACKAGE, PIN

EXPECTED = "d033e752f7bb3581d79448738fb9122382313dd9ab33cba9d11b4aa6e7f4f947"
BUILDER = Path(__file__).resolve().with_name("build.py")


def check(wheel, destination):
    def build(source, directory, mask):
        return subprocess.run([sys.executable, "-ISB", str(BUILDER), str(source), str(directory)],
                              capture_output=True, timeout=60, umask=mask)

    assert sha256(wheel.read_bytes()).hexdigest() == PIN
    with TemporaryDirectory() as folder:
        root = Path(folder)
        results = []
        for mask in (0o022, 0o077):
            path = root / str(mask)
            build(wheel, path, mask).check_returncode()
            assert list(path.iterdir()) == [path / FILENAME]
            content = (path / FILENAME).read_bytes()
            assert sha256(content).hexdigest() == EXPECTED
            results.append(content)
        assert results[0] == results[1]
        with ZipFile(BytesIO(content)) as archive:
            names = archive.namelist()
            assert len(names) == len(set(names)) == 12
            assert all(n.split("/")[0] in {PACKAGE, INFO} for n in names)
            record = INFO + "/RECORD"
            rows = list(csv.reader(archive.read(record).decode().splitlines()))
            assert len(rows) == len(names) and sorted(row[0] for row in rows) == sorted(names)
            for name, digest, length in rows:
                if name == record:
                    assert digest == length == ""
                else:
                    raw = archive.read(name)
                    assert len(raw) == int(length)
                    assert digest == "sha256=" + urlsafe_b64encode(sha256(raw).digest()).decode().rstrip("=")
        altered = root / "different.whl"
        altered.write_bytes(wheel.read_bytes() + b"\n")
        result = build(altered, root / "reject", 0o077)
        assert result.returncode and b"Unrecognized RC5 TEST build input" in result.stderr
        assert not (root / "reject").exists()
        assert build(wheel, path, 0o077).returncode and (path / FILENAME).read_bytes() == content
    destination.mkdir(mode=0o700)
    with (destination / FILENAME).open("xb") as f:
        f.write(content)
    print("PASS two offline builds, 12 verified wheel members, changed input and overwrite refused", EXPECTED)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    check(Path(sys.argv[1]).absolute(), Path(sys.argv[2]).absolute())
