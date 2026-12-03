"""Portable exact-name discovery against a separately reproduced catalogue checkpoint."""

from argparse import ArgumentParser
from contextlib import closing
import os
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object
from cryptogenesis.wallet import read_json, write_json
from . import ordinary_job_archive
from . import graph_catalogue, native, omega_assets, omega_protocol, proof_bundle

SCHEMA = 'sovereign.capability-index.v1'
PAGE_SIZE = 8
PARTITION_ROWS = 256


def _leaf(row):
    return digest('capability-index-leaf-v1', row)


def _branch(left, right):
    return digest('capability-index-branch-v1', [left, right])


def _records(chain, describe):
    config = chain.compute_config()
    omega_assets._chain_profile(chain.genesis, chain.chain_id, config)
    state = chain.state['compute']
    for key, record in state['contracts'].items():
        if not omega_protocol.descriptor(record['module']):
            continue
        contract = int(key)
        document = describe(contract)
        commitment = omega_assets.metadata_commitment(document)
        claim = document.get('qualification')
        job = ordinary_job_archive.lookup(state, claim['job']) if claim else None
        view = omega_assets.certified_view(chain.chain_id, chain.height, config, contract,
                                          document, commitment, record, job, None)
        for capability in document.get('capabilities', []):
            yield capability, contract, commitment, view['qualification']


def _populate(db, pins, rows):
    db.executescript("""
        CREATE TABLE bindings (name TEXT NOT NULL, contract INTEGER NOT NULL, seal TEXT NOT NULL,
            qualification TEXT NOT NULL, PRIMARY KEY(name,contract)) WITHOUT ROWID;
        CREATE TABLE leaves (position INTEGER PRIMARY KEY, name TEXT NOT NULL,
            contract INTEGER NOT NULL, seal TEXT NOT NULL, qualification TEXT NOT NULL);
        CREATE UNIQUE INDEX lookup ON leaves(name,contract);
        CREATE TABLE nodes (level INTEGER NOT NULL, position INTEGER NOT NULL, value TEXT NOT NULL,
            PRIMARY KEY(level,position)) WITHOUT ROWID;
        CREATE TABLE metadata (checkpoint BLOB NOT NULL);
    """)
    db.executemany('INSERT INTO bindings VALUES (?,?,?,?)', rows)
    read = db.execute('SELECT name,contract,seal,qualification FROM bindings ORDER BY name,contract')
    count = 0
    for name, contract, seal, qualification in read:
        row = [name, contract, seal, qualification]
        db.execute('INSERT INTO leaves VALUES (?,?,?,?,?)', (count, *row))
        db.execute('INSERT INTO nodes VALUES (0,?,?)', (count, _leaf(row)))
        count += 1
    db.execute('DROP TABLE bindings')
    level, width = 0, count
    while width > 1:
        nodes = iter(db.execute('SELECT value FROM nodes WHERE level=? ORDER BY position', (level,)))
        for position, (left,) in enumerate(nodes):
            right = next(nodes, (None,))[0]
            db.execute('INSERT INTO nodes VALUES (?,?,?)', (level+1, position, _branch(left, right)))
        width = (width+1)//2
        level += 1
    root = db.execute('SELECT value FROM nodes WHERE level=?', (level,)).fetchone()
    checkpoint = {'schema': SCHEMA, 'pins': pins, 'count': count, 'root': root[0] if count else _leaf(None)}
    db.execute('INSERT INTO metadata VALUES (?)', (canonical(checkpoint),))
    return checkpoint


def build(chain, describe, destination):
    """Read immutable certified records. Publish the complete derived index in one filesystem operation."""
    pins = {'chain_id': chain.chain_id, 'height': chain.height, 'tip': chain.tip, 'root': chain.state_commitment()}
    destination = Path(destination)
    with NamedTemporaryFile(prefix='.catalogue-', dir=destination.parent) as tmp:
        with closing(sqlite3.connect(tmp.name)) as db, db:
            checkpoint = _populate(db, pins, _records(chain, describe))
        os.link(tmp.name, destination)
    return checkpoint


