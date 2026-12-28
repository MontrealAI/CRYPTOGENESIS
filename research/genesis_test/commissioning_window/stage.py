"""Stage a private review copy. No deployment, keys, data, provider or clock access."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

BASE = "942737e8d66f59c0d59931c3af306cfcb0e95866"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def require(value):
    if not value:
        raise ValueError("inconsistent review inputs")


def checked(path, expected):
    require(path.is_file() and not path.is_symlink())
    data = path.read_bytes()
    require(sha256(data).hexdigest() == expected)
    return data


def stage(output):
    pins = json.loads((HERE/"pins.json").read_bytes())
    require(pins["base"] == BASE and not output.resolve().is_relative_to(ROOT))
    patch = checked(HERE/"current.patch", pins["patch"])
    modules = pins["modules"]
    sources = {}
    for name, pin in modules.items():
        require(len(Path(name).parts) == 2 and Path(name).parts[0] in {"field", "light"}
                and Path(name).suffix == ".py")
        source = ROOT / pin["input"]
        require(source.resolve().is_relative_to(ROOT))
        sources[name] = checked(source, pin["before"])
    output.mkdir(mode=0o700)
    for group in ("field", "light"):
        (output/group).mkdir(mode=0o700)
    for name, data in sources.items():
        (output/name).write_bytes(data)
    run(["git", "apply", "--no-index", "--unidiff-zero", "--whitespace=error-all", "-"],
        input=patch, cwd=output, check=True)
    require({str(p.relative_to(output)) for p in output.rglob("*") if p.is_file()} == set(modules))
    for name, pin in modules.items():
        checked(output/name, pin["after"])
    return len(modules)


def verify():
    with TemporaryDirectory() as work:
        output = Path(work)/"review"
        stage(output)
        for group, cases in (
                ("light", ["test_coverage_review.ActualSchedule"]),
                ("field", ["test_continuity.Window.test_actual_duration_signed_separately",
                           "test_native_window.Bindings.test_actual_coverage_binds_seats_and_end"])):
            run([sys.executable, "-EBs", "-m", "unittest", "-v", *cases],
                cwd=output/group, check=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: stage.py --check | NEW_PRIVATE_DIRECTORY_OUTSIDE_CHECKOUT")
    if sys.argv[1] == "--check":
        verify()
        print("Local regression checks only | live seconds 0 | HOLD | authority NONE")
    else:
        print(stage(Path(sys.argv[1])), "review modules staged | HOLD | authority NONE")
