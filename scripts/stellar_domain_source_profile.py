"""Read the producer file list and every enrolled blob from one complete Git commit."""

import argparse
import ast
import hashlib
import json
import re
import subprocess
from pathlib import Path
from zipfile import ZipFile


# These disposable recovery trials run from the authenticated source checkout.
# The consumer wheel must exclude them and match every other project module.
SOURCE_ONLY_RECOVERY_FILES = {
    "qualification/sovereign_key_recovery/desktop_trial/botan_interop.py",
    "qualification/sovereign_key_recovery/desktop_trial/graphical.py",
}


def declared_paths(text, name, *, class_name=None):
    statements = ast.parse(text).body
    if class_name:
        classes = [node for node in statements if isinstance(node, ast.ClassDef) and node.name == class_name]
        if len(classes) != 1:
            raise ValueError(f"the source must declare one {class_name} class")
        statements = classes[0].body
    assignments = [
        statement.value
        for statement in statements
        if isinstance(statement, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == name for target in statement.targets)
    ]
    if len(assignments) != 1:
        raise ValueError(f"the source must declare one {name} inventory")
    names = ast.literal_eval(assignments[0])
    if not isinstance(names, tuple) or not names or len(set(names)) != len(names):
        raise ValueError("the inventory must enumerate unique source paths")
    return names


def _committed_blob(backend, entry, path):
    mode, kind, object_id = entry
    if mode not in (b"100644", b"100755") or kind != b"blob":
        raise ValueError(f"the selected Git path is not a regular file: {path}")
    backend.stdin.write(object_id + b"\n")
    backend.stdin.flush()
    header = backend.stdout.readline().split()
    if len(header) != 3 or header[:2] != [object_id, b"blob"] or not header[2].isdigit():
        raise ValueError(f"Git did not return the selected blob for {path}")
    size = int(header[2])
    data = backend.stdout.read(size)
    if len(data) != size or backend.stdout.read(1) != b"\n":
        raise ValueError(f"Git returned incomplete source bytes for {path}")
    return data


# The offline guide consumes the original package initializer byte for byte.
# A release wheel uses a separately tracked module. Pin both inputs, including
# the exact bytes of the installed initializer. No engine paths are remapped.
_INITIALIZER = "cryptogenesis/__init__.py"
_INSTALLED = "distribution/" + _INITIALIZER
_GUIDE_DIGEST = "07560e9ca0649f51b078beb8bafd160543b548f4157841fdac1cf691ddeb22e8"
_INSTALLED_DIGEST = "1f267ec45641cf316b6eaa7493fdd0e8b12cadf36847fb3c585de93f18e65be2"


def _installed_initializer(git, commit, original):
    mapping = git("ls-tree", "-z", commit, "--", _INSTALLED, "setup.py")
    if not mapping:
        return original  # Historical source tree before the release build command.
    paths = {line.split(b"\t", 1)[1].decode(): line.split(b"\t", 1)[0].split()
             for line in mapping.split(b"\0")[:-1]}
    if (set(paths) != {_INSTALLED, "setup.py"}
            or any(row[:2] != [b"100644", b"blob"] for row in paths.values())):
        raise ValueError("incomplete installed initializer source mapping")
    installed = git("show", commit + ":" + _INSTALLED)
    if (hashlib.sha256(original).hexdigest() != _GUIDE_DIGEST
            or hashlib.sha256(installed).hexdigest() != _INSTALLED_DIGEST):
        raise ValueError("guide or installed initializer source differs")
    return installed


def profile(repository, commit, *, reader=False, state_writer=False, wheel=None, installed_root=None):
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("select an exact 40-character Git commit")

    def git(*args):
        return subprocess.check_output(["git", "-C", str(repository), *args])

    if git("cat-file", "-t", commit).strip() != b"commit":
        raise ValueError("the selected Git object must be a commit")
    if state_writer:
        names = declared_paths(git("show", commit + ":qualification/native_account_expansion.py"), "REVIEWED")
        names += declared_paths(git("show", commit + ":qualification/stellar_state_waves.py"), "reviewed", class_name="Waves")
    else:
        names = declared_paths(git("show", commit + ":qualification/stellar_domain_campaign.py"), "FILES")
    if reader:
        definition = Path(__file__).resolve().parents[1] / "qualification/stellar_domain_reader.py"
        names += declared_paths(definition.read_bytes(), "READER_EXTRA_FILES")
    if wheel is None:
        files = {name: hashlib.sha256(git("show", commit + ":" + name)).hexdigest() for name in names}
    else:
        packages = ("cryptogenesis/", "qualification/", "sovereign_compute/")
        entries = {}
        for line in git("ls-tree", "-rz", commit, "--", *packages).split(b"\0")[:-1]:
            metadata, name = line.split(b"\t", 1)
            entries[name.decode("utf-8")] = metadata.split()
        python_paths = {name for name in entries if name.endswith(".py")} - SOURCE_ONLY_RECOVERY_FILES
        files = {}
        with ZipFile(wheel) as package:
            paths = [p for p in package.namelist() if p.startswith(packages) and not p.endswith("/")]
            if len(set(paths)) != len(paths) or {p for p in paths if p.endswith(".py")} != python_paths:
                raise ValueError("wheel Python inventory differs from the committed module inventory")
            if not set(paths) <= entries.keys():
                raise ValueError("wheel contains paths outside the committed source")
            with subprocess.Popen(["git", "-C", str(repository), "cat-file", "--batch"],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE) as backend:
                for name in sorted(paths):
                    expected = _committed_blob(backend, entries[name], name)
                    if name == _INITIALIZER:
                        expected = _installed_initializer(git, commit, expected)
                    if package.read(name) != expected or (installed_root / name).read_bytes() != expected:
                        raise ValueError(f"wheel or installed bytes differ from the selected Git blob for {name}")
                    files[name] = hashlib.sha256(expected).hexdigest()
            if backend.returncode != 0:
                raise ValueError("Git could not finish the installed source verification")
    encoded = json.dumps(files, sort_keys=True, separators=(",", ":")).encode("ascii")
    return {
        "commit": commit,
        "tree": git("rev-parse", commit + "^{tree}").decode().strip(),
        "files": files,
        "files_sha256": hashlib.sha256(encoded).hexdigest(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("commit")
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--reader", action="store_true", help="include the enrolled wallet/reader dependencies")
    modes.add_argument("--state-writer", action="store_true", help="derive the state-wave writer's exact published inventory")
    modes.add_argument("--wheel", type=Path, help="compare every project member in the wheel and its installation to Git")
    parser.add_argument("--installed-root", type=Path, help="the wheel environment's site-packages directory")
    args = parser.parse_args()
    if (args.wheel is None) != (args.installed_root is None):
        parser.error("--wheel and --installed-root must be supplied together")
    result = profile(args.repo, args.commit, reader=args.reader, state_writer=args.state_writer,
                     wheel=args.wheel, installed_root=args.installed_root)
    print(json.dumps(result, indent=2, sort_keys=True))
