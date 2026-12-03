"""Generate a reviewed local systemd drop-in for the exact immutable RC.6 backup unit."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile


SOURCE = '04df8a947cb398bf7f7e5063e96fb0fa8d15e014'
KIT = '67ff7d2c9431349c4f1b62eb5b9622d2101303ab69f35d724594f3dad867647d'
WHEEL = 'ded326baadc26f0d90f04e2f24cf4c834f2750a39583431eb1b2db5de283aa19'


def main():
    cli = ArgumentParser(description=__doc__)
    for key in ('kit', 'unit', 'release-record', 'output'):
        cli.add_argument('--' + key, required=True, type=Path)
    cli.add_argument('--role', required=True)
    cli.add_argument('--python', required=True, help='exact root-controlled interpreter recorded at RC.6 installation')
    a = cli.parse_args()
    if not re.fullmatch(r'[a-z][a-z0-9-]{0,17}', a.role) or not re.fullmatch(r'/[A-Za-z0-9_./-]+', a.python) or '..' in Path(a.python).parts:
        raise ValueError('unexpected role or interpreter path')
    record = json.loads(a.release_record.read_bytes())
    if record.get('release') != SOURCE or record.get('wheel_sha256') != WHEEL or sha256(a.kit.read_bytes()).hexdigest() != KIT:
        raise ValueError('the installed release and original kit must match immutable RC.6')
    with ZipFile(a.kit) as kit:
        template = kit.read('SOVEREIGN/deploy/sovereign-testnet-backup@.service.in').decode('utf-8')
        helper = kit.read('SOVEREIGN/qualification/testnet_history_ops.py')
    history = f'{a.python} -IB /opt/sovereign-testnet/wheels/{WHEEL}/run.py history /opt/sovereign-testnet/tools/{sha256(helper).hexdigest()}/history.py'
    expected = template.replace('@@HISTORY@@', history).replace('%i', a.role)
    if a.unit.name != f'sovereign-testnet-backup@{a.role}.service' or a.unit.is_symlink() or a.unit.read_bytes() != expected.encode():
        raise ValueError('the local base unit differs from the published RC.6 installer output')
    lines = [line for line in expected.splitlines() if line.startswith('ExecStart=')]
    state = 'sovereign-testnet-backup-' + a.role
    if len(lines) != 1 or not lines[0].endswith(' --archive-root /var/lib/' + state):
        raise ValueError('unexpected legacy state directory')
    command = lines[0].removesuffix('/var/lib/' + state) + '/var/lib/private/' + state
    body = ('[Service]\nExecStart=\n' + command + '\n').encode()
    with a.output.open('xb') as output:
        output.write(body)
    print(sha256(body).hexdigest(), a.output)


if __name__ == '__main__':
    main()
