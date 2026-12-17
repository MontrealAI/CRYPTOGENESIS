"""Produce the retired reader from the immutable v4 kit. Use a separate build output."""
from pathlib import Path
import hashlib
import json
import shutil
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def reader():
    src = (BASE / 'watch.js').read_text()
    # Retain the certifier and receipt UI byte-for-byte from the verified v4 source.
    assert sha(src.encode()) == json.loads((BASE / 'evidence/reader-v4.json').read_text())['client/watch.js']
    common = src[:src.index('function disable()')] + src[src.index('function stamp('):src.index('async function launch()')]
    common = common.replace('let current,waiting=true,verifiedTip,session,lease,deadline,readerBusy=false',
                            'let current,session,readerBusy=false')
    common = common.replace("['Watch live','Suivre en direct']", "['Block 1','Bloc 1']")
    common = common.replace("['Shared timeline','Fil partagé']", "['Certified history','Historique certifié']")
    rows = src[src.index('  if(tx)show(selected)'):src.index("  line(el('facts'),'p',live?")]
    return (common + 'function renderRows({events,last,selected,tx,room,roots,seen,cfg,root}){\n'
            + rows + '}\n' + (HERE / 'entry.js').read_text())


def build(kit, dest):
    client = dest / 'client'
    client.mkdir(parents=True)
    (dest / 'server').mkdir()
    hashes = json.loads((BASE / 'evidence/reader-v4.json').read_text())
    for key, expected in hashes.items():
        if not key.startswith('client/'):
            continue
        name = key[7:]
        if name in ('phone.css', 'phone.js', 'wallet.html'):
            continue
        data = (kit / name).read_bytes()
        if sha(data) != expected:
            raise ValueError(name)
        out = client / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
    page = (client / 'index.html').read_text()
    page = page.replace('Watch live','Block 1').replace('id="join"','hidden id="join"')
    page = page.replace('src="watch.js"', 'src="watch.js?v=5"')
    page = page.replace('7754045907','7754704791')
    (client / 'index.html').write_text(page)
    (client / 'watch.js').write_text(reader())
    # A wallet bookmark cannot open an unrelated chain or silently create a fresh wallet.
    shutil.copy(HERE / 'wallet.html', client)
    shutil.copy(HERE / 'archive.mjs', dest / 'server/index.js')
    return {str(p.relative_to(dest)): sha(p.read_bytes()) for p in sorted(dest.rglob('*')) if p.is_file()}


if __name__ == '__main__':
    print(json.dumps(build(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2))