def partition(source, checkpoint, first, rows, destination):
    """Export a bounded ordinal range, authenticated neighbors and the hashes needed to serve it."""
    _check_checkpoint(checkpoint)
    first = _integer(first, 0, checkpoint['count']-1, 'first catalogue ordinal')
    rows = _integer(rows, 1, PARTITION_ROWS, 'catalogue partition rows')
    stop = min(first+rows, checkpoint['count'])
    destination = Path(destination)
    with closing(sqlite3.connect(Path(source).resolve().as_uri()+'?mode=ro', uri=True)) as src, src:
        src.execute('BEGIN')
        if loads(src.execute('SELECT checkpoint FROM metadata').fetchone()[0]) != checkpoint:
            raise LedgerError('source differs from selected catalogue')
        with NamedTemporaryFile(prefix='.capability-partition-', dir=destination.parent) as file:
            with closing(sqlite3.connect(file.name)) as target, target:
                target.executescript("""
                    CREATE TABLE leaves (position INTEGER PRIMARY KEY,name TEXT NOT NULL,
                          contract INTEGER NOT NULL,seal TEXT NOT NULL,qualification TEXT NOT NULL);
                    CREATE UNIQUE INDEX lookup ON leaves(name,contract);
                    CREATE TABLE nodes (level INTEGER,position INTEGER,value TEXT,PRIMARY KEY(level,position)) WITHOUT ROWID;
                    CREATE TABLE metadata (checkpoint BLOB NOT NULL);
                    CREATE TABLE routing (first INTEGER,stop INTEGER);
                """)
                target.execute('INSERT INTO metadata VALUES (?)', (canonical(checkpoint),))
                target.execute('INSERT INTO routing VALUES (?,?)', (first,stop))
                # A query at the last primary position needs the previous row, the next
                # PAGE_SIZE results, and the following boundary to prove completeness.
                for position in range(max(0, first-1), min(checkpoint['count'], stop+PAGE_SIZE)):
                    witness = _path(src, checkpoint, position)
                    leaf = _verify_path(checkpoint, witness, position)
                    target.execute('INSERT INTO leaves VALUES (?,?,?,?,?)', (position,*leaf))
                    level, width, index = 0, checkpoint['count'], position
                    siblings = iter(witness['siblings'])
                    while width > 1:
                        sibling = index ^ 1
                        if sibling < width:
                            target.execute('INSERT OR IGNORE INTO nodes VALUES (?,?,?)', (level,sibling,next(siblings)))
                        width = (width+1)//2
                        index //= 2
                        level += 1
            os.link(file.name, destination)
    return {'first_ordinal':first,'end_exclusive':stop,'checkpoint':digest(SCHEMA,checkpoint)}


def _path(db, checkpoint, position):
    if not 0 <= position < checkpoint['count']:
        return None
    row = db.execute('SELECT name,contract,seal,qualification FROM leaves WHERE position=?', (position,)).fetchone()
    if row is None:
        raise LedgerError('missing indexed capability')
    index, width, level, siblings = position, checkpoint['count'], 0, []
    while width > 1:
        other = index ^ 1
        if other < width:
            node = db.execute('SELECT value FROM nodes WHERE level=? AND position=?', (level, other)).fetchone()
            if node is None:
                raise LedgerError('missing catalogue proof node')
            siblings.append(node[0])
        index //= 2
        width = (width+1)//2
        level += 1
    return {'position': position, 'row': list(row), 'siblings': siblings}


def _check_checkpoint(checkpoint):
    _object(checkpoint, {'schema','pins','count','root'}, 'catalogue checkpoint')
    pins = _object(checkpoint['pins'], {'chain_id','height','tip','root'}, 'native pins')
    for key in ('chain_id','tip','root'):
        native.commitment(pins[key])
    _integer(pins['height'], label='native height')
    _integer(checkpoint['count'], label='catalogue row count')
    native.commitment(checkpoint['root'])
    if checkpoint['schema'] != SCHEMA or (not checkpoint['count'] and checkpoint['root'] != _leaf(None)):
        raise LedgerError('invalid catalogue checkpoint')


