"""Build a disposable offline reader for one independently approved snapshot."""
from hashlib import sha256
from pathlib import Path
import sys

BASE = "9b3164d4d53143475bc9e89f955b272fdd82fd51847aad2018764722de8888ab"


def checked(value, minimum):
    if type(value) is not int or not minimum <= value < 2**63 - 1:
        raise ValueError("invalid externally reviewed replay limit")
    return value


def reader(raw, digest, size, height):
    if sha256(raw).hexdigest() != BASE:
        raise ValueError("unexpected native source")
    if (type(digest) is not str or len(digest) != 64 or digest == '0'*64
            or not set(digest) <= set("0123456789abcdef")):
        raise ValueError("invalid archive digest")
    checked(size, 1)
    checked(height, 1)
    if height + 2 > size:
        raise ValueError("impossible replay dimensions")
    # Replace only aggregate limits in the reader. Keep the stock writer,
    # record bound, ledger commit, observers and footer checks.
    prefix, marker, code = raw.decode("utf-8").partition("def verify_archive(")

    def change(old, new):
        nonlocal code
        if code.count(old) != 1:
            raise ValueError("unexpected reader layout")
        code = code.replace(old, new)

    change("        first = stream.readline", """        from hashlib import sha256
        if os.fstat(stream.fileno()).st_size != SNAPSHOT_BYTES:
            raise NodeError("archive length differs from approved snapshot")
        consumed = sha256()
        first = stream.readline""")
    change("        size = len(first)", "        consumed.update(first)\n        size = len(first)")
    change("range(10001)", "range(SNAPSHOT_HEIGHT + 1)")
    change("            size += len(line)", "            consumed.update(line)\n            size += len(line)")
    change("size > 64 * 1024 * 1024", "size > SNAPSHOT_BYTES")
    change("index == 10000", "index == SNAPSHOT_HEIGHT")
    change("                complete = True", """                if (ledger.height != SNAPSHOT_HEIGHT or size != SNAPSHOT_BYTES
                        or consumed.hexdigest() != SNAPSHOT_SHA256):
                    raise NodeError("archive differs from approved snapshot")
                complete = True""")
    constants = (f"SNAPSHOT_HEIGHT = {height}\nSNAPSHOT_BYTES = {size}\n"
                 f"SNAPSHOT_SHA256 = {digest!r}\n\n\n")
    result = (prefix + constants + marker + code).encode()
    compile(result, "archive.py", "exec")
    return result


def build(source, destination, digest, size, height):
    package = source / "cryptogenesis"
    if package.is_symlink() or not package.is_dir():
        raise ValueError("expected native source package")
    files = {}
    for path in sorted(package.glob("*.py")):
        if path.is_symlink() or not path.is_file():
            raise ValueError("invalid native source")
        files[path.name] = path.read_bytes()
    if not {"__init__.py", "ledger.py", "history_renewal.py", "archive.py"} <= files.keys():
        raise ValueError("incomplete native source")
    files["archive.py"] = reader(files["archive.py"], digest, size, height)
    destination.mkdir(mode=0o700)
    target = destination / "cryptogenesis"
    target.mkdir(mode=0o700)
    for name, body in files.items():
        with (target / name).open("xb") as stream:
            stream.write(body)
    return sha256(files["archive.py"]).hexdigest()


if __name__ == "__main__":
    if len(sys.argv) != 6:
        sys.exit("usage: pinned_replay.py SOURCE NEW_DIRECTORY SHA256 BYTES HEIGHT")
    print(build(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]), int(sys.argv[5])))
