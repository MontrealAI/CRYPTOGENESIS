"""Read existing certified data only. Never start the signer or alter a fixture."""
import argparse
from collections import Counter
from contextlib import closing
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent/'archive_trial'), str(HERE.parent/'continuity')]
from installed import bind
from release import SPEC, check, sha

REGISTRY = '07581f1de7e0b86da65d9038becba669b3f5184e838fe761a8b79ccb140d8068'
FIRST = 'bafkreiexhqn6qxwq2ficg4x5k6hsxzps75vdoickpvw2kxacepzabpygpy'
LAST = 'bafkreihiofnf3nugb6j3ych6acbyk7avgukcnbwogblh25yetvtbaczspa'
EARLY = 'bafkreiccg6xtmnaqaq5afjeow4ot7tlfftj4o2j4iomztfwpe4jkhj2fta'
LINK = 'bafkreiatfbvoyjuap4gzhojkgfov6faatiacq3midcplzrgdchvk76fy3a'
QUOTA = 512 << 20


def registry(path):
    import continuity
    from publisher import PARTS, raw
    d = continuity.source(path, REGISTRY)
    profile = raw({k:d[k] for k in ('genesis', 'chain', 'pin', 'policy')})
    cp = d['checkpoints'][0]
    pins = dict(chain=d['chain'], cid=FIRST, height=1, pin=d['pin'],
                tip=cp['statement']['block_id'], head=sha(raw(cp)))
    rows = [{k:raw(d[k][i]) for k in PARTS} for i in range(19)]
    return pins, profile, rows


def audit_registry(archive, directory):
    import publisher
    from publisher import Follower, Publisher, raw
    from prefix import recover_link
    pins, profile, rows = registry(archive)
    def open_store(floor=None):
        return closing(Publisher(directory, pins, profile, QUOTA, EARLY, floor))
    def inject(row, path, change):
        value = json.loads(row[path[0]])
        parent = value
        for key in path[1:-1]:
            parent = parent[key]
        parent[path[-1]] = change(parent[path[-1]])
        return dict(row, **{path[0]:raw(value)})
    refused = []
    marker = directory/'beacon.json'
    def reject(label, row, crash=False):
        original = marker.read_bytes()
        with open_store() as p:
            try:
                if crash:
                    write = publisher.publish
                    def cut(path, data):
                        if path == marker:
                            raise OSError('interrupted')
                        write(path, data)
                    with patch.object(publisher,'publish',cut):
                        p.append(row)
                else:
                    p.append(row)
            except (ValueError, TypeError, KeyError, OSError) as exc:
                check(isinstance(exc, OSError) == crash, label)
                check(p.stopped and marker.read_bytes() == original, 'Advanced on rejection')
                refused.append(label)
            else:
                raise ValueError('Accepted '+label)
    facts = []
    with open_store() as p:
        for row in rows[:14]:
            event, item = p.append(row)
            facts.append(item)
        floor = event['target']
    check(facts[13]['votes'] == ['seat-a','seat-b','seat-c'] and
          'seat-c' not in facts[13]['roster'], 'Replacement height')
    new = rows[14]
    cert = ['seals','native_block','certificate']
    reject('stale', rows[13])
    reject('skipped', rows[15])
    reject('changed settlement', dict(new, receipts=rows[13]['receipts']))
    reject('wrong checkpoint', dict(new, checkpoints=rows[13]['checkpoints']))
    reject('short certificate', inject(new,cert,lambda x:dict(list(x.items())[:2])))
    reject('removed seat', inject(new,cert,lambda x:{('seat-c' if k=='seat-e' else k):v for k,v in x.items()}))
    for phase in ('prevotes', 'precommits'):
        reject('short '+phase, inject(new,['seals',phase,'signatures'],lambda x:dict(list(x.items())[:2])))
    reject('wrong signature', inject(new,cert,lambda x:dict(x, **{'seat-e':x['seat-b']})))
    reject('missing receipts', dict(new, receipts=b'[]'))
    reject('noncanonical', dict(new, receipts=new['receipts']+b' '))
    reject('extra data', dict(new, extra=b'{}'))
    reject('interrupted before marker', new, True)
    with open_store(floor) as p:
        check(p.reader.height == 14, 'Recovery point')
        for row in rows[14:]:
            event, item = p.append(row)
            facts.append(item)
        check(facts[14]['new_objects'] == 0, 'Reused staged objects')
        check(event['target']['root'] == LAST and event['proof']['cid'] == EARLY, 'Projection')
    with closing(Follower(directory,pins,QUOTA,EARLY,event['target'])) as reader:
        decoded = reader.recover()
        check(decoded['executed'] == 19 and decoded['target'] == event['target']
              and decoded['proof'] == event['proof'] and recover_link(reader,LINK), 'Readback')
    groups = Counter((tuple(it['prior']),tuple(it['votes'])) for it in facts)
    check(len(groups) == 3 and all(r['native_quorum'] == 3 for r in facts), 'Roster history')
    print(json.dumps(dict(scope='archived registry', groups=[
        dict(pre_block=k[0], votes=k[1], blocks=v) for k,v in groups.items()],
        refused=refused, restart=14, original_link=LINK, proof=decoded['proof'],
        target=decoded['target'], writes=False, live_quorum=False),sort_keys=True))