def _verify_path(checkpoint, path, expected):
    width = checkpoint['count']
    if expected < 0 or expected >= width:
        if path is not None:
            raise LedgerError('extraneous catalogue boundary')
        return None
    _object(path, {'position','row','siblings'}, 'catalogue witness')
    index = _integer(path['position'], 0, width-1, 'catalogue ordinal')
    row, siblings = path['row'], path['siblings']
    if index != expected or type(row) is not list or len(row) != 4 or type(siblings) is not list or len(siblings) > (width-1).bit_length():
        raise LedgerError('malformed capability proof')
    _identifier(row[0], 'capability name')
    _integer(row[1], 1, label='contract address')
    native.commitment(row[2])
    if row[3] not in ('unestablished','exact-settled-job','invalidated'):
        raise LedgerError('invalid indexed qualification')
    node, used = _leaf(row), 0
    while width > 1:
        sibling = None
        if (index ^ 1) < width:
            if used == len(siblings):
                raise LedgerError('incomplete catalogue path')
            sibling = native.commitment(siblings[used])
            used += 1
        node = _branch(sibling, node) if index % 2 else _branch(node, sibling)
        index //= 2
        width = (width+1)//2
    if node != checkpoint['root'] or used != len(siblings):
        raise LedgerError('capability proof differs from trusted checkpoint')
    return row


def verify(checkpoint, packet, *, name, after=0):
    """Verify exactly the next bounded page, including the authenticated neighboring rows."""
    _check_checkpoint(checkpoint)
    _identifier(name, 'capability name')
    _integer(after, label='previous contract address')
    _object(packet, {'checkpoint','name','after','start','before','rows','following'}, 'catalogue result')
    if packet['checkpoint'] != digest(SCHEMA, checkpoint) or packet['name'] != name or type(packet['after']) is not int or packet['after'] != after:
        raise LedgerError('catalogue result differs from requested scope')
    start = _integer(packet['start'], 0, checkpoint['count'], 'first result ordinal')
    rows = packet['rows']
    if type(rows) is not list or len(rows) > PAGE_SIZE or start + len(rows) > checkpoint['count']:
        raise LedgerError('invalid exact-name page size')
    left = _verify_path(checkpoint, packet['before'], start-1)
    if left and tuple(left[:2]) > (name, after):
        raise LedgerError('catalogue result omitted an earlier match')
    accepted, previous = [], after
    for offset, witness in enumerate(rows):
        row = _verify_path(checkpoint, witness, start+offset)
        if row[0] != name or row[1] <= previous:
            raise LedgerError('invalid ordered capability binding')
        previous = row[1]
        accepted.append(row)
    right = _verify_path(checkpoint, packet['following'], start+len(rows))
    more = right is not None and right[0] == name
    if right and (tuple(right[:2]) <= (name, previous) or (more and len(rows) != PAGE_SIZE)):
        raise LedgerError('catalogue result omitted a matching row')
    return {'bindings': accepted, 'next_after': previous if more else None}


def find(source, checkpoint, *, name, after=0):
    _check_checkpoint(checkpoint)
    _identifier(name, 'capability name')
    _integer(after, label='previous contract address')
    uri = Path(source).resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db, db:
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        stored = db.execute('SELECT checkpoint FROM metadata').fetchone()
        if not stored or loads(stored[0]) != checkpoint:
            raise LedgerError('catalogue checkpoint differs from selected database')
        start = db.execute('SELECT position FROM leaves WHERE (name,contract)>(?,?) ORDER BY name,contract LIMIT 1',
                           (name, after)).fetchone()
        offset = start[0] if start else checkpoint['count']
        if db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='routing'").fetchone():
            first, stop = db.execute('SELECT first,stop FROM routing').fetchone()
            if not first <= offset < stop and not (offset == stop == checkpoint['count']):
                raise LedgerError('select a catalogue partition covering the first requested ordinal')
        matches = db.execute('SELECT position FROM leaves WHERE name=? AND contract>? ORDER BY contract LIMIT ?',
                             (name, after, PAGE_SIZE)).fetchall()
        packet = {'checkpoint': digest(SCHEMA, checkpoint), 'name': name, 'after': after, 'start': offset,
                  'before': _path(db, checkpoint, offset-1), 'rows': [_path(db, checkpoint, p) for p, in matches],
                  'following': _path(db, checkpoint, offset+len(matches))}
        verify(checkpoint, packet, name=name, after=after)
        return packet


