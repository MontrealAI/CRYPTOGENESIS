"""Compile freestanding C to the fixed-memory native Wasm contract ABI."""
from argparse import ArgumentParser
from base64 import b64encode
from pathlib import Path
from subprocess import check_output, run
from tempfile import TemporaryDirectory

VERSION = "0.15.2"


def build(compiler, source, destination):
    executable = str(Path(compiler).resolve())
    if check_output([executable, "version"], text=True).strip() != VERSION:
        raise ValueError(f"reference build requires Zig {VERSION}")
    source, destination = Path(source).resolve(), Path(destination).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as folder:
        artifact = Path(folder) / "contract.wasm"
        run([executable, "cc", "-target", "wasm32-freestanding", "-mcpu=mvp", "-nostdlib", "-O2",
             "-fno-builtin", "-Wl,--no-entry", "-Wl,--export=execute", "-Wl,--export=query",
             "-Wl,--initial-memory=131072", "-Wl,--max-memory=131072", "-Wl,-z,stack-size=32768",
             "-Wl,--strip-all", "-o", str(artifact), str(source)], check=True)
        artifact.replace(destination)
    return destination


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--deployment-input", type=Path, help="write the versioned native deploy input for wallet review")
    parser.add_argument("--contract", type=int, help="unused native contract ID for the deployment input")
    args = parser.parse_args()
    if (args.deployment_input is None) != (args.contract is None) or (args.contract is not None and args.contract < 1):
        parser.error("supply a positive contract ID together with its deployment input file")
    built = build(args.compiler, args.source, args.output)
    if args.deployment_input:
        from cryptogenesis.wallet import write_json
        from sovereign_compute.wasm_memory import COMPONENT

        write_json(args.deployment_input, {"contract": args.contract, "runtime": COMPONENT,
                                         "module": b64encode(built.read_bytes()).decode()})
