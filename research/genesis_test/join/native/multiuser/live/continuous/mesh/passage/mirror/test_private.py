"""Hosted tests of the local dashboard and transport only. No signer, live chain or WAN."""
import http.client
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
HOST = '127.0.0.1:18741'
ORIGIN = 'http://' + HOST


def panel(path):
    path.mkdir(mode=0o700)
    with subprocess.Popen([sys.executable, '-I', '-B', HERE/'panel.py', path, 'off'],
                          stdout=subprocess.DEVNULL) as client:
        try:
            control = path/'dashboard.url'
            for _ in range(100):
                if control.exists():
                    break
                assert client.poll() is None
                time.sleep(.05)
            assert control.stat().st_mode & 0o077 == 0
            prefix, key = control.read_text().strip().split('#')
            assert prefix == ORIGIN+'/' and len(key) >= 40

            def call(expected, url='/state', token=key, update=None, origin=ORIGIN):
                conn = http.client.HTTPConnection('127.0.0.1', 18741, timeout=5)
                try:
                    headers = {'X-Local-Control': token, 'Content-Type': 'application/json',
                               'Origin': origin}
                    body = None if update is None else json.dumps(update)
                    conn.request('GET' if body is None else 'POST', url, body, headers)
                    r = conn.getresponse()
                    assert r.status == expected, r.status
                    assert r.getheader('Cache-Control') == 'no-store'
                    return r.read()
                finally:
                    conn.close()

            assert b'id="start" disabled' in call(200, '/', '')
            for label in ('Help preserve the network', 'Aider à préserver le réseau'):
                assert label.encode() in call(200, '/panel.js', '')
            call(403, token='')
            state = json.loads(call(200))
            assert state['status'] == {'phase':'off', 'serving':False}
            assert not state['settings']['enabled'] and not state['authorized']
            assert not state['filesPresent'] and state['free'] > 0
            assert b'id="draft"' in call(200, '/', '')
            assert b'id="setup"' in call(200, '/', '')
            prefs = dict(state['settings'], disk=64*2**20, through=2)
            call(403, update=prefs, origin='https://example.invalid')
            call(409, update=dict(prefs, enabled=True))
            call(409, update=dict(prefs, traffic=-1))
            assert json.loads(call(200, update=prefs))['settings'] == prefs
            assert json.loads((path/'settings.json').read_bytes()) == prefs
            assert not (path/'transport.key').exists() and not list((path/'ipfs').iterdir())
        finally:
            client.terminate()
            client.wait(timeout=10)
        assert client.returncode == 0 and not control.exists()
    print('loopback dashboard · EN/FR labels · off · settings persisted · start refused', flush=True)


def main():
    assert __debug__
    os.umask(0o077)
    build=runpy.run_path(str(HERE/'start.py'))['inputs']()
    assert build['BEACON']=='8e862ea67804f44df086e7b6ad62d0e9d4843a29c77bf5e430b696fe0456d539'
    print('mirror2 overlay files verified · unsigned',flush=True)
    # The external installer and archive witness do not change the mirror2 ZIP.
    trial = HERE.parents[2]/'commission/archive_trial'
    subprocess.run([sys.executable,'-I','-B',trial/'check_release.py'],check=True,timeout=20)
    subprocess.run(['node',trial/'check_routes.mjs'],check=True,timeout=20)
    for source in ('panel.js','mirror.mjs','storage.mjs','resources.mjs','check_survival.mjs'):
        subprocess.run(['node','--check',HERE/source],check=True)
    for check_name in ('test_survival.mjs','test_resources.mjs'):
        subprocess.run(['node',HERE/check_name],check=True,timeout=30)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        panel(root/'panel')
        source = root/'source'
        source.mkdir(mode=0o700)
        check = runpy.run_path(str(HERE/'../retention/check_socket.py'))
        data, sizes, links, receipt = check['prepare'](HERE/'../../beacon/evidence/h11.json.xz', source)
        assert len(sizes) == 46 and len(links) == 10
        (root/'target.json').write_bytes(data)
        subprocess.run(['node', HERE/'test_transport.mjs', root, receipt, links[0]], check=True, timeout=95)


if __name__ == '__main__':
    main()