def dependency_rights(genesis, pins, *, principal, target, proofs):
    """Inspect native operating rights for a bounded closure of explicitly identified dependencies."""
    _integer(principal, 1, label='independently selected native principal')
    native.commitment(target)
    if type(proofs) is not list or not 1 <= len(proofs) <= PAGE_SIZE:
        raise LedgerError('select a bounded graph of native asset proofs')
    views = {}
    for proof in proofs:
        view = omega_assets.verify(proof, genesis=genesis, pins=pins, principal=principal)
        if view['id'] in views:
            raise LedgerError('duplicated native capability proof')
        views[view['id']] = view
    resolved, visiting = set(), set()
    def visit(identity):
        if identity in resolved:
            return
        if identity in visiting or identity not in views:
            raise LedgerError('cyclic or unprovided native capability dependency')
        view = views[identity]
        if view['description'].get('requirements'):
            raise LedgerError('semantic requirements require explicit selection in the native capability graph')
        if not view['principal']['can_operate'] or view['qualification'] == 'invalidated':
            raise LedgerError('native dependency lacks current operating rights or its qualification was invalidated')
        visiting.add(identity)
        for dependency in view['description'].get('dependencies', []):
            visit(dependency)
        visiting.remove(identity)
        resolved.add(identity)
    visit(target)
    if resolved != views.keys():
        raise LedgerError('unused dependency proofs supplied')
    return {'target':target, 'principal':principal, 'pins':pins,
            'operating_rights':sorted(resolved), 'qualification':{key:views[key]['qualification'] for key in sorted(resolved)}}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    builder = commands.add_parser('build', help='derive a new index from an independently pinned certified native history')
    for field in ('history','pins','descriptions','database','checkpoint'):
        builder.add_argument(field, type=Path)
    for name in ('find','verify'):
        command = commands.add_parser(name)
        if name == 'find':
            command.add_argument('database', type=Path)
        command.add_argument('checkpoint', type=Path)
        command.add_argument('name')
        command.add_argument('packet', type=Path)
        command.add_argument('--after', type=int, default=0)
    shard = commands.add_parser('partition', help='export a bounded ordinal range for an independent read-only server')
    for field in ('source','checkpoint','destination'):
        shard.add_argument(field, type=Path)
    shard.add_argument('first', type=int)
    shard.add_argument('rows', type=int)
    rights = commands.add_parser('rights', help='inspect current native rights over explicit asset dependencies')
    rights.add_argument('genesis', type=Path)
    rights.add_argument('pins', type=Path)
    rights.add_argument('target')
    rights.add_argument('principal', type=int)
    rights.add_argument('proofs', type=Path)
    args = parser.parse_args(argv)
    if args.action == 'build':
        chain = proof_bundle.load_history(args.history, read_json(args.pins))
        result = build(chain, graph_catalogue.directory_source(args.descriptions), args.database)
        write_json(args.checkpoint, result)
    elif args.action == 'partition':
        result = partition(args.source, read_json(args.checkpoint), args.first, args.rows, args.destination)
        print(canonical(result).decode('ascii'))
    elif args.action == 'rights':
        result = dependency_rights(read_json(args.genesis), read_json(args.pins), principal=args.principal,
                                   target=args.target, proofs=read_json(args.proofs))
        print(canonical(result).decode('ascii'))
    elif args.action == 'find':
        packet = find(args.database, read_json(args.checkpoint), name=args.name, after=args.after)
        write_json(args.packet, packet)
    else:
        result = verify(read_json(args.checkpoint), read_json(args.packet), name=args.name, after=args.after)
        print(canonical(result).decode('ascii'))


if __name__ == '__main__':
    main()
