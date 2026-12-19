"""Exact-input C1 builder regression; no private inputs, network use or listener."""
from hashlib import sha256
from pathlib import Path
from subprocess import run
from sys import argv, executable
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import os
import shutil


def call(source, target, expected):
    result = run([executable, "-IB", str(source), str(target)], capture_output=True,
                 text=True, timeout=10)
    assert (result.returncode == 0) == expected, (result.stdout, result.stderr)
    return result


product = Path(argv[1]).resolve()
with TemporaryDirectory(prefix="c1-builder-test-") as work:
    root = Path(work)
    shutil.copytree(product, root/"product")
    src = root/"product"/"c1"
    stage = src/"stage.py"
    out = root/"output"
    out.mkdir()
    one, two, broken = (out/name for name in ("one.pyz", "two.pyz", "broken.pyz"))
    call(stage, one, True)
    call(stage, two, True)
    assert one.read_bytes() == two.read_bytes()
    with ZipFile(one) as archive:
        assert archive.testzip() is None
        assert archive.read("__main__.py") == stage.read_bytes()
    digest = sha256(one.read_bytes()).hexdigest()
    result = call(stage, one, False)
    assert "FileExistsError" in result.stderr, result.stderr
    assert sha256(one.read_bytes()).hexdigest() == digest
    link = out/"no-overwrite-link.pyz"
    link.symlink_to(one.name)
    result = call(stage, link, False)
    assert "FileExistsError" in result.stderr and link.is_symlink()
    assert sha256(one.read_bytes()).hexdigest() == digest
    (src/"README.md").unlink()  # fail late, after most ZIP members were already written
    result = call(stage, broken, False)
    assert "FileNotFoundError" in result.stderr and not broken.exists(), result.stderr
    assert {p.name for p in out.iterdir()} == {one.name, two.name, link.name}
    print(digest, "PASS: exact replicas identical; no overwrite of file/symlink; late error leaves no visible artifact or work directory")
