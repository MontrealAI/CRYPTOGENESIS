"""Byte accounting for the published Debian v1 layout on the fixed h516 archive.
No controller, signing roles, chain replay, mock transactions or external traffic.
"""
import base64
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

ARCHIVE = 'a96c9ee1963c241003058d86978851bda27ef78089f660c1c45a4ff18ef589e0'


def raw(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()


def cid(data):
    return 'b'+base64.b32encode(bytes([1,85,18,32])+sha256(data).digest()).decode().lower().rstrip('=')


def measure(archive):
    with archive.open('rb') as f:
        assert file_digest(f,'sha256').hexdigest() == ARCHIVE
    with ZipFile(archive) as z:
        t = json.loads(z.read('target-516.json'))
        pins = json.loads(z.read('pins.json'))
        cursor, rows = t['root'], []
        while cursor:
            chunk = z.read(cursor)
            assert cid(chunk) == cursor
            row = json.loads(chunk)
            rows.append(row)
            cursor = row['previous']
        assert len(rows) == 516
        m = dict(schema='join-native-history-1',profile=row['profile'],seals=[],receipts=[],checkpoints=[])
        seen, total, encoded, prefix_bytes, cumulative, last_size = set(),0,0,0,0,0
        small = {}

        def add(k, value):
            nonlocal total,encoded
            assert cid(value) == k
            if k in seen:
                return
            encoded += len(raw({k:value.decode()}))-2 + int(bool(seen))
            total += len(value)
            seen.add(k)
            if len(seen)<=9:
                small[k] = value.decode()

        add(m['profile'],z.read(m['profile']))
        for h,row in enumerate(reversed(rows),1):
            assert row['height'] == h and m['profile'] == row['profile']
            for name in ('seals','receipts','checkpoints'):
                k = row[name]
                m[name].append(k)
                add(k,z.read(k))
            buf = raw(m)
            key = cid(buf)
            add(key,buf)
            if key in z.namelist():
                assert z.read(key) == buf
            if h==1:
                assert key == pins['cid']
            prefix_bytes += len(buf)
            previous, last_size = last_size, len(raw(dict(blocks={},pins=pins,root=key)))+encoded
            if h<=2:
                assert last_size == len(raw(dict(blocks=small,pins=pins,root=key)))
            cumulative += last_size

        assert key == 'bafkreialo3sr3jbkdccehyoblrwi2cjz3vy5yk2tkitkwv457fawsqtomi'
        return dict(scope='h516 proof bytes in Debian v1 serialization. No measured host workload.',
            v1_object_count=len(seen),v1_object_payload_bytes=total,
            all_v1_manifest_bytes=prefix_bytes, final_reader_json_bytes=last_size,
            prior_reader_json_bytes=previous,
            public_payload_plus_two_atomic_reader_versions=total+last_size+previous,
            logical_bytes_if_reader_written_once_per_height=cumulative)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    print(json.dumps(measure(Path(sys.argv[1])),indent=2))
