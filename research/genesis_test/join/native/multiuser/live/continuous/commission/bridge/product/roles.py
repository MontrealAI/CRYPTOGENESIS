"""Prepare private roles offline. No bind, discovery, approval or activation."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT/'bridge')]


def require(ok):
    if not ok:
        raise ValueError('Invalid private NODE profile')


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def read_profile(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_uid == os.getuid())
    with path.open('rb') as f:
        raw = f.read(16385)
    require(len(raw) <= 16384)
    obj = json.loads(raw, object_pairs_hook=unique)
    require(type(obj) is dict and set(obj) == {'schema', 'gateway', 'relay'}
            and obj['schema'] == 'private-node-1')
    gateway, relay = obj['gateway'], obj['relay']
    require(gateway is not None or relay is not None)
    if gateway is not None:
        from wifi_origin import hostname, private
        require(type(gateway) is dict and set(gateway) == {'authority', 'local', 'witnesses'})
        require(hostname('https://' + gateway['authority'] + '/') == gateway['authority'])
        require(type(gateway['local']) is str)
        local = private(gateway['local'])
        peers = gateway['witnesses']
        require(type(peers) is list and 1 <= len(peers) <= 8 and all(type(p) is str for p in peers))
        addresses = set(map(private, peers))
        require(len(addresses) == len(peers) and local not in addresses
                and all(p.version == local.version for p in addresses))
    if relay is not None:
        require(type(relay) is dict and set(relay) == {'address', 'port', 'peers'}
                and type(relay['port']) is int and type(relay['peers']) is list)
        for item in relay['peers']:
            require(type(item) is dict and set(item) == {'ip', 'id'}
                    and all(type(v) is str for v in item.values()))
        subprocess.run([ROOT/'node', ROOT/'prepare-relay.mjs'], input=json.dumps(relay).encode(),
                       cwd=ROOT, env={'PATH': '/usr/bin:/bin'}, timeout=20, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return obj, hashlib.sha256(raw).hexdigest()


def prepare(path, home):
    obj, pin = read_profile(path)
    result = dict(profile_sha256=pin, relay='off', gateway='off', active=False)
    if obj['relay'] is not None:
        result['relay'] = 'created-stopped'
    if obj['gateway'] is not None:
        from gateway import create_gateway
        from preserve_reader import PINS, digest
        reader = create_gateway(home, home/'inactive-no-trial', obj['gateway']['authority'])
        require({k: digest(v) for k,v in reader.static.items()} == PINS and len(reader.proofs) == 9)
        result['gateway'] = 'created-detached'
    return result


if __name__ == '__main__':
    try:
        require(os.geteuid() != 0 and sys.flags.isolated)
        import tempfile
        report = prepare(ROOT/'roles.json', Path.home()/'.sovereign-omega-historical-test-v1')
        message = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>SOVEREIGN Ω NODE ∞</title><body style="background:#091527;color:#94f0d5;font:18px/1.7 system-ui;padding:6vw;overflow-wrap:anywhere">
<h1>SOVEREIGN Ω NODE ∞</h1><h2>Prepared offline · Préparation hors ligne</h2>
<p>Relay / Relais · {relay}<br>Gateway / Passerelle · {gateway}</p>
<p>No listener started. No deployment approval.<br>Aucun service démarré. Déploiement non autorisé.</p>
<p>Profile SHA-256 · Empreinte du profil<br><code>{profile_sha256}</code></p></body>"""
        with tempfile.NamedTemporaryFile(dir=ROOT, mode='w', delete=False) as f:
            f.write(message.format(**report))
        os.replace(f.name, ROOT/'Prepared.html')
        print(json.dumps(report))
    except Exception:
        sys.exit('Profile unavailable. Check private settings, dependencies and local pins. / Vérifiez le profil et les blocs.')
