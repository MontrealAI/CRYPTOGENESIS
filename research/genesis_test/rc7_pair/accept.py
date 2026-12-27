"""Acceptance on a clean Linux host. Only open an independently verified archive."""
from hashlib import sha256
from http.client import HTTPConnection
from pathlib import Path
import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def check(ok, label):
    if not ok:
        raise ValueError(label)


def wallet_open(command, profile, env, expected):
    # Keep the private launch URL off logs. Only use its loopback origin.
    # Fetch public static files, with no fragments, credentials or API calls.
    with subprocess.Popen([command, '--data-dir', profile], env=env, cwd=profile.parent,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        try:
            check(select.select([process.stdout], [], [], 60)[0], 'wallet startup timeout')
            origin = re.match(rb'http://127\.0\.0\.1:([1-9][0-9]{0,4})/', os.read(process.stdout.fileno(), 23))
            check(origin, 'wallet did not start on loopback')
            for route, content in expected.items():
                client = HTTPConnection('127.0.0.1', int(origin[1]), timeout=15)
                try:
                    client.request('GET', route)
                    response = client.getresponse()
                    check(response.status == 200 and response.read() == content, 'wallet asset ' + route)
                finally:
                    client.close()
            check(process.poll() is None, 'unexpected wallet exit')
        finally:
            if process.poll() is None:
                process.send_signal(signal.SIGINT)
                try:
                    process.wait(15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    raise
    check(profile.is_dir() and not list(profile.rglob('launch-session.json')), 'wallet cleanup')


def cold_replay(dest, work, data, expected):
    # The receipt was written by the installer. Recheck the installed commands
    # after installer exit, with the extracted kit absent from its old path.
    home = work/'fresh home'
    home.mkdir(mode=0o700)
    env = dict(HOME=str(home), OMEGA_HOME=str(home/'sample'), LANG='C.UTF-8',
               PATH=str(Path(shutil.which('openssl')).resolve().parent) + os.pathsep + os.defpath)

    def launch(*args):
        return subprocess.check_output(args, env=env, cwd=home, timeout=180, text=True)

    output = launch('/bin/bash', dest/'node/node', 'verify')
    _, found, record = output.partition('ARCHIVED TEST / TEST ARCHIVÉ · one host · signer-free replay\n')
    check(found, 'new NODE process must replay only the separate archive')
    state = json.loads(record)
    check(state['height'] == data['archived_height'] == 6 and state['archive'] is True
          and state['signing'] is False and state['peer_required'] is False
          and sum(state['balances'].values()) == 10000
          and state['checkpoint'] == data['node_checkpoint']
          and state['checkpoint'] == '32429b4413df58f365a35901d8ade4eb6a0ed96a7f478cc0aee798e00c38ef14',
          'cold NODE replay')
    check('sovereign-wallet' in launch(dest/'wallet/bin/sovereign-wallet', '--help'),
          'installed wallet launcher')
    for _ in range(2):
        wallet_open(dest/'wallet/bin/sovereign-wallet', home/'empty TEST', env, expected)
    print('PASS · kit moved, fresh HOME, H6, 10000 TEST, signing disabled, two wallet starts, 8 matching assets')


def exercise(zipfile, expected, work):
    check(sha256(zipfile.read_bytes()).hexdigest() == expected, 'outer ZIP')
    with ZipFile(zipfile) as z:
        check(len(z.namelist()) == len(set(z.namelist())) == 11, 'unique inventory')
        z.extractall(work)
    kit = work/'SOVEREIGN-TEST-RC7-Pair'
    dest = work/'new install'

    def attempt(target, reason):
        out = subprocess.run([sys.executable, '-IB', str(kit/'install.py'), str(target)],
                             cwd=work, text=True, capture_output=True)
        if reason:
            check(out.returncode and 'HOLD · '+reason in out.stderr, 'expected refusal '+reason)
        else:
            if out.returncode:
                sys.exit(out.stderr)
            print(out.stdout)
    attempt(kit/'nested','new absolute')
    mock = work/'checkout'
    (mock/'cryptogenesis').mkdir(parents=True)
    (mock/'cryptogenesis/wallet_app.py').touch()
    attempt(mock/'install','use a destination')
    entry = kit/'relay.html'
    body = entry.read_bytes()
    entry.write_bytes(body[:-1])
    attempt(dest, 'relay.html')
    entry.write_bytes(body)
    source = kit/'SOURCE'
    old = source.read_bytes()
    source.write_bytes(b'0'*40+b'\n')
    attempt(dest, 'SOURCE')
    source.write_bytes(old)
    extra = kit/'unlisted'
    extra.touch()
    attempt(dest, 'inventory')
    extra.unlink()
    check(not any(os.path.lexists(p) for p in (dest, mock/'install', kit/'nested')), 'partial install')
    attempt(dest, '')
    record = (dest/'installation.json').read_bytes()
    data = json.loads(record)
    check(data['archived_height']==6 and data['live'] is False and data['authority']=='NONE'
          and data['wallet']['held']==5 and data['wallet']['cold_restart']
          and data['software']==old.decode().strip() and not (dest/'INCOMPLETE').exists(), 'result')
    attempt(dest, 'new absolute')
    check(record == (dest/'installation.json').read_bytes(), 'existing install changed')
    routes = {'/': 'index.html', '/wallet.css': 'wallet.css', '/wallet.js': 'wallet.js',
              '/scan-qr.js': 'scan-qr.js'}
    with ZipFile(next(kit.glob('*.whl'))) as wheel:
        expected = {route: wheel.read('cryptogenesis/wallet_web/' + name)
                    for route, name in routes.items()}
    kit.rename(work/'retained kit')
    cold_replay(dest, work, data, expected)
    check(record == (dest/'installation.json').read_bytes(), 'receipt changed on restart')
    print('PASS · 6 refusals, new install, historical replay, cold wallet restart, launcher')


if __name__ == '__main__':
    check(sys.flags.isolated and not sys.flags.optimize and len(sys.argv)==3 and os.geteuid()!=0,
          'use python3 -IB accept.py ABSOLUTE_ZIP SHA256 as a regular user')
    os.umask(0o077)
    with TemporaryDirectory() as work:
        exercise(Path(sys.argv[1]).resolve(strict=True), sys.argv[2], Path(work).resolve(strict=True))
