"""Stage the three reviewed #401 verifier inputs in a fresh RC9 lab only."""
from hashlib import sha256
from importlib.metadata import distribution
from pathlib import Path
import sys
import sysconfig

PINS = {
    "erc1155/protocol.json": "42777eed3e2d1655a17d8a1a252ce9ce85bb521913f981559af9e5f49bd7bc66",
    "participants/Mandate.sol": "2bddbdf8010bad0e4ed0e9fff0503dc4aefa0a2cf83888872049e5f86a114612",
    "participants/compile.cjs": "05e63900d02603531e808c1b76381f9b02e663a83a87de0a23b31f6581fc27a8",
}


def stage(source):
    if not sys.flags.isolated or sys.prefix == sys.base_prefix:
        raise ValueError("use a separate lab venv with -IB")
    site = Path(sysconfig.get_path("purelib")).resolve()
    package = distribution("cryptogenesis-omega-constitutional-test")
    if (package.version != "8.8.8rc9" or package.locate_file("").resolve() != site
            or not site.is_relative_to(Path(sys.prefix).resolve())):
        raise ValueError("expected RC9 lab")
    pending = {}
    for filename, pin in PINS.items():
        data = (source / filename).read_bytes()
        target = site / "qualification/prague" / filename
        if (sha256(data).hexdigest() != pin or target.resolve() != target
                or target.exists() or not target.parent.is_dir()):
            raise ValueError("unexpected lab or source input")
        pending[target] = data
    for target, data in pending.items():
        with target.open("xb") as handle:
            handle.write(data)
        if target.read_bytes() != data:
            raise ValueError("discard incomplete lab")
    print("Staged 3 reviewed qualification inputs. No release or field authority.")


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
