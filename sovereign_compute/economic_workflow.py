"""Recover and compose budgeted stages from certified native history using the ordinary agent journal."""

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.ledger import LedgerError, _integer, block_id
from . import economic_delegation as mandates
from .agent import LIMIT


def _advance_cursor(cursor, record, identity, chain_id, block, tip):
    body = block["body"]
    if body["parent_hash"] != cursor["tip"] or block_id(body) != tip:
        raise LedgerError("certified workflow ancestry changed")
    closed = []
    for tx in body["transactions"]:
        message = tx["body"]
        payload, actor = message["payload"], message["actor"]
        if message["kind"] != "compute" or payload["action"] not in mandates.ACTIONS:
            continue
        action, data = payload["action"], payload["input"]
        if data["grant"] != identity:
            continue
        cursor["spent"] += payload["fee"]
        if action == mandates.GRANT:
            cursor["trail"] = digest("sov-economic-grant-origin-v1", [chain_id, identity, data])
            cursor["work_cursor"] = data["scope"].get("work_root")
        elif action == mandates.REVOKE:
            cursor["revoked"] = True
        else:
            if data["trail"] != cursor["trail"] or data["next_use"] != cursor["uses"] + 1:
                raise LedgerError("certified instruction does not continue the durable mission")
            if cursor["work_cursor"] is not None:
                request = data["request"]
                if cursor["work_cursor"] != digest("sov-mission-input-v1", [request["input"], request["remaining"]]):
                    raise LedgerError("certified input does not continue the stored work schedule")
                cursor["work_cursor"] = request["remaining"]
            principal = data["request"]["quote"]["offer"]["amount"] if data["kind"] == "hire" else 0
            if cursor["uses"] % record["stage_size"] == 0:
                cursor.update(stage=cursor["stage"] + 1, stage_spent=0)
            cursor["stage_spent"] += payload["fee"] + principal
            cursor["spent"] += principal
            cursor["uses"] += 1
            cursor["trail"] = digest("sov-economic-grant-step-v1",
                [cursor["trail"], data, actor, record["owner"], payload["fee"], principal])
            if cursor["uses"] % record["stage_size"] == 0 or cursor["uses"] == record["max_uses"]:
                stage = {k: cursor[k] for k in ("stage", "uses", "spent", "stage_spent", "trail", "work_cursor")}
                stage.update(height=body["height"], tip=tip)
                closed.append(stage)
                cursor["last_stage"] = stage
    cursor.update(height=body["height"], tip=tip)
    return closed


def _initial(chain_id):
    return {"height": 0, "tip": chain_id, "uses": 0, "spent": 0, "trail": None,
            "work_cursor": None, "revoked": False, "stage": 0, "stage_spent": 0, "last_stage": None}


def _tables(db):
    # Preserve the old journal as a rollback floor. Rebuild stage rows from original evidence.
    db.execute("CREATE TABLE IF NOT EXISTS economic_checkpoints (grant_id TEXT PRIMARY KEY, data BLOB NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS mandate_progress (grant_id TEXT PRIMARY KEY, data BLOB NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS mandate_stages (grant_id TEXT, stage INTEGER, data BLOB NOT NULL,"
               "PRIMARY KEY (grant_id,stage))")


def _get(db, identity, table):
    row = db.execute(f"SELECT data FROM {table} WHERE grant_id=?", (identity,)).fetchone()
    return loads(row[0]) if row else None


def _save(db, identity, cursor):
    db.execute("INSERT OR REPLACE INTO mandate_progress VALUES (?,?)", (identity, canonical(cursor)))


def _consume(db, cursor, record, identity, chain_id, block, tip):
    if block["body"]["chain_id"] != chain_id or block["body"]["height"] != cursor["height"] + 1:
        raise LedgerError("workflow block must follow the certified chain in height order")
    for stage in _advance_cursor(cursor, record, identity, chain_id, block, tip):
        db.execute("INSERT INTO mandate_stages VALUES (?,?,?)", (identity, stage["stage"], canonical(stage)))


def _reconcile(cursor, record):
    if any(cursor[k] != record[k] for k in ("uses", "spent", "revoked", "trail", "stage_spent", "work_cursor")):
        raise LedgerError("local workflow accounting disagrees with authenticated native state")


def recover(journal, history, identity):
    """Catch up to a fully verified history using bounded, durable SQL transactions."""
    chain = history.ledger
    record = chain.state["compute"]["grants"].get(identity, {})
    if record.get("type") != mandates.PROFILE or journal.chain != chain.chain_id:
        raise LedgerError("workflow requires its enrolled mandate and chain")
    db = journal.db
    _tables(db)
    while True:
        with db:
            db.execute("BEGIN IMMEDIATE")
            floor = _get(db, identity, "economic_checkpoints")
            cursor = _get(db, identity, "mandate_progress") or _initial(chain.chain_id)
            for pin in (floor, cursor):
                if pin and (pin["height"] > chain.height or history.tip_at(pin["height"]) != pin["tip"]):
                    raise LedgerError("verified history does not extend the durable workflow checkpoint")
            for pos in range(cursor["height"], min(cursor["height"] + LIMIT, chain.height)):
                _consume(db, cursor, record, identity, chain.chain_id, history.blocks[pos], history.tip_at(pos+1))
            done = cursor["height"] == chain.height
            if done:
                _reconcile(cursor, record)
            _save(db, identity, cursor)
        if done:
            break
    if cursor["revoked"]:
        status = "revoked"
    elif cursor["uses"] >= record["max_uses"]:
        status = "complete"
    elif chain.height >= record["expires"]:
        status = "expired"
    elif any(chain.state["accounts"][record[r]]["policy"]["version"] != record[r+"_version"] for r in ("owner","agent")):
        status = "credentials-changed"
    else:
        status = "active"
    return {**cursor, "status": status, "grant": identity, "owner": record["owner"], "agent": record["agent"],
            "remaining": record["limit"] - record["spent"] - (0 if record["revoked"] else record["revocation_fee"])}


def stages(journal, history, identity, after=0):
    recover(journal, history, identity)
    return stage_page(journal, identity, after)


def stage_page(journal, identity, after):
    rows = journal.db.execute("SELECT data FROM mandate_stages WHERE grant_id=? AND stage>? ORDER BY stage LIMIT ?",
                              (identity, _integer(after), LIMIT))
    return [loads(row[0]) for row in rows]


def advance(journal, history, identity, request):
    """Build the next unsigned delegated step only after recovering every already committed effect."""
    progress = recover(journal, history, identity)
    if progress["status"] != "active":
        raise LedgerError("workflow has terminated: " + progress["status"])
    return mandates.act(history.ledger, progress["agent"], identity, request)
