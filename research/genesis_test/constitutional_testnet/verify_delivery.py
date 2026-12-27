"""Read the RC7 Actions ZIP offline without extracting or importing its contents.

Use a trusted clean source checkout and externally recorded source and archive
digests. Matching an unsigned review package never grants launch authority.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import stat
from subprocess import check_output
from zipfile import ZipFile

WHEEL = "cryptogenesis_omega_constitutional_test-8.8.8rc7-py3-none-any.whl"
PIN = "cb63469915b3038662802011dc0c5d37512eef1c912ae20e9f3079875c508482"
MEMBERS = (WHEEL, "SOURCE", "TREE", "SOURCE-FILES.sha256", "build.json")


def check(ok, label):
    if not ok:
        raise ValueError(label)


def digest(raw):
    return sha256(raw).hexdigest()


def unique(pairs):
    check(len(dict(pairs)) == len(pairs), "duplicate build field")
    return dict(pairs)


def inventory(root, source):
    # Recompute the restricted operator inventory from Git objects, not
    # arbitrary paths in a downloaded checksum file or local working files.
    def git(*args):
        return check_output(["git", "--no-replace-objects", "-C", root, *args])

    check(git("rev-parse", "HEAD").strip() == source.encode(), "source checkout")
    tree = git("rev-parse", "HEAD^{tree}").strip().decode("ascii")
    entries = git("ls-tree", "-rz", "HEAD", "--", "qualification/test_fleet",
                  "qualification/frontier_resilience", "research/genesis_test").split(b"\0")
    rows = {}
    for item in entries:
        if not item:
            continue
        meta, name = item.split(b"\t", 1)
        if not name.startswith((b"qualification/test_fleet/", b"qualification/frontier_resilience/",
                                b"research/genesis_test/light_")):
            continue
        mode, kind, oid = meta.split()
        check(kind == b"blob" and mode in (b"100644", b"100755"), "inventory member type")
        check(name not in rows and not set(name).intersection(b"\r\n\\"), "inventory name")
        rows[name] = digest(git("cat-file", "blob", oid.decode("ascii"))).encode()
    check(rows, "empty inventory")
    return tree, b"".join(rows[name] + b"  " + name + b"\n" for name in sorted(rows))


def verify(raw, archive_sha256, source, root):
    check(re.fullmatch("[0-9a-f]{40}", source), "source format")
    check(digest(raw) == archive_sha256, "archive checksum")
    with ZipFile(BytesIO(raw)) as archive:
        check(sorted(archive.namelist()) == sorted((*MEMBERS, "SHA256SUMS")), "archive members")
        for item in archive.infolist():
            check(stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG), "archive member type")
        files = {name: archive.read(name) for name in archive.namelist()}
    wheel = files[WHEEL]
    check(len(wheel) == 3324131 and digest(wheel) == PIN, "observer bytes")
    check(files["SOURCE"] == (source+"\n").encode(), "source record")
    tree, manifest = inventory(root, source)
    check(files["TREE"] == (tree+"\n").encode(), "tree record")
    check(files["SOURCE-FILES.sha256"] == manifest, "operator inventory")
    check(files["SHA256SUMS"] == checksums(files), "manifest bytes")
    row = json.loads(files["build.json"], object_pairs_hook=unique)
    expected = dict(authority="NONE", bytes=len(wheel), commit=source, tree=tree,
                    file=WHEEL, sha256=PIN, epoch="1704067200", pip="26.3",
                    setuptools="84.2.1", profile="constitutional-TEST-only")
    check(isinstance(row, dict) and set(row) == set(expected) | {"python"} and
          all(type(row[k]) is type(v) and row[k] == v for k,v in expected.items()) and
          isinstance(row["python"], str) and row["python"].startswith("3.12.16 "), "build record")
    return dict(source=source, tree=tree, archive_sha256=archive_sha256, wheel_sha256=PIN,
                inventory_files=manifest.count(b"\n"), manifest_sha256=digest(files["SHA256SUMS"]),
                authority="NONE", scope="offline TEST observer")


def checksums(files):
    return "".join(f"{digest(files[name])}  {name}\n" for name in MEMBERS).encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--source", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--checkout", type=Path, default=Path(__file__).resolve().parents[3])
    args = parser.parse_args()
    print(json.dumps(verify(args.archive.read_bytes(), args.sha256, args.source, args.checkout), sort_keys=True))
