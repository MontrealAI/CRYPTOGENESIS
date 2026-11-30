"""Fetch only the two source archives identified by the reviewed research lock."""
from hashlib import file_digest
from pathlib import Path
import sys
import tempfile
from urllib.request import urlopen

from cryptogenesis.sovereign_pq import MAX_ARCHIVE_BYTES, load_lock


def fetch(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for candidate in load_lock():
        path = directory / candidate["archive"]
        with tempfile.TemporaryDirectory(dir=directory) as folder:
            temporary = Path(folder) / "download"
            if path.exists():
                source = path
            else:
                source = temporary
                with urlopen(candidate["url"], timeout=60) as response, temporary.open("xb") as dest:
                    while chunk := response.read(2**18):
                        if dest.tell() + len(chunk) > MAX_ARCHIVE_BYTES:
                            raise ValueError("source archive exceeds the limit")
                        dest.write(chunk)
            with source.open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() != candidate["sha256"]:
                    raise ValueError(f"source digest mismatch for {path.name}")
            if source == temporary:
                temporary.replace(path)
            print(path)


if __name__ == "__main__":
    fetch(Path(sys.argv[1]))
