"""Bounded, watch-only recovery of delegated work from a separately trusted native head."""

from cryptogenesis.custody import _commitment
from cryptogenesis.ledger import LedgerError, _identifier, _integer, block_id
from . import economic_delegation as mandates, economic_workflow as workflow, proof_bundle
from .agent import LIMIT


def _body(read_seal, height, chain_id, expected):
    block = read_seal(height)["native_block"]
    body = block["body"]
    if body["chain_id"] != chain_id or body["height"] != height or block_id(body) != expected:
        raise LedgerError("workflow archive does not match the pinned ancestry")
    return block


def resume(journal, read_seal, pins, identity, grant_proof, *, max_blocks, after=0):
    """Read at most max_blocks seals. A terminal pin authenticates ancestry in reverse.

    Store only indexed commitments between the private cursor and the trusted head.
    Replay that suffix in execution order and compare all economic effects with the
    independently rooted grant. This projection does not bootstrap consensus trust.
    """
    budget = _integer(max_blocks, 1, LIMIT, "recovery block budget")
    after = _integer(after, label="stage page cursor")
    height = _integer(pins["height"], 1, label="pinned mandate height")
    chain_id = _commitment(pins["chain_id"], "trusted genesis")
    tip = _commitment(pins["tip"], "trusted terminal block")
    root = _commitment(pins["root"], "trusted terminal state")
    _identifier(identity, "mandate")
    record = proof_bundle.verify(grant_proof, root, [["grants", identity]])[0]["value"]
    if journal.chain != chain_id or record.get("type") != mandates.PROFILE:
        raise LedgerError("workflow requires the enrolled mandate on the pinned chain")

    db = journal.db
    workflow._tables(db)
    db.execute("CREATE TABLE IF NOT EXISTS mandate_ranges (grant_id TEXT PRIMARY KEY, target TEXT,"
               "target_height INTEGER, target_root TEXT, next_height INTEGER, next_tip TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS mandate_links (grant_id TEXT, height INTEGER, tip TEXT,"
               "PRIMARY KEY (grant_id,height))")
    with db:
        db.execute("BEGIN IMMEDIATE")
        cursor = workflow._get(db, identity, "mandate_progress") or workflow._initial(chain_id)
        floor = workflow._get(db, identity, "economic_checkpoints")
        if any(pin and (pin["height"] > height or (pin["height"] == height and pin["tip"] != tip))
               for pin in (floor, cursor)):
            raise LedgerError("trusted head rolls back the durable workflow checkpoint")

        saved = db.execute("SELECT target,target_height,target_root,next_height,next_tip FROM mandate_ranges"
                           " WHERE grant_id=?", (identity,)).fetchone()
        if saved and saved[:2] == (tip, height) and saved[2] != root:
            raise LedgerError("trusted state root changed for the same terminal block")
        same_target = saved is not None and saved[:3] == (tip, height, root)
        seek, expected = saved[3:] if same_target else (height, tip)
        reads = 0
        while seek > cursor["height"] and reads < budget:
            block = _body(read_seal, seek, chain_id, expected)
            if seek == height and block["body"]["state_root"] != root:
                raise LedgerError("trusted state root differs from the terminal block")
            if floor and seek == floor["height"] and expected != floor["tip"]:
                raise LedgerError("archive conflicts with the original workflow checkpoint")
            db.execute("INSERT OR REPLACE INTO mandate_links VALUES (?,?,?)", (identity, seek, expected))
            seek, expected = seek - 1, block["body"]["parent_hash"]
            reads += 1
        if seek == cursor["height"] and expected != cursor["tip"]:
            raise LedgerError("archive does not descend from the durable workflow checkpoint")
        if cursor["height"] == height and seek == height and not same_target:
            # The full replay command may already have populated this private journal.
            if _body(read_seal, height, chain_id, tip)["body"]["state_root"] != root:
                raise LedgerError("trusted state root differs from the terminal block")
            reads += 1
        while seek <= cursor["height"] < height and reads < budget:
            next_height = cursor["height"] + 1
            row = db.execute("SELECT tip FROM mandate_links WHERE grant_id=? AND height=?",
                             (identity, next_height)).fetchone()
            if row is None:
                raise LedgerError("authenticated recovery range is missing a block commitment")
            block = read_seal(next_height)["native_block"]
            workflow._consume(db, cursor, record, identity, chain_id, block, row[0])
            db.execute("DELETE FROM mandate_links WHERE grant_id=? AND height=?", (identity, next_height))
            reads += 1
        done = cursor["height"] == height
        if done:
            workflow._reconcile(cursor, record)
            if cursor["tip"] != tip:
                raise LedgerError("final workflow checkpoint differs from the trusted head")
        workflow._save(db, identity, cursor)
        db.execute("INSERT OR REPLACE INTO mandate_ranges VALUES (?,?,?,?,?,?)",
                   (identity, tip, height, root, seek, expected))
        report = {"status": "caught-up" if done else "catching-up", "grant": identity, "block_reads": reads,
                  "target_height": height, "target_tip": tip, "cursor_height": cursor["height"],
                  "phase": "complete" if done else "ancestry" if seek > cursor["height"] else "stages"}
        if done:
            report["progress"] = cursor
            report["stages"] = workflow.stage_page(journal, identity, after)
        return report
