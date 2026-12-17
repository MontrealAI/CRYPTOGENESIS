"""Integrate the released Debian kit, #200 participant and #205 turn admission offline."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
SHA = lambda data: hashlib.sha256(data).hexdigest()
PINS = {
    'gap.py': '0500eae699e890911b08433522566b1110ca56c68b2a8870d97822042aa17568',
    'relay.py': 'dcd9c81c7630aab6bb439422674c4a6d80af6a9aab54e54054cc5b8993ddf754',
    'turn.js': '7d358b9898d07e90c538d9a01efbb342b04481a1441b35a543344afbb7aa0eec',
    'exercise_wallets.py': '6aeef69cc4c5ed295838dab72d125f8d0c48ea426ba1d67b272f662fa426fc66',
    'trial.sh': '979363a37f9a03a85be43d0711805221db1b1bf94ac8121d32e616d6c6f7d6d7',
}


def edit(text, before, after):
    if text.count(before) != 1:
        raise ValueError(before)
    return text.replace(before, after)


def inventory(folder):
    return {str(p.relative_to(folder)): SHA(p.read_bytes()) for p in sorted(folder.rglob('*')) if p.is_file()}


def build(assets, app, overlap, out):
    checks = (assets/'SHA256SUMS').read_bytes()
    if SHA(checks) != '440958b63e6bb876e781b509960879afeda3e4968e8db0579c24b91fdedb292c':
        raise ValueError('Release checksum file')
    for line in checks.decode().splitlines():
        expected, name = line.split()
        if SHA((assets/name).read_bytes()) != expected:
            raise ValueError(name)
    manifest = (HERE.parents[2]/'routes/community/evidence/app.json').read_bytes()
    if (SHA(manifest) != 'f802c41a321f5cd5aae8837ebf0e62ada9e67e9805ea4e07c44cbf2feab004a5' or
            inventory(app) != json.loads(manifest)):
        raise ValueError('Wrong #200 browser')
    for name, value in PINS.items():
        if SHA((overlap/name).read_bytes()) != value:
            raise ValueError(name)
    out.mkdir(mode=0o700)
    client = out/'web'
    shutil.copytree(app, client)
    for name in ['relay.py', 'trial.sh', 'exercise_wallets.py']:
        shutil.copyfile(overlap/name, out/name)
    for name in ['edge.py', 'anchor.py']:
        shutil.copyfile(HERE/name, out/name)
    turn = (overlap/'turn.js').read_text().replace("api+'/turn/'", "location.origin+'/turn/'")
    phone = (app/'phone.js').read_text()
    phone = edit(phone, "say('start');await sync();if(view.known||pending)return",
                 "if(view.known||pending)return;await reserve();await sync();if(view.known||pending)return")
    phone = edit(phone, "say('start');await sync()\n if(pending||nonce", "await reserve();await sync()\n if(pending||nonce")
    phone = edit(phone, "say('start');await sync();if(pending)await resume();",
                 "say('start');await sync();if(pending){if(!pending.queued&&!pending.lookupOnly)await reserve();await resume()}")
    phone = edit(phone, "finally{busy=false;draw()}\n}\nasync function open",
                 "finally{await releaseTurn();busy=false;draw()}\n}\nasync function open")
    phone = edit(phone, 'pending.sent=true;await store', 'allow(turn&&routes.status().gateway===location.origin);pending.sent=true;await store')
    (client/'phone.js').write_text(phone+'\n'+turn)
    network = edit((app/'network.js').read_text(), "headers:{'Content-Type':'application/json'}",
                   "headers:{'Content-Type':'application/json','X-TEST-Turn':turn}")
    (client/'network.js').write_text(network)
    watch = edit((app/'watch.js').read_text(), " for(;;){\n  try{\n   const f=await jsonRead('/feed/'+room)",
                 " for(;;){\n  let reading=true\n  try{\n   const f=await jsonRead('/feed/'+room)\n   reading=false")
    watch = edit(watch, "   release();waiting=true;lease=null;disable();el('pending').hidden=true;status(paused)",
                 "   if(!reading||!verifiedTip||!latest||state?.height!==latest.roots.length)release()\n"
                 "   renewed=null;waiting=true;lease=null;disable();el('pending').hidden=true;status(paused)")
    (client/'watch.js').write_text(watch)
    # One common queue on the trusted side of all ingress. Only same-origin POST in this profile.
    discovery = edit((app/'discovery.js').read_text(), "&&gateway&&d.gateways.includes(gateway)",
                     "&&gateway===location.origin&&d.gateways.includes(gateway)")
    (client/'discovery.js').write_text(discovery)
    trial = (overlap/'trial.sh').read_text()
    trial = edit(trial, 'mode=$'+'{2:-baseline}', 'mode=$'+'{2:-candidate}\n[[ "$mode" == candidate || "$mode" == gap ]]')
    trial = edit(trial, 'D=$(mktemp -d)', 'D=$'+'{RESUME_LAB:-$(mktemp -d)}')
    trial = edit(trial, 'mkdir -p "$HOME"', 'if [[ -z "$'+'{RESUME_LAB:-}" ]];then\nmkdir -p "$HOME"')
    trial = edit(trial, './run commission-room', './run commission-room\nelse\n ./run sealed\nfi')
    trial = edit(trial, 'until test -s "$X/out/feed";do',
        'until jq -e \' .online==3 and .closed==false \' "$X/out/feed" >/dev/null 2>&1;do')
    gap = (overlap/'gap.py').read_text()
    gap = edit(gap, "BASE+'/?en'", "BASE+'/?en&net='+os.environ['NET_PIN']")
    gap = edit(gap, "BASE+'/?fr#receipt/'", "BASE+'/?fr&net='+os.environ['NET_PIN']+'#receipt/'")
    (out/'gap.py').write_text(gap)
    trial = edit(trial, '/usr/bin/python3 -u "$H/relay.py" "$K" "$source_spool" &',
                 'if [[ ! -e "$D/pin" ]];then env -u PYTHONPATH python "$H/anchor.py" "$K" "$X" "$D";fi\n'
                 ' export NET_PIN=$(cat "$D/pin")\n /usr/bin/python3 -u "$H/edge.py" "$K" "$source_spool" "$D" &')
    (out/'test.sh').write_text(trial)
    test = (overlap/'exercise_wallets.py').read_text()
    test = edit(test, 'await p.goto(BASE+(', "await p.goto(BASE+(")
    test = edit(test, "if i%2 else '/?en'))", "if i%2 else '/?en')+'&net='+__import__('os').environ['NET_PIN'])")
    test = edit(test, "p.set_default_timeout(150000)", """p.set_default_timeout(130000)
        p.on('pageerror', lambda e: print('browser error', str(e)[:110]))
        p.on('response', lambda r: print('HTTP', r.status, r.url.split('?')[0][:48]) if r.status>=400 and r.status!=429 else None)""")
    from checks import adapt
    test, gap = adapt(test, gap)
    (out/"gap.py").write_text(gap)
    (out/'exercise_wallets.py').write_text(test)
    (out/'BUILD.json').write_text(json.dumps(dict(release=SHA(checks), wallet=SHA(manifest),
        overlap=PINS, files=inventory(out)), sort_keys=True, indent=2)+'\n')
    print('Build', SHA((out/'BUILD.json').read_bytes()))
    target = out.with_suffix('.zip')
    with ZipFile(target, 'x') as z:
        for path in sorted(inventory(out)):
            info = ZipInfo(path)
            info.external_attr = 0o100644 << 16
            z.writestr(info, (out/path).read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=6)
    print('ZIP', SHA(target.read_bytes()))


if __name__ == '__main__':
    build(*map(Path, sys.argv[1:]))
