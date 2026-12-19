"""Confirm that either altered witness signature family fails at the native boundary."""
from copy import deepcopy
import json
from pathlib import Path
import sys

import reader


def load(name):
    return json.loads((source / name).read_bytes())


reader.engine.keyless()
source = Path(sys.argv[1])
head = load(sys.argv[2])
profile = load(head['profile'])
checkpoint = load(head['checkpoints'])


def authenticate(cp):
    return reader.history.authenticate(
        profile['policy'], profile['pin'], cp, backend=reader.c,
        at_unix=cp['statement']['issued_at'], minimum_height=11)[0]


original = authenticate(checkpoint)
for family in ('ml-dsa-65', 'slh-dsa-sha2-128f'):
    changed = deepcopy(checkpoint)
    signatures = changed['approvals']['witness-1-1']
    sig = signatures[family]
    signatures[family] = ('A' if sig[0] != 'A' else 'B') + sig[1:]
    try:
        authenticate(changed)
    except reader.history.HistoryError as exc:
        if str(exc) != 'checkpoint witness signature verification failed':
            raise
    else:
        raise ValueError('Changed checkpoint accepted')
if authenticate(checkpoint) != original:
    raise ValueError('Could not reauthenticate checkpoint')
