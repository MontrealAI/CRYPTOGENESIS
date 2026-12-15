"""Create one deterministic, offline operator ZIP from the verified TEST inputs."""
import argparse
import hashlib
from pathlib import Path
import re
import zipfile

HERE = Path(__file__).resolve().parent
WHEEL = 'cryptogenesis_omega-3.3.3-py3-none-any.whl'
WASM = 'wasmtime-51.0.0-py3-none-manylinux1_x86_64.whl'
PINS = {
    WHEEL: 'ddc362a25a0e2c180ce6591ddffa03506b5bedab456c450f81e862fdd58aaaff',
    WASM: 'cb4a48bae3de3c0ca99a67e05debbe4bfe48bea7f25ac71ee42fb3fd681ef93c',
    'app.js': '71dff94019453fa4b383821e88b7f8b483b8ae8c312879f8a1dc438c13589be6',
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path, help='prepared software, browser, app.js and wasmtime wheel')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    files = {}
    for line in (HERE / 'SHA256SUMS').read_text().splitlines():
        digest, name = line.split()
        if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]+', name) or sha((HERE / name).read_bytes()) != digest:
            raise ValueError('adapter integrity')
    for name in ('service.py', 'index.html', 'style.css', 'replay.py', 'operator_check.py', 'stage-linux',
                 'STAGING.md', 'payment-h5.zip', 'catchup-h6.zip', 'seat-h7.zip'):
        files[name] = (HERE / name).read_bytes()
    for name, path in ((WHEEL, args.build / 'software' / WHEEL), (WASM, args.build / WASM),
                       ('app.js', args.build / 'app.js')):
        if sha(path.read_bytes()) != PINS[name]:
            raise ValueError('wrong product ' + name)
        files[name if name == 'app.js' else 'wheels/' + name] = path.read_bytes()
    for package in ('@noble/ciphers', '@noble/curves', '@noble/hashes', '@noble/post-quantum', '@scure/bip39'):
        path = args.build / 'browser' / 'node_modules' / package / 'LICENSE'
        files['notices/' + package.replace('/', '-') + '.txt'] = path.read_bytes()
    files['notices/WALLET-LICENCE.md'] = (HERE.parents[1] / 'docs' / 'WALLET-LICENCE.md').read_bytes()
    lines = []
    for name in ('payment-h5.zip', 'catchup-h6.zip', 'seat-h7.zip'):
        cmd = next(x for x in (HERE / 'README.md').read_text().splitlines() if ' replay.py ' in x and f' {name} ' in x)
        if name == 'seat-h7.zip':
            digest, pin, tx, mode = cmd.split()[-4:]
            if not re.fullmatch(r'--after=[a-f0-9]{64}', mode):
                raise ValueError('missing post-handover receipt ID')
        else:
            digest, pin, tx = cmd.split()[-3:]
            mode = '--catchup' if name.startswith('catchup') else ''
        if digest != sha(files[name]):
            raise ValueError('wrong receipt archive')
        lines.append(f'{name} {digest} {pin} {tx} {mode}'.rstrip())
    files['REPLAYS'] = ('\n'.join(lines) + '\n').encode()
    files['KIT.sha256'] = ''.join(f'{sha(files[k])}  {k}\n' for k in sorted(files)).encode()
    with zipfile.ZipFile(args.output, 'x') as output:
        for name in sorted(files):
            entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100600 << 16
            output.writestr(entry, files[name])
    print(sha(args.output.read_bytes()), args.output.name)


if __name__ == '__main__':
    main()
