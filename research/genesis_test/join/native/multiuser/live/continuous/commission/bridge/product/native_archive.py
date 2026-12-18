"""Bridge to an operator-owned, single-writer eternal.archive.Archive.

Use separate explicitly approved stores for serving and following. The host
serializes calls, authenticates the starting pins and retains recovery floors.
"""
import base64
import re
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from indexed import Replica


class NativeArchive:
    def __init__(self, archive, first, *, serve=False, follow=False):
        if (archive.pins['cid'] != first or not re.fullmatch('bafkrei[a-z2-7]{52}', first)
                or (serve is not True and follow is not True)):
            raise ValueError('Explicit role and correct anchor required')
        self.archive = archive
        self.replica = Replica(archive) if serve is True else None
        self.follow = follow is True

    def floor(self):
        if not self.archive.identity or self.archive.identity != self.archive.availability():
            raise ValueError('Archive unavailable')
        return self.archive.floor()

    def read(self, key):
        if not self.replica or not self.floor():
            raise ValueError('No sharing')
        self.replica.advance()
        if re.fullmatch('h:[1-9][0-9]{0,15}', key):
            data = next(iter(self.archive.objects(int(key[2:])).values()))
        else:
            data = self.replica.read(key)
        if len(data) > 1048576:
            raise ValueError('Oversize response')
        return base64.b64encode(data).decode('ascii')

    def receive(self, link, pairs):
        if not self.follow or len(pairs) != 4:
            raise ValueError('Invalid delivery')
        before = self.floor()
        identity = self.archive.identity
        writes = self.archive.db.total_changes
        objects = {}
        for key, encoded in pairs:
            if (not re.fullmatch('bafkrei[a-z2-7]{52}', key) or key in objects
                    or len(encoded) > 1398104):
                raise ValueError('Invalid inventory')
            data = base64.b64decode(encoded, validate=True)
            if not 0 < len(data) <= 1048576:
                raise ValueError('Invalid length')
            objects[key] = data
        try:
            return self.archive.receive(link, objects.__getitem__)
        except (ValueError, KeyError, TypeError, IndexError):
            # Archive.append invalidates its availability marker before validation.
            # Reuse only the previously admitted identity on an unchanged rejection.
            a = self.archive
            if (a.identity is None and a.floor() == before and not a.db.in_transaction
                    and a.db.total_changes == writes and a.availability() == identity):
                a.identity = identity
            raise
