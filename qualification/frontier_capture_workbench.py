"""Build and verify the source-pinned FRONTIER workbench distributed with the sovereign RC."""

from argparse import ArgumentParser
from hashlib import file_digest, sha256
from pathlib import Path, PurePosixPath
from shutil import copyfile
import stat
from subprocess import PIPE, run
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import json
import re
import sys


LOCK = Path(__file__).with_name("frontier_capture_workbench.json")
REPOSITORY = "https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab.git"
SCOPE = "products/alpha-genesis-harness"
BASE = "ALPHA_GENESIS_HARNESS_0.3.0"
ASSET = "frontier-capture-workbench.zip"
EXTRA = ("products/frontier-member-tools/inventor/relational.py", "docs/research/frontier-omega-alpha/endpoint-screen.mjs")
IDENTITY = re.compile(r"[0-9a-f]{40}")
HASH = re.compile(r"[0-9a-f]{64}")


def pinned():
    lock = json.loads(LOCK.read_bytes())
    if (set(lock) != {"source", "tree", "repository", "scope", "manifest_sha256"} or lock["repository"] != REPOSITORY
            or lock["scope"] != SCOPE or not all(IDENTITY.fullmatch(lock[name]) for name in ("source", "tree"))
            or not HASH.fullmatch(lock["manifest_sha256"])):
        raise ValueError("protected workbench package needs the reviewed source and product tree")
    return lock


def verify(archive):
    lock = pinned()
    archive = archive.resolve(strict=True)
    if not archive.is_file() or not 1 <= archive.stat().st_size < 300_000_000:
        raise ValueError("workbench archive is outside the reviewed package profile")
    with archive.open("rb") as source, ZipFile(source) as bundle:
        index = bundle.infolist()
        if (not 1 <= len(index) <= 4096 or len({item.filename for item in index}) != len(index)
                or sum(item.file_size for item in index) >= 300_000_000
                or any(item.flag_bits & 1 or item.is_dir() or item.file_size > 30_000_000
                       or stat.S_IFMT(item.external_attr >> 16) != stat.S_IFREG for item in index)):
            raise ValueError("unexpected members in the source-bound workbench archive")
        manifest_path = BASE + "/RELEASE-MANIFEST.json"
        if bundle.getinfo(manifest_path).file_size > 2_000_000:
            raise ValueError("source manifest exceeds the supported bound")
        manifest_data = bundle.read(manifest_path)
        if sha256(manifest_data).hexdigest() != lock["manifest_sha256"]:
            raise ValueError("the companion manifest differs from the reviewed source manifest")
        manifest = json.loads(manifest_data)
        if (manifest["source_revision"], manifest["source_product_tree"], manifest["source_scope"]) != (
                lock["source"], lock["tree"], SCOPE) or manifest["source_matches_commit"] is not True:
            raise ValueError("the workbench does not identify the independently reviewed public source")
        names = {row["path"] for row in manifest["files"]}
        if not {"app/frontier-capture.html", "app/frontier-capture.js", "bridge/frontier_capture.py", "docs/FRONTIER-CAPTURE.md"} <= names:
            raise ValueError("the companion package lacks the released participant path")
        if len(names) != len(manifest["files"]) or {BASE + "/" + name for name in names} | {manifest_path} != set(bundle.namelist()):
            raise ValueError("archive inventory differs from the reviewed manifest")
        for row in manifest["files"]:
            name = row["path"]
            path = PurePosixPath(name)
            if path.is_absolute() or path.as_posix() != name or ".." in path.parts or "\\" in name:
                raise ValueError("unsafe companion resource path")
            member = bundle.getinfo(BASE + "/" + name)
            with bundle.open(member) as data:
                if member.file_size != row["bytes"] or file_digest(data, "sha256").hexdigest() != row["sha256"]:
                    raise ValueError("companion resource differs from the reviewed source")
        source.seek(0)
        checksum = file_digest(source, "sha256").hexdigest()
    return {"source": lock["source"], "source_product_tree": lock["tree"], "archive_sha256": checksum,
            "member_count": len(names), "profile": "source-bound loopback companion"}


def build(output):
    lock = pinned()
    output.mkdir()
    target = output / ASSET
    with TemporaryDirectory(prefix="pfc-corresponding-source-") as temp:
        repo = Path(temp)

        def git(*arguments):
            return run(["git", "-C", str(repo), *arguments], check=True, timeout=150, stdout=PIPE).stdout.decode().strip()

        git("init", "--quiet")
        git("remote", "add", "origin", REPOSITORY)
        git("config", "remote.origin.promisor", "true")
        git("config", "remote.origin.partialclonefilter", "blob:none")
        git("sparse-checkout", "init", "--no-cone")
        git("sparse-checkout", "set", "/" + SCOPE + "/", *("/" + name for name in EXTRA))
        git("fetch", "--depth=1", "--filter=blob:none", "origin", lock["source"])
        git("checkout", "--detach", lock["source"])
        if git("rev-parse", "HEAD") != lock["source"] or git("rev-parse", "HEAD:" + SCOPE) != lock["tree"]:
            raise ValueError("workbench producer differs from the separately reviewed source")
        result = run([sys.executable, "-IB", str(repo / SCOPE / "scripts/package_release.py"), "build",
                      "--output", str(repo / "release"), "--source-revision", lock["source"]],
                     capture_output=True, check=True, timeout=180)
        filename = Path(json.loads(result.stdout)["archive"])
        copyfile(filename, target)
    return verify(target)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "verify"))
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    result = build(args.path) if args.action == "build" else verify(args.path)
    print(json.dumps(result, sort_keys=True))
