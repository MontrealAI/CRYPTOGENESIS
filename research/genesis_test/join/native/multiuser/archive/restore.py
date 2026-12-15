"""Restore a static archive from an HTTPS mirror or filesystem. Use an external hash."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import re
from urllib.parse import urlsplit
from urllib.request import urlopen


def restore(origin, expected, target):
    remote = urlsplit(origin)
    if remote.scheme and (remote.scheme != "https" or not remote.hostname or remote.username
                          or remote.query or remote.fragment):
        raise ValueError("Use an HTTPS directory or local path")

    def read(name, limit):
        if remote.scheme:
            with urlopen(origin.rstrip("/")+"/"+name, timeout=90) as response:
                if urlsplit(response.geturl()).netloc != remote.netloc or not response.geturl().startswith("https://"):
                    raise ValueError("unexpected redirect")
                data = response.read(limit+1)
        else:
            data = (Path(origin)/name).read_bytes()
        if len(data) > limit:
            raise ValueError("archive file exceeds budget")
        return data

    def verified(name, digest):
        raw = read(name, 12*1024*1024)
        if sha256(raw).hexdigest() != digest:
            raise ValueError("mismatched file "+name)
        return raw

    sums = verified("SHA256SUMS", expected)
    entries = {}
    for line in sums.decode("ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ((?:blocks/|py/)?[a-zA-Z0-9][a-zA-Z0-9._-]*)", line)
        if not match or match[2] in entries:
            raise ValueError("unexpected manifest entry")
        entries[match[2]] = match[1]
    if not {"index.html", "verify.js", "catalog.json", "core.zip"} <= entries.keys():
        raise ValueError("incomplete verifier")
    temp = target.with_name(target.name+".incomplete")
    if target.exists():
        raise FileExistsError(target)
    temp.mkdir()

    def fetch(item):
        name, digest = item
        data = verified(name, digest)
        path = temp/name
        path.parent.mkdir(exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fetch, entries.items()))
    (temp/"SHA256SUMS").write_bytes(sums)
    temp.rename(target)
    print("Verified", len(entries), "files", expected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("expected")
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    restore(args.origin, args.expected, args.target)
