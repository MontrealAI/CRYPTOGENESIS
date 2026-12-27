def quiet_owner_databases(directory, *, first_window=False):
    """Under the caller's exclusive lock, before any SQLite connection."""
    import stat

    check(directory.resolve(strict=True) == directory and directory.is_dir())
    root = directory.stat()
    check(root.st_uid == os.getuid() and not root.st_mode & 0o077)
    # A read-only WAL connection can still write -shm and -wal files.
    # Never open either database while an original may need recovery.
    for name in ("public.sqlite", "public-00001.sqlite"):
        path = directory / name
        check(not any(os.path.lexists(directory / (name + suffix))
                      for suffix in ("-wal", "-shm", "-journal")))
        if not os.path.lexists(path):
            check(first_window and not any(directory.glob("*.claim")))
            continue
        info = path.lstat()
        check(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
              and info.st_nlink == 1 and not info.st_mode & 0o077)
        with path.open("rb") as stream:
            header = stream.read(20)
        check(header[:16] == b"SQLite format 3\x00" and header[18:20] == b"\x01\x01")


def match_certified_journals(directory, scope, head, verified, certified_ids):
    """Called under the existing owner lock, before any window claim or unlock.

    verified must be the exact snapshot passed to _historical_floor(). This
    comparison never confers freshness, retry authority or proof of dispatch.
    """
    from contextlib import closing
    import sqlite3
    import stat

    chain = scope["chain"]
    t = scope["tranche"]
    check(head.chain_id == chain and t["first_nonce"] == 2 and t["max_grants"] == 100)
    check(t["sponsor"] == "sponsor" and t["amount"] == 25 and t["fee"] == 14)
    check(scope["floor_height"] == 5 and scope["ttl_blocks"] == 12)
    seals, cps = verified["seals"], verified["checkpoints"]
    check(len(seals) == len(cps) == head.height >= 5)
    check(cps[4]["statement"]["block_id"] == scope["floor_tip"])
    check(cps[-1]["statement"]["block_id"] == head.tip)
    check(cps[-1]["statement"]["state_root"] == head.state_commitment())
    journal, nonces, reserved, claims = [], [], [], {}
    for i in range(5, head.height):
        item, = seals[i]["native_block"]["body"]["transactions"]
        txid = transaction_id(item)
        check(txid in certified_ids)
        body = item["body"]
        actor, nonce = body["actor"], body["nonce"]
        check(body["chain_id"] == chain and type(nonce) is int)
        if body["kind"] == "transfer":
            check(actor != "sponsor" and body["payload"]["fee"] == 9)
            slot = "pay:" + actor + ":" + str(nonce)
            intent = canonical(item)
        else:
            p = body["payload"]
            check(body["kind"] == "sponsor_account" and actor == "sponsor"
                  and nonce == 2 + len(nonces) and nonce < 102
                  and p["amount"] == 25 and p["fee"] == 14
                  and p["account"] == "wallet-" + digest(p["policy"])[:40])
            request = dict(body=body, proof=item["proof"])
            nonces.append((chain,actor,nonce,txid))
            reserved.append((nonce,p["account"],digest(request)))
            claims["sponsor-"+str(nonce)+".claim"] = canonical(dict(
                scope=digest(scope),kind="sponsor",slot=str(nonce),ref=digest(body)))
            slot = "grant:" + p["account"]
            intent = canonical(dict(**request,sponsor=actor,amount=25,max_grants=102,ttl_blocks=12))
        journal.append((chain,slot,intent,txid,canonical(item)))
    check(head.state["accounts"]["sponsor"]["nonce"] == 2 + len(nonces))

    def owned(path):
        s = path.lstat()
        check(stat.S_ISREG(s.st_mode) and s.st_uid == os.getuid()
              and s.st_nlink == 1 and not s.st_mode & 0o077)
        return (s.st_dev,s.st_ino,s.st_size,s.st_ctime_ns)

    def fingerprint():
        quiet_owner_databases(directory)
        check({p.name for p in directory.glob("sponsor-*.claim")} == set(claims))
        return {name:owned(directory/name) for name in (*claims,"public.sqlite","public-00001.sqlite")}

    before = fingerprint()
    for name, expected in claims.items():
        check(before[name][2] == len(expected) and (directory/name).read_bytes() == expected)

    def readonly(name):
        db = sqlite3.connect((directory/name).as_uri()+"?mode=ro",uri=True,timeout=0)
        try:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)])
            return db
        except BaseException:
            db.close()
            raise

    with closing(readonly("public.sqlite")) as db, closing(readonly("public-00001.sqlite")) as gate:
        check(db.execute("SELECT chain,pin FROM public_scope").fetchall() == [(chain,digest(scope))])
        check(db.execute("SELECT chain,pin FROM starter_tranche").fetchall() ==
              [(chain,digest(dict(chain=chain,**t)))])
        check(db.execute("SELECT chain,sponsor,nonce,txid FROM grant_nonce ORDER BY nonce").fetchall() == nonces)
        check(db.execute("SELECT chain,slot,intent,txid,signed FROM journal ORDER BY slot").fetchall()
              == sorted(journal))
        actual = gate.execute("SELECT nonce,account,request,accepted FROM reservations ORDER BY nonce").fetchall()
        check([row[:3] for row in actual] == reserved)
        check(all(type(row[3]) is int and row[3] > 0 for row in actual))
        check(all(a[3] < b[3] for a,b in zip(actual,actual[1:])))
        check(fingerprint() == before)
    check(fingerprint() == before)
