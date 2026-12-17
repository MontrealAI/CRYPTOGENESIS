"""Bounded reader for the atomic public projection of the pinned Debian TEST exchange.

Keep the producer and the original write paths unchanged. Never read a signer directory.
Only the terminal v1 manifest commits the object columns. Intermediate feed rows are hints.
"""
import base64
from contextlib import contextmanager
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'adapter'))
from linked_front import CID, PARTS, raw, require

WINDOW = 16384
PAGE = 128
WIDTH = 62  # One 59-character raw CID, quotes and comma in the pinned v1 encoding.
MAX = 2**53-1
TX = re.compile('[0-9a-f]{64}')


@contextmanager
def opened(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb',
                   buffering=0) as f:
        info = os.fstat(f.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_size > 0, 'Expected published file')
        yield f.fileno(), info.st_size


def span(fd, at, size):
    require(0 < size <= WINDOW and at >= 0, 'Invalid slice')
    data = os.pread(fd, size, at)
    require(len(data) == size, 'Short slice')
    return data


def edge_rows(path, pins):
    # Each entry in the original exchange is a flat single-transaction dictionary.
    # Decode two bounded ends from the SAME opened file even during atomic replacement.
    with opened(path) as (fd, size):
        front = span(fd, 0, min(size, WINDOW))
        if size <= WINDOW:
            selected = front
        else:
            tail = span(fd, size-WINDOW, WINDOW)
            left = front.index(b'},{"chain":') + 1
            right = tail.rindex(b',{"chain":')
            require(left <= size-WINDOW+right, 'Invalid feed layout')
            selected = front[:left] + tail[right:]
    f = json.loads(selected)
    require(raw(f) == selected and set(f)-{'publisher'} ==
            {'beat','closed','entries','online','pending','renewal','until'}, 'Unexpected feed')
    rows = f.pop('entries')
    require(type(rows) is list and rows, 'Empty projection')
    first, end = rows[0], rows[-1]
    for row in (first, end):
        require(set(row) == {'chain','cid','height','ids','requests'} and
                row['chain'] == pins['chain'] and CID.fullmatch(row['cid']) and
                type(row['height']) is int and 1 <= row['height'] <= MAX and
                all(type(row[k]) is list and len(row[k]) == 1 and TX.fullmatch(row[k][0])
                    for k in ('ids','requests')), 'Wrong source entry')
    require(first['height'] == 1 and first['cid'] == pins['cid'] and
            (end['height'] == len(rows) if size <= WINDOW else end['height'] > 2),
            'Wrong initial commitment or height')
    require(type(f['closed']) is bool and type(f['online']) is int and 0 <= f['online'] <= 4 and
            all(type(f[k]) is int and 0 <= f[k] <= MAX for k in ('beat','until')) and
            (f['pending'] is None or TX.fullmatch(f['pending'])) and
            (f['renewal'] is None or CID.fullmatch(f['renewal'])), 'Wrong lease metadata')
    return f, end


def closed():
    return dict(closed=True, online=0, beat=0, until=0, renewal=None, pending=None)


def held(public, generation):
    if not isinstance(generation, str) or not re.fullmatch('[0-9a-f]{32}', generation):
        return False
    try:
        with opened(public/'publisher') as (fd, size):
            try:
                fcntl.flock(fd, fcntl.LOCK_NB | fcntl.LOCK_SH)
            except BlockingIOError:
                return size == 32 and span(fd, 0, size) == generation.encode()
    except OSError:
        pass
    return False


def snapshot(public, pins):
    try:
        _, saved = edge_rows(public/'certified', pins)
    except FileNotFoundError:
        saved = None
    try:
        meta, row = edge_rows(public/'feed', pins)
    except FileNotFoundError:
        if not saved:
            raise
        return closed(), saved
    if saved:
        if saved['height'] > row['height']:
            return closed(), saved
        if saved['height'] == row['height']:
            require(saved == row, 'Publisher conflict')
    stamp = meta.pop('publisher', None)
    now = time.time_ns() // 1_000_000
    if (meta['closed'] or meta['online'] != 3 or not meta['renewal'] or
            abs(now-meta['beat']) > 45000 or now >= meta['until'] or not held(public, stamp)):
        return closed(), row
    meta['until'] = min(meta['until'], now+120000)
    return meta, row


class Manifest:
    """Read equal-length fixed-width CID columns. No growing array or v1 HTTP download."""
    def __init__(self, fd, size, count):
        self.fd, self.n, self.offsets = fd, count, {}
        width = count*WIDTH-1
        # Layout is canonical sorted JSON. No whitespace, escapes or alternate CID codec.
        self.before = [b'{"checkpoints":[', b'],"profile":"', b'","receipts":[',
                       b'],"schema":"join-native-history-1","seals":[', b']}']
        require(size == 3*width + 59 + sum(map(len, self.before)), 'Manifest size')
        pos = 0
        for key, marker in zip(('checkpoints','profile','receipts','seals',None), self.before):
            require(span(fd, pos, len(marker)) == marker, 'Manifest layout')
            pos += len(marker)
            if key == 'profile':
                self.profile = span(fd, pos, 59).decode('ascii')
                require(CID.fullmatch(self.profile), 'Invalid profile')
                pos += 59
            elif key:
                self.offsets[key] = pos
                pos += width

    def prefix(self, n):
        require(1 <= n <= self.n, 'Invalid prefix')
        h = sha256()
        for key, marker in zip(('checkpoints','profile','receipts','seals',None), self.before):
            h.update(marker)
            if key == 'profile':
                h.update(self.profile.encode())
            elif key:
                length = n*WIDTH - 1
                for start in range(0, length, WINDOW):
                    h.update(span(self.fd, self.offsets[key]+start, min(WINDOW, length-start)))
        return 'b'+base64.b32encode(bytes([1,85,18,32])+h.digest()).decode().lower().rstrip('=')

    def page(self, start, stop):
        require(0 <= start < stop <= min(start+PAGE, self.n), 'Invalid page')
        columns = {}
        for key, offset in self.offsets.items():
            if start:
                require(span(self.fd, offset+WIDTH*start-1, 1) == b',', 'Missing separator')
            data = b'['+span(self.fd, offset+WIDTH*start, WIDTH*(stop-start)-1)+b']'
            values = json.loads(data)
            require(type(values) is list and len(values) == stop-start and
                    all(CID.fullmatch(v) for v in values) and data == raw(values), 'Invalid column')
            columns[key] = values
        for i in range(stop-start):
            yield {k: columns[k][i] for k in PARTS}