def audit_long(source, directory):
    from publisher import Publisher, PARTS, native, local
    from prefix import recover_link
    pins = native.pinned(source/'pins.json', SPEC['pins_sha256'])
    target = native.pinned(source/'target-516.json', SPEC['target_sha256'])
    native.validate(target, pins)
    key = target['root']
    voting = Counter()
    proposers = Counter()
    with tempfile.TemporaryFile() as index:
        for height in range(target['height'],0,-1):
            chunk = json.loads(local(source,key))
            native.check_chunk(chunk,height,chunk['profile'])
            index.write(key.encode('ascii'))
            key = chunk['previous']
        profile = local(source,chunk['profile'])
        with closing(Publisher(directory,pins,profile,QUOTA,SPEC['receipt'])) as p:
            for height in range(1,target['height']+1):
                index.seek(-59*height,2)
                key = index.read(59).decode('ascii')
                chunk = json.loads(local(source,key))
                event, facts = p.append({k:local(source,chunk[k]) for k in PARTS})
                check(event['target']['root'] == key and event['executed'] == 1, 'Chunk identity')
                seal = json.loads(local(directory,chunk['seals']))
                voters = tuple(facts['votes'])
                check(all(tuple(sorted(seal[phase]['signatures'])) == voters
                          for phase in ('prevotes', 'precommits')), 'Different phase voters')
                voting[voters] += 1
                proposers[(seal['proposal']['validator'],seal['proposal']['round'])] += 1
                check(facts['new_objects'] == (6 if height == 1 else 4), 'Unexpected object count')
            check(event['target'] == target and event['bytes_on_disk'] == 285468728, 'Closed head')
            check(event['proof']['ids'] == [SPEC['tx']] and
                  recover_link(p.reader,SPEC['link']) == local(source,SPEC['link']), 'Original receipt')
            check(voting == {('seat-a','seat-b','seat-c'):516} and
                  proposers == {('seat-'+n,0):129 for n in 'abcd'}, 'Unexpected archived participation')
            print(json.dumps(dict(scope='closed archive',state=event,last=facts,
                                  proposers=[dict(seat=k[0],round=k[1],blocks=v) for k,v in proposers.items()],
                                  same_phase_and_native_votes=[dict(seats=k,blocks=v) for k,v in voting.items()],
                                  objects=4*target['height']+2,field=False),sort_keys=True))


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser()
    p.add_argument('app',type=Path)
    p.add_argument('registry',type=Path)
    p.add_argument('--long',type=Path)
    a = p.parse_args()
    bind(a.app.resolve())
    with tempfile.TemporaryDirectory() as temp:
        audit_registry(a.registry,Path(temp))
    if a.long:
        with tempfile.TemporaryDirectory() as temp:
            audit_long(a.long,Path(temp))


if __name__ == '__main__':
    main()
