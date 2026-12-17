"""An internally consistent set of raw CIDs must never replace native verification."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from archive import check, cid, raw, local, publish


def denied(call, message):
    try:
        call()
    except ValueError as exc:
        if message not in str(exc):
            raise
        print('REFUSED', message)
        return
    raise AssertionError('Unexpected acceptance')


source = Path(sys.argv[1])
anchor = json.loads((source/'anchor.json').read_bytes())
pins, root = anchor['pins'], anchor['root']
with TemporaryDirectory() as temp:
    directory = Path(temp)
    for path in source.glob('bafkrei*'):
        publish(directory/path.name, local(source, path.name))
    manifest = json.loads(local(directory, root))
    old = dict(height=13, root=root)
    denied(lambda: check(directory, pins, anchor['events'][11]['root'], old), 'Broken ancestry')
    # Correctly content-addressed objects, real settlement, wrong block.
    manifest['receipts'][-1] = manifest['receipts'][-2]
    data = raw(manifest)
    impostor = cid(data)
    publish(directory/impostor, data)
    denied(lambda: check(directory, pins, impostor, old), 'Broken ancestry')
    denied(lambda: check(directory, pins, impostor), 'Receipt differs from the native settlement proof')
    (directory/manifest['checkpoints'][-1]).unlink()
    denied(lambda: check(directory, pins, root), 'Missing archived object')
    assert not (directory/'head').exists()
