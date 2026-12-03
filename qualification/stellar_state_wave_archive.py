"""Package or unpack the allowlisted public evidence of the three-wave native campaign."""

from argparse import ArgumentParser
from hashlib import sha256
from os import fsync, link
from pathlib import Path
import re
from shutil import copyfileobj
from tempfile import NamedTemporaryFile, TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from cryptogenesis import wallet
from cryptogenesis.codec import canonical
from qualification.public_evidence import PRIVATE_MATERIAL, _check_native_shard
from qualification.stellar_state_waves import require


META = {
    "genesis.json",
    "head.json",
    "certification.json",
    "balance-proof.json",
    "state-waves.json",
    "snapshot/manifest.json",
}
ENTRY_LIMIT = 64 * 1024 * 1024
TOTAL_LIMIT = 3 * 1024**3
PAGE = re.compile(r"snapshot/pages/[0-9a-f]{96}-[0-9a-f]{96}\.json")
SHARD = re.compile(r"seals/[0-9]{5}\.jsonl\.gz")


def safe_names(names):
    selected = set(names)
    fixed = META | {f"waves/{i}.json" for i in range(1, 4)} | {f"refusals/{i:02}.json" for i in range(1, 9)}
    groups = selected - fixed
    require(
        len(names) == len(selected)
        and fixed <= selected
        and len(selected) <= 30000
        and all(PAGE.fullmatch(n) or SHARD.fullmatch(n) for n in groups),
        "native archive has an invalid public inventory",
    )
    shards = sorted(n for n in groups if SHARD.fullmatch(n))
    require(
        shards
        and shards == [f"seals/{i:05}.jsonl.gz" for i in range(len(shards))]
        and any(PAGE.fullmatch(n) for n in groups),
        "native archive has incomplete public history or pages",
    )


def hash_file(path):
    digest = sha256()
    with path.open("rb") as stream:
        while block := stream.read(2 * 1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def public_contents(archive):
    for member in archive.infolist():
        if SHARD.fullmatch(member.filename):
            _check_native_shard(archive, member)
        else:
            require(
                not PRIVATE_MATERIAL.search(archive.read(member)),
                "private material in public native evidence",
            )


def package(source, target):
    paths = sorted(p for p in source.rglob("*") if not p.is_dir())
    names = [p.relative_to(source).as_posix() for p in paths]
    safe_names(names)
    require(
        not target.exists() and all(p.is_file() and not p.is_symlink() for p in paths),
        "choose regular public inputs and a new archive",
    )
    expanded = sum(p.stat().st_size for p in paths)
    require(
        expanded <= TOTAL_LIMIT and all(p.stat().st_size <= ENTRY_LIMIT for p in paths),
        "native archive exceeds the published laboratory limits",
    )
    with NamedTemporaryFile(dir=target.parent, prefix=".state-wave-build-", delete=False) as stream:
        draft = Path(stream.name)
    try:
        with ZipFile(draft, "w", allowZip64=True) as archive:
            for name, p in zip(names, paths, strict=True):
                item = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                item.create_system = 3
                item.external_attr = 0o100644 << 16
                item.file_size = p.stat().st_size
                item.compress_type = ZIP_STORED if name.endswith(".gz") else ZIP_DEFLATED
                with p.open("rb") as raw, archive.open(item, "w") as output:
                    copyfileobj(raw, output, 2 * 1024 * 1024)
        with ZipFile(draft) as checked:
            public_contents(checked)
        with draft.open("rb") as disk:
            fsync(disk.fileno())
        link(draft, target)
    finally:
        draft.unlink(missing_ok=True)
    return {
        "schema": "stellar.native-state-wave-archive.v1",
        "sha256": hash_file(target),
        "file": target.name,
        "members": len(names),
        "expanded_bytes": expanded,
        "archive_bytes": target.stat().st_size,
        "head": wallet.read_json(source / "head.json"),
    }


def unpack(archive_path, pinned_digest, destination):
    require(
        not destination.exists()
        and not destination.is_symlink()
        and hash_file(archive_path) == pinned_digest,
        "select a new recovery directory and the independently published SHA-256",
    )
    with ZipFile(archive_path) as archive, TemporaryDirectory(dir=destination.parent) as scratch:
        names = archive.namelist()
        safe_names(names)
        entries = archive.infolist()
        require(
            sum(e.file_size for e in entries) <= TOTAL_LIMIT
            and all(
                0 <= e.file_size <= ENTRY_LIMIT
                and e.create_system == 3
                and e.external_attr >> 16 == 0o100644
                and e.compress_type in (ZIP_DEFLATED, ZIP_STORED)
                for e in entries
            ),
            "native archive exceeds bounds or includes nonregular entries",
        )
        public_contents(archive)
        staged = Path(scratch) / "public"
        for item in entries:
            out = staged / item.filename
            out.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(item) as raw, out.open("xb") as dst:
                copyfileobj(raw, dst, 2 * 1024 * 1024)
        require(not destination.exists(), "recovery path was occupied during extraction")
        staged.rename(destination)
    return {
        "sha256": pinned_digest,
        "members": len(entries),
        "head": wallet.read_json(destination / "head.json"),
    }


def main():
    parser = ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    build = actions.add_parser("pack")
    build.add_argument("source", type=Path)
    build.add_argument("target", type=Path)
    read = actions.add_parser("unpack")
    read.add_argument("archive", type=Path)
    read.add_argument("destination", type=Path)
    read.add_argument("--sha256", required=True)
    args = parser.parse_args()
    result = (
        package(args.source, args.target)
        if args.action == "pack"
        else unpack(args.archive, args.sha256, args.destination)
    )
    print(canonical(result).decode())


if __name__ == "__main__":
    main()
