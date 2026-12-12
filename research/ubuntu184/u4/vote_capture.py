"""TEST-only public vote collection; full cryptographic replay remains mandatory.

This module reads the existing signed records in a single SQLite read transaction.
It never creates a journal, signs, modifies a journal or exports a journal file.
The caller supplies the authenticated parent-derived anchor and proposal commitment.
"""
from contextlib import closing
from pathlib import Path
import sqlite3

PHASES = ('prevote', 'precommit')
FAMILIES = {'ml-dsa-65', 'slh-dsa-sha2-128f'}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def capture(root, anchor, roles, seal, tip, loads):
    root = Path(root).resolve(strict=True)
    height = anchor['height']
    need(type(height) is int and height > 0 and len(set(roles)) == len(roles), 'wrong duty context')
    need(all(seal[k]['round'] == 0 and type(seal[k]['round']) is int and
             seal[k]['proposal'] == tip for k in ('prevotes', 'precommits')), 'unsupported or wrong certified round')
    included = {kind: seal[k]['signatures'] for kind,k in zip(PHASES, ('prevotes','precommits'))}
    need(all(set(v) <= set(roles) for v in included.values()), 'certificate outside parent roster')
    result = {}
    for role in roles:
        need(type(role) is str and role and Path(role).name == role and role not in ('.','..'), 'invalid role')
        path = root / role / f'round-{height}.sqlite3'
        need(path.resolve() == path, 'redirected journal')
        if not path.is_file():
            continue  # The unchanged verifier decides whether evidence is complete.
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True, timeout=1)) as db:
            db.execute('PRAGMA query_only=ON')
            db.execute('BEGIN')
            binding = db.execute('SELECT data FROM anchor WHERE id=1').fetchone()
            need(binding is not None and loads(binding[0]) == {'fixture':anchor,'validator':role}, 'journal anchor mismatch')
            records = [loads(raw) for raw, in db.execute('SELECT record FROM peer_outbox ORDER BY name')]
            by_kind = {}
            for item in records:
                kind = item['kind']
                need(kind in ('proposal','application',*PHASES) and kind not in by_kind and
                     item['validator'] == role and item['proposal'] == tip and item.get('round',0) == 0 and
                     set(item['signatures']) == FAMILIES, 'wrong or duplicate outbox duty')
                by_kind[kind] = item
            for number, phase, proposal, raw in db.execute('SELECT number, phase, proposal, signatures FROM votes ORDER BY number, phase'):
                need(type(number) is int and number == 0 and type(phase) is int and phase in (0,1) and
                     proposal == tip, 'wrong round, phase or proposal in journal')
                kind = PHASES[phase]
                signatures = loads(raw)
                need(type(signatures) is dict and set(signatures) == FAMILIES, 'wrong voting signature families')
                item = dict(kind=kind,validator=role,round=number,proposal=proposal,signatures=signatures)
                if kind in by_kind:
                    need(by_kind[kind] == item, 'conflicting outbox and journal vote')
                elif role in included[kind]:
                    need(included[kind][role] == signatures, 'conflicting certificate and journal vote')
                else:
                    records.append(item)
                    by_kind[kind] = item
            result[role] = records
    return result
