"""Build an inactive successor to the measured 37-file H5 overlay. No operator data."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

HERE = Path(__file__).resolve().parent.parent
BASE = "1880f47b7bd5fec6040b7318529ce24f334f003fd6e46762b8388c819e9821d9"
CHANGES = {
    "community_publication.py": "39beef58e401468cd8ef56a597a98d7f4f5cef8e361b571c5fafa5f15bea738e",
    "community_https.py": "06bddd9a99d624f47a60739b189a904bc221e8adab06d1f1702bbe3b56663302",
    "community_window.py": "f778453fb71a98c86bbe7295e10a6eb6ea7d79f4c4bb7f15b42a0128cad7fc60",
    "community_edge_service.py": "3689a94f22d243c9fc9d112cd241fefd13a09ca3b68e7304a58b6d4ad12abd1c",
    "community_public_seat.py": "4bc89ca2728893ba3e341acec3e1285bb03fc9e48a2d3aea50a7313e5785861e",
    "community_public_relay.py": "2a1d3acd2a05dac063604d4c1025ff04155457c7d6ea423ee38dd879436894f7",
    "public_visitor_application.py": "949d1f5c32db3b00c344332982a0d8de12b610ed96f12f05ce92bd8b05333426",
    "renewal_review/review.py": "3ee50fc0d753c1298a0b01ac5e6edee53949fed6d279e25ab428154b4c90961c",
}


def need(ok):
    if not ok:
        raise ValueError("inactive H5 build held")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, expected):
    need(path.resolve(strict=True) == path)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        info = os.fstat(f.fileno())
        need(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= 1048576)
        data = f.read(1048577)
    need(len(data) == info.st_size and sha(data) == expected)
    return data


def names(root):
    need(root.is_dir() and root.resolve(strict=True) == root)
    out = set()
    for path in root.rglob("*"):
        need(not path.is_symlink())
        rel = path.relative_to(root).as_posix()
        if path.is_dir():
            need(rel == "public")
        else:
            out.add(rel)
    return out


def build(original, destination):
    original, destination = original.absolute(), destination.absolute()
    old = json.loads(read(HERE/"public-overlay.json", BASE))
    files = old["files"]
    need(len(files) == 37 and names(original) == set(files))
    snapshot = {name:read(original/name, h) for name, h in files.items()}
    revisions = {name:read(HERE/name, h) for name, h in CHANGES.items()}
    review = revisions.pop("renewal_review/review.py").decode()
    snapshot.update(revisions)
    # Keep all original input pins. Transform only after the renderer verifies
    # the raw modules, private template, runtime and profile. Both pages must
    # hash the final reader. Bind the final UI bytes into the asset inventory.
    renderer = "community_public_render.py"
    src = snapshot[renderer].decode()
    mark = '    assets["verify.js"]=src.encode()'
    need(src.count(mark) == 1 and src.index('check(sha(old)==READER)') < src.index(mark))
    boundary = "# Offline entry point."
    need(review.count(boundary) == 1)
    src = src.replace(mark, '''    assets["entrance.mjs"]=revise_entrance(front["entrance.mjs"].decode()).encode()
    assets["verify.js"]=revise_reader(src).encode()''')
    # Inline the exact reviewed functions so the isolated host file list
    # stays closed. No dynamic imports, search paths or code downloads.
    src += "\n\n" + review.split(boundary)[0]
    snapshot[renderer] = src.encode()
    for name, data in snapshot.items():
        if name.endswith(".py"):
            compile(data, name, "exec")
    pins = {name:sha(data) for name, data in snapshot.items()}
    need({name for name in files if pins[name] != files[name]} == {*revisions, renderer})
    record = dict(scope="H5-build-review-only", signing=False, live=False,
                  base_sha256=BASE, changes=CHANGES, files=pins)
    wire = json.dumps(record, sort_keys=True, indent=2).encode()+b"\n"
    need(destination.parent.resolve(strict=True) == destination.parent)
    need(not destination.is_relative_to(original))
    destination.mkdir(mode=0o700)
    root = destination/"overlay"
    root.mkdir(mode=0o700)
    (root/"public").mkdir(mode=0o700)
    for name, data in snapshot.items():
        with (root/name).open("xb") as f:
            f.write(data)
    need(names(root) == set(files))
    for name, digest in pins.items():
        read(root/name, digest)
    # Last write. A partial directory without the manifest is unusable.
    with (destination/"candidate.json").open("xb") as f:
        f.write(wire)
    read(destination/"candidate.json", sha(wire))
    return sha(wire)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: build_candidate.py ORIGINAL_OVERLAY NEW_DIRECTORY")
    os.umask(0o077)
    print("HOLD | H5 TEST review only | SHA256", build(Path(sys.argv[1]), Path(sys.argv[2])))
