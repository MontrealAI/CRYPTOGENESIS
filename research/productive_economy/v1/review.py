"""Independent archive inspection. No extraction to the filesystem, no producer imports."""
import argparse
import gzip
import hashlib
import io
import json
import lzma
from pathlib import Path
import stat
import tarfile
import zipfile
import zlib

ROOT = Path(__file__).resolve().parent
WORK = '4941082d0f9dd118fda81a9e14f6bf72f40b2d2ba1b006a063aed9243ece5c3e'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def orders():
    data = (ROOT / 'work.json').read_bytes()
    require(sha(data) == WORK, 'order manifest was changed')
    work = json.loads(data)
    require(sha((ROOT / 'acceptance.md').read_bytes()) == work['policy_sha256'], 'policy was changed')
    return work


def identity(data):
    blob = b'blob %d\0' % len(data) + data
    return {'sha256': sha(data), 'bytes': len(data),
            'git_blob': hashlib.sha1(blob, usedforsecurity=False).hexdigest()}


def references(files):
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as z:
        for name, data in files.items():
            info = zipfile.ZipInfo(name)
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, zipfile.ZIP_DEFLATED, 9)
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w', format=tarfile.USTAR_FORMAT) as t:
        for name, data in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(data)
            t.addfile(member, io.BytesIO(data))
    return output.getvalue(), gzip.compress(stream.getvalue(), compresslevel=9, mtime=0)


def inspect_archive(raw, expected):
    remaining = dict(expected)
    contents = {}

    def expect(name, length):
        require(name in remaining, 'unexpected or duplicate member')
        require(remaining.pop(name)['bytes'] == length, 'wrong member size')

    if raw.startswith(b'PK\003\004'):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for m in z.infolist():
                require(m.filename == m.orig_filename and not m.is_dir() and
                        m.compress_type == zipfile.ZIP_DEFLATED and not (m.flag_bits & 1)
                        and stat.S_IFMT(m.external_attr >> 16) in (0, stat.S_IFREG), 'invalid ZIP entry')
                expect(m.filename, m.file_size)
                contents[m.filename] = z.read(m)
    else:
        if raw.startswith(b'\x1f\x8b'):
            decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
        elif raw.startswith(b'\xfd7zXZ\x00'):
            decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=128 << 20)
        else:
            raise ValueError('unsupported format')
        limit = sum(d['bytes'] for d in expected.values()) + 65536
        data = decoder.decompress(raw, max_length=limit + 1)
        require(len(data) <= limit and decoder.eof and not decoder.unused_data, 'invalid stream')
        with tarfile.open(mode='r:', fileobj=io.BytesIO(data)) as t:
            for member in t:
                require(member.type in (tarfile.REGTYPE, tarfile.AREGTYPE) and
                        member.sparse is None and not member.linkname and not member.pax_headers,
                        'invalid tar entry')
                expect(member.name, member.size)
                contents[member.name] = t.extractfile(member).read()
            tail = data[t.offset:]
            require(len(tail) >= 1024 and not any(tail), 'nonzero or missing tar end')
    require(not remaining, 'incomplete order')
    for name, value in contents.items():
        require(identity(value) == expected[name], 'restored bytes mismatch')
    return {name: contents[name] for name in expected}


def review(batch, path):
    work = orders()
    expected = {n: work['files'][n] for n in work['batches'][batch]}
    raw_bytes = sum(item['bytes'] for item in expected.values())
    with Path(path).open('rb') as stream:
        raw = stream.read(raw_bytes + 1)
    require(0 < len(raw) <= raw_bytes, 'transfer exceeds uncompressed size')
    files = inspect_archive(raw, expected)
    # Recompute controls from validated recovered bytes. No private or live source is needed.
    zip_data, gzip_data = references(files)
    require(len(raw) <= min(len(zip_data), len(gzip_data)), 'ordinary baseline wins')
    return dict(batch=batch, bytes=len(raw), sha256=sha(raw), raw_bytes=raw_bytes, files=len(files),
                zip_bytes=len(zip_data), gzip_bytes=len(gzip_data), status='PASS')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', choices=['H05', 'H10', 'H15'])
    parser.add_argument('path', type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(review(args.batch, args.path), sort_keys=True))
    except (ValueError, OSError, EOFError, KeyError, zipfile.BadZipFile, tarfile.TarError,
            zlib.error, lzma.LZMAError) as error:
        print(json.dumps(dict(status='REJECT', reason=str(error))))
        raise SystemExit(1)
