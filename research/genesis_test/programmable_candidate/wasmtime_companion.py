"""Offline isolated Wasmtime loader for the valueless v3.3.3 TEST review."""
import hashlib
import importlib.metadata
import io
import pathlib
import platform
import runpy
import stat
import sys
import zipfile

WHEEL = "wasmtime-51.0.0-py3-none-manylinux1_x86_64.whl"
WHEEL_SHA256 = "cb4a48bae3de3c0ca99a67e05debbe4bfe48bea7f25ac71ee42fb3fd681ef93c"
PYTHON_SHA256 = "ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796"
ROOTS = {"wasmtime", "wasmtime-51.0.0.dist-info"}

def stage(wheel, dest):
    with wheel.open("rb") as stream:
        blob = stream.read(64 * 1024 * 1024 + 1)
    if wheel.name != WHEEL or len(blob) > 64 * 1024 * 1024 or hashlib.sha256(blob).hexdigest() != WHEEL_SHA256:
        raise ValueError("wheel bytes mismatch")
    with zipfile.ZipFile(io.BytesIO(blob)) as package:
        members = {}
        for item in package.infolist():
            path = pathlib.PurePosixPath(item.filename)
            mode = stat.S_IFMT(item.external_attr >> 16)
            if (path.is_absolute() or ".." in path.parts or "\\" in item.filename or
                    not path.parts or path.parts[0] not in ROOTS or path in members or
                    mode not in {0, stat.S_IFREG, stat.S_IFDIR}):
                raise ValueError("unexpected wheel inventory")
            members[path] = item
        if {path.parts[0] for path in members} != ROOTS:
            raise ValueError("incomplete wheel inventory")
        dest.mkdir(mode=0o700)
        for path, item in members.items():
            target = dest.joinpath(*path.parts)
            if item.is_dir():
                target.mkdir(mode=0o700, parents=True, exist_ok=True)
            else:
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with target.open("xb") as output:
                    output.write(package.read(item))

def main(argv):
    if not (sys.platform == "linux" and platform.machine() == "x86_64" and sys.flags.isolated
            and sys.flags.no_site and sys.dont_write_bytecode):
        raise ValueError("requires isolated Linux x86-64 Python (-ISB)")
    if hashlib.sha256(pathlib.Path(sys.executable).read_bytes()).hexdigest() != PYTHON_SHA256:
        raise ValueError("requires the exact published v3.3.3 TEST interpreter")
    if len(argv) < 2 or len(argv) == 3:
        raise ValueError("expected <pinned wheel> <fresh site dir> [<verified source> <unittest selectors>...]")
    site = pathlib.Path(argv[1])
    if site.is_symlink():
        raise ValueError("fresh site dir required")
    site = site.absolute()
    stage(pathlib.Path(argv[0]), site)
    sys.path.insert(0, str(site))
    import wasmtime
    source = pathlib.Path(wasmtime.__file__).resolve()
    distribution = importlib.metadata.distribution("wasmtime")
    if (not source.is_relative_to(site / "wasmtime") or distribution.version != "51.0.0"
            or not pathlib.Path(distribution.locate_file("")).resolve().is_relative_to(site)):
        raise ValueError("unexpected Wasmtime origin or version")
    store = wasmtime.Store()
    module = wasmtime.Module(store.engine, '(module (func (export "value") (result i32) i32.const 7))')
    if wasmtime.Instance(store, module, []).exports(store)["value"](store) != 7:
        raise ValueError("Wasmtime load/execution smoke failed")
    print("Pinned Wasmtime 51.0.0 load and execution PASS", flush=True)
    if len(argv) > 2:
        # The caller independently verifies the exact original source checkout.
        sys.path.append(str(pathlib.Path(argv[2]).resolve(strict=True)))
        sys.argv = ["unittest", "-v", *argv[3:]]
        runpy.run_module("unittest", run_name="__main__", alter_sys=True)

if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        raise SystemExit(f"HOLD: {exc}") from exc
