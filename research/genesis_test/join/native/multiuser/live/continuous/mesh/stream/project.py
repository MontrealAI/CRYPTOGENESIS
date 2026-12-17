"""Re-index an independently pinned join-native-history-1 prefix for stream2.
Input remains read-only. This adapter is for existing bounded v1 manifests only.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile

from proof_mirror import raw, cid, local, PARTS, prefix, require, publish


def convert(source, anchor, dest):
    pins, root = anchor['pins'], anchor['root']
    manifest = json.loads(local(source, root))
    n = len(manifest['seals'])
    require(set(manifest)=={'profile','schema',*PARTS} and manifest['schema']=='join-native-history-1'
            and all(len(manifest[k])==n for k in PARTS) and n>0 and
            cid(prefix(manifest,1))==pins['cid'], 'Unexpected v1 input')
    dest.mkdir(mode=0o700)
    profile = manifest['profile']
    for key in (profile, pins['cid']):
        publish(dest/key, local(source,key))
    prev = None
    for h in range(1,n+1):
        refs = {k:manifest[k][h-1] for k in PARTS}
        for key in refs.values():
            publish(dest/key,local(source,key))
        chunk = raw(dict(schema='node-native-chunk-1',height=h,previous=prev,profile=profile,**refs))
        prev = cid(chunk)
        publish(dest/prev,chunk)
    cp = json.loads(local(dest,refs['checkpoints']))
    target = dict(schema='node-native-target-1', height=n, chain=pins['chain'], first=pins['cid'],
                  root=prev, tip=cp['statement']['block_id'])
    publish(dest/'target.json',raw(target))
    publish(dest/'pins.json',raw(pins))
    return target


def verify(home, source, anchor, receipt):
    with tempfile.TemporaryDirectory() as tmp:
        cache = Path(tmp)/'observer'
        cache.mkdir(mode=0o700)
        public = Path(tmp)/'source'
        target = convert(source, anchor, public)
        args = ['sh', home/'current/stream.sh', 'once', cache, public,
                public/'pins.json', sha256(raw(anchor['pins'])).hexdigest(),
                public/'target.json', sha256(raw(target)).hexdigest(), '--receipt', receipt]
        report = json.loads(subprocess.check_output(args, timeout=300).splitlines()[-1])
        require(report['tip']==target['tip'] and report['root']==target['root'] and
                report['proof']['cid']==receipt, 'Different receipt or tip')
        return dict(v1_root=anchor['root'], **report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('home', type=Path)
    parser.add_argument('source', type=Path)
    parser.add_argument('anchor', type=Path)
    parser.add_argument('digest')
    parser.add_argument('receipt')
    args = parser.parse_args()
    data = args.anchor.read_bytes()
    require(sha256(data).hexdigest()==args.digest,'Unconfirmed input')
    print(json.dumps(verify(args.home,args.source,json.loads(data),args.receipt)))
