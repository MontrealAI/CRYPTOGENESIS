"""Compare the consumed standalone wallet tree to its producer wheel and Git inputs."""
from argparse import ArgumentParser
from base64 import urlsafe_b64encode
import csv
from io import StringIO
from email.parser import BytesParser
from hashlib import sha1, sha256
import json
from pathlib import Path
import subprocess
import tomllib
from zipfile import ZipFile


def git_files(revision):
    raw = subprocess.check_output(["git", "ls-tree", "-rz", revision])
    files = {}
    for row in raw.rstrip(b"\0").split(b"\0"):
        info, name = row.split(b"\t", 1)
        mode, kind, oid = info.split()
        if kind == b"blob" and mode in (b"100644", b"100755"):
            files[name.decode()] = oid.decode()
    return files


def check_record(z, info):
    record = info + "RECORD"
    rows = csv.reader(StringIO(z.read(record).decode("utf-8"), newline=""), strict=True)
    pending = set(z.namelist())
    for name, digest, size in rows:
        if name not in pending:
            raise ValueError("unexpected or repeated RECORD row")
        pending.remove(name)
        if name == record:
            expected = ("", "")
        else:
            data = z.read(name)
            token = urlsafe_b64encode(sha256(data).digest()).decode("ascii").rstrip("=")
            expected = ("sha256=" + token, str(len(data)))
        if (digest, size) != expected:
            raise ValueError("incorrect RECORD digest or size: " + name)
    if pending:
        raise ValueError("incomplete RECORD")


def check_windows(root, archive, source, sources, *, rendered=None):
    """Bind the consumed installation to the retained ZIP and tracked non-wheel inputs."""
    if root.is_symlink() or root.is_junction() or not root.is_dir():
        raise ValueError("invalid installation root")
    raw = (root / "install.json").read_bytes()
    manifest = json.loads(raw)
    if (manifest["source_commit"] != source
            or manifest["schema"] != "cryptogenesis.wallet.windows-install.v1"):
        raise ValueError("wrong Windows installation identity")
    prefix = "SOVEREIGN-WALLET/"
    files = manifest["files"]
    installed = set()
    for path in root.rglob("*"):
        if path.is_symlink() or path.is_junction():
            raise ValueError("unexpected installed link")
        if not path.is_dir():
            installed.add(path.relative_to(root).as_posix())
    if installed != set(files) | {"install.json"} or "install.json" in files:
        raise ValueError("installation membership differs from manifest")
    with ZipFile(archive) as package:
        expected = {prefix + name for name in files} | {prefix + "install.json"}
        if (len(package.namelist()) != len(files) + 1 or set(package.namelist()) != expected
                or package.read(prefix + "install.json") != raw):
            raise ValueError("package and installation manifests differ")
        for name, digest in files.items():
            if (sha256(package.read(prefix + name)).hexdigest() != digest
                    or sha256((root / name).read_bytes()).hexdigest() != digest):
                raise ValueError("package and installation differ: " + name)
    tracked = {"install.py": "deploy/wallet-windows-install.py", "launch.py": "deploy/wallet-windows-launcher.py"}
    for guide in ("WALLET-EN.md", "WALLET-FR.md", "WALLET-BACKUP-AND-HANDOFF.md",
                  "WALLET-KEY-RC13.md", "WALLET-LICENCE.md"):
        tracked[guide] = "docs/" + guide
    for name, original in tracked.items():
        data = (root / name).read_bytes()
        oid = sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()
        if rendered is not None and name in ("WALLET-EN.md", "WALLET-FR.md"):
            if name not in files or rendered.get(name) != data:
                raise ValueError("installed guide differs from pinned rendering: " + name)
            continue
        if name not in files or sources.get(original) != oid:
            raise ValueError("installer or guide differs from Git: " + name)
    return dict(archive_sha256=sha256(archive.read_bytes()).hexdigest(),
                manifest_files=len(files), tracked_extras=len(tracked))


def check(folder, wheel, version, sources):
    if not folder.is_dir() or folder.is_symlink() or folder.is_junction():
        raise ValueError("invalid installed wallet root")
    seen = set()
    for path in folder.rglob("*"):
        if path.is_symlink() or path.is_junction():
            raise ValueError("unexpected link")
        if not path.is_dir():
            if not path.is_file():
                raise ValueError("unexpected installed entry")
            seen.add(path.relative_to(folder).as_posix())
    info = f"cryptogenesis_omega-{version}.dist-info/"
    pieces = {}
    with ZipFile(wheel) as z:
        if set(z.namelist()) != seen or len(z.namelist()) != len(seen):
            raise ValueError("wheel and installation membership differ")
        meta = BytesParser().parsebytes(z.read(info + "METADATA"))
        if (meta.get_all("Name") != ["cryptogenesis-omega"] or meta.get_all("Version") != [version]
                or not {info + f for f in ("WHEEL", "RECORD", "entry_points.txt")} <= seen):
            raise ValueError("unexpected distribution metadata")
        check_record(z, info)
        for name in sorted(seen):
            data = z.read(name)
            if (folder / name).read_bytes() != data:
                raise ValueError("installed bytes differ from wheel: " + name)
            if not name.startswith(info):
                original = "distribution/" + name if name == "cryptogenesis/__init__.py" else name
                oid = sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()
                if sources.get(original) != oid:
                    raise ValueError("wheel payload differs from Git: " + name)
                pieces[name] = sha256(data).hexdigest()
    if not {"cryptogenesis/__init__.py", "cryptogenesis/wallet_web/wallet.js",
            "qualification/formal/signer-cases.txt"} <= pieces.keys():
        raise ValueError("mandatory wallet or recovery input missing")
    digest = sha256(json.dumps(pieces, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return dict(installed_files=len(seen), source_files=len(pieces), payload_sha256=digest,
                version=version, wheel_sha256=sha256(wheel.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("installed", type=Path)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("source")
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    current = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if current != args.source:
        raise ValueError("selected source changed")
    project = tomllib.loads(subprocess.check_output(["git", "show", current + ":pyproject.toml"]).decode())["project"]
    sources = git_files(current)
    data = check(args.installed / "wallet", args.wheel, project["version"], sources)
    # Render from the exact Git blobs, independent of checkout line endings.
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from qualification.wallet_package import render_guide
    rendered = {}
    for name in ("WALLET-EN.md", "WALLET-FR.md"):
        raw = subprocess.check_output(["git", "cat-file", "blob", sources["docs/" + name]])
        rendered[name] = render_guide(name, raw, current, project["version"])
    data.update(check_windows(args.installed, args.archive, current, sources, rendered=rendered))
    data["tree"] = subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], text=True).strip()
    print(json.dumps(dict(source=current, **data), sort_keys=True))
