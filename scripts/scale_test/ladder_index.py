"""Index all public files and summarize adverse evidence, including incomplete stages."""
from pathlib import Path
from hashlib import file_digest
import json
import sys


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream,"sha256").hexdigest()


def inventory(folder):
    files = {}
    for p in sorted(folder.rglob("*")):
        if p.is_symlink() or not (p.is_dir() or p.is_file()):
            raise ValueError("unexpected TEST export entry")
        if p.is_file() and p != folder/"inventory.json":
            files[p.relative_to(folder).as_posix()] = [p.stat().st_size,digest(p)]
    return files


def index(folder, pin):
    path = folder/"inventory.json"
    if pin:
        if digest(path) != pin or json.loads(path.read_bytes()) != inventory(folder):
            raise ValueError("incomplete or changed TEST archive")
    else:
        with path.open("x") as f:
            json.dump(inventory(folder),f,sort_keys=True)
    return digest(path)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    print(index(root,sys.argv[2] if len(sys.argv)>2 else None))
