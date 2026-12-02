"""Build the public variance sample with the identified Vyper compiler."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
VERSION = '0.4.3+commit.bff19ea2'
FLAGS = ['-O', 'gas', '--evm-version', 'prague', '-f', 'bytecode,bytecode_runtime,method_identifiers,abi']


def build(executable):
    compiler = subprocess.check_output([executable, '--version'], text=True).strip()
    if compiler != VERSION:
        raise ValueError(f'expected Vyper {VERSION}, received {compiler}')
    source = HERE / 'Variance.vy'
    output = subprocess.check_output([executable, *FLAGS, source.name], cwd=HERE, text=True)
    creation, runtime, selectors, abi = output.splitlines()
    return {'compiler': compiler, 'flags': FLAGS, 'source_sha256': sha256(source.read_bytes()).hexdigest(),
            'create': creation.removeprefix('0x'), 'runtime': runtime.removeprefix('0x'),
            'selectors': {key: val.removeprefix('0x').zfill(8) for key, val in json.loads(selectors).items()},
            'abi': json.loads(abi)}


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('compiler', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    args.destination.write_text(json.dumps(build(str(args.compiler.resolve())), indent=2, sort_keys=True) + '\n')
