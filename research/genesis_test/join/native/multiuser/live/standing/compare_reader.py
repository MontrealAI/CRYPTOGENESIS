"""Check saved proofs with local native replay and the pinned JS/Wasm reader."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from mirror import preflight, standing
from portable import canonical, require, verify


def compare(directory):
    results = []
    with TemporaryDirectory() as temp:
        for proof in [standing(), preflight(3), preflight(11), preflight(12)]:
            for key, raw in proof['blocks'].items():
                require((directory / 'ipfs' / key).read_bytes() == raw.encode(), 'mirror mismatch')
            target = Path(temp) / 'public-proof.json'
            target.write_bytes(canonical(proof))
            native = verify(proof)
            run = subprocess.run(['node', str(Path(__file__).with_name('verify-offline.cjs')),
                                  str(directory), str(target)], stdout=subprocess.PIPE, timeout=180, check=True)
            reader = json.loads(run.stdout)
            require(native['height'] == native['through'] == reader['height'], 'height')
            require(native['transaction'] == reader['tx'], 'transaction')
            for key in ('block', 'settlement', 'signers'):
                require(native[key] == reader[key], key)
            results.append(dict(native, action=reader['action'], native_equals_reader=True))
    return results


if __name__ == '__main__':
    print(json.dumps(compare(Path(sys.argv[1])), indent=2))
