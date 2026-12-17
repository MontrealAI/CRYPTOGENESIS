# Private TEST fixture only. A round in progress cannot be handed over.
def boundary():
    if (not isinstance(actor, Seat) or actor.identity not in ("seat-a", "seat-b", "seat-c") or
            actor.db is not None or actor.ledger.height < 1 or
            actor.ledger.state['validators'].get(actor.identity) != policy(actor.keys) or
            not browser_access.test_network(actor.ledger)):
        raise ValueError('Not a quiescent TEST member')
    return dict(chain=actor.ledger.chain_id, tip=actor.ledger.tip,
                height=actor.ledger.height, state=actor.ledger.state_commitment(),
                member=actor.identity, policy=digest(policy(actor.keys)))


def stop_member():
    result = boundary()
    actor.queue.close()
    actor.store.close()
    return result


def restart_member(genesis, expected, files):
    if actor.identity not in ("seat-a", "seat-b", "seat-c") or actor.store is not None:
        raise ValueError('Already bound')
    data = bytes(files)
    names = set()
    while data:
        name, body = data.split(b'\0', 1)
        size = int.from_bytes(body[:8], 'big')
        path = Path(name.decode())
        if (len(body) < 8 + size or path.is_absolute() or '..' in path.parts
                or path.parts[0] != actor.identity or path in names):
            raise ValueError('Unexpected journal entry')
        names.add(path)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.write_bytes(body[8:8+size])
        path.chmod(0o600)
        data = body[8+size:]
    required = ['pending.db', 'local/ledger.sqlite3', *[
        f'round-{h}.db' for h in range(1, expected['height'] + 1)]]
    if any(not (actor.path_base / p).is_file() or not (actor.path_base / p).stat().st_size
           for p in required):
        raise ValueError('Incomplete journal')
    actor.genesis = genesis
    actor._open()
    if boundary() != expected:
        raise ValueError('Recovered state disagrees')
    return boundary()
