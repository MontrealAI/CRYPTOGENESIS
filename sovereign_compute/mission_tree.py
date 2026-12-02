"""Owner-signed composition of existing native economic mandates in a private agent journal."""

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object
from . import agent, economic_delegation as mandates, native

SCHEMA = "sovereign.economic-mission-tree.v1"


def message(statement):
    return b"SOVEREIGN/mission-tree/enroll/v1\x00" + canonical(statement)


def cancel_message(chain, identity, version):
    return b"SOVEREIGN/mission-tree/cancel/v1\x00" + canonical([chain, identity, version])


def scope_id(scope):
    return digest("sov-mission-grant-scope-v1", scope)


def node_id(node):
    """Each branch reserves a disjoint amount for every authorized child."""
    _object(node, label="mission node")
    branch = "children" in node
    _object(node, {"purpose", "budget", "children"} if branch else {"purpose", "budget", "grant", "scope"})
    native.commitment(node["purpose"])
    budget = _integer(node["budget"], 1, label="node budget")
    if branch:
        children = node["children"]
        if type(children) is not list or not 1 <= len(children) <= agent.LIMIT:
            raise LedgerError("mission join requires a bounded set of children")
        seen, total = set(), 0
        for child in children:
            _object(child, {"node", "budget"}, "child reservation")
            name = native.commitment(child["node"])
            total += _integer(child["budget"], 1, budget, "child allocation")
            if name in seen or total > budget:
                raise LedgerError("duplicate child or oversubscribed mission budget")
            seen.add(name)
    else:
        _identifier(node["grant"], "economic grant")
        native.commitment(node["scope"])
    return digest("sov-mission-node-v1", node)


def prepare(chain, owner, reference, purpose, root_node, limit, expires):
    mandates.configure(chain.genesis)
    policy = chain._state["accounts"].get(_identifier(owner), {}).get("policy")
    if not policy:
        raise LedgerError("missing mission owner")
    root = node_id(root_node)
    _integer(limit, root_node["budget"], label="total mission ceiling")
    statement = {"schema": SCHEMA, "chain": chain.chain_id, "owner": owner, "version": policy["version"],
                 "reference": _identifier(reference), "purpose": native.commitment(purpose), "root": root,
                 "limit": limit, "authorized_height": chain.height, "authorized_tip": chain.tip,
                 "expires": _integer(expires, chain.height + 1, label="mission expiry")}
    return statement


def review(chain, statement, root_node):
    expected = prepare(chain, statement["owner"], statement["reference"], statement["purpose"], root_node,
                       statement["limit"], statement["expires"])
    if canonical(expected) != canonical(statement):
        raise LedgerError("owner policy, native head, or mission terms changed since review")
    return {"statement": statement, "root_node": root_node, "approval": digest("sov-review-tree-v1", statement)}


def cancel_review(chain, owner, mission):
    account = chain._state["accounts"].get(_identifier(owner))
    if account is None:
        raise LedgerError("missing mission owner")
    native.commitment(mission)
    data = {"owner": owner, "mission": mission, "chain": chain.chain_id, "tip": chain.tip,
            "version": account["policy"]["version"]}
    return {**data, "approval": digest("sov-review-cancel-tree-v1", data)}


def _tables(db):
    db.execute("CREATE TABLE IF NOT EXISTS mission_trees (id TEXT PRIMARY KEY, statement BLOB NOT NULL,"
               "signatures BLOB NOT NULL, cancelled INTEGER NOT NULL, height INTEGER NOT NULL, tip TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS mission_tree_cancellations (tree TEXT PRIMARY KEY, receipt BLOB NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS mission_tree_nodes (tree TEXT, node TEXT, grant_id TEXT, data BLOB,"
               "result BLOB, PRIMARY KEY (tree,node), UNIQUE(tree,grant_id))")
    db.execute("CREATE TABLE IF NOT EXISTS mission_tree_edges (tree TEXT, child TEXT, parent TEXT,"
               "budget INTEGER NOT NULL, PRIMARY KEY (tree,child))")


def _attach(db, tree, root, node):
    name = node_id(node)
    if name != root:
        row = db.execute("SELECT budget FROM mission_tree_edges WHERE tree=? AND child=?", (tree, name)).fetchone()
        if not row or row[0] != node["budget"]:
            raise LedgerError("node has no signed reservation in this mission")
    current = db.execute("SELECT data FROM mission_tree_nodes WHERE tree=? AND node=?", (tree, name)).fetchone()
    if current:
        if current[0] != canonical(node):
            raise LedgerError("stored mission node differs from its commitment")
        return name
    grant = node.get("grant")
    if grant and db.execute("SELECT 1 FROM mission_tree_nodes WHERE tree=? AND grant_id=?", (tree, grant)).fetchone():
        raise LedgerError("one native grant can fund only one leaf of the same mission")
    db.execute("INSERT INTO mission_tree_nodes VALUES (?,?,?,?,NULL)", (tree, name, grant, canonical(node)))
    for child in node.get("children", ()):
        if child["node"] == root or db.execute("SELECT 1 FROM mission_tree_edges WHERE tree=? AND child=?",
                                                (tree, child["node"])).fetchone():
            raise LedgerError("a mission child cannot be counted twice or point to the root")
        db.execute("INSERT INTO mission_tree_edges VALUES (?,?,?,?)", (tree, child["node"], name, child["budget"]))
    return name


def enroll(journal, history, statement, signatures, root_node):
    chain = history.ledger
    expected = prepare(chain, statement["owner"], statement["reference"], statement["purpose"], root_node,
                       statement["limit"], statement["expires"])
    if canonical(expected) != canonical(statement) or chain.chain_id != journal.chain:
        raise LedgerError("mission authorization differs from its current owner, chain, or node")
    agent._authorize(chain, statement["owner"], signatures, message(statement))
    identity = digest("sov-mission-tree-v1", [chain.chain_id, statement["owner"], statement["reference"]])
    db = journal.db
    _tables(db)
    with db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute("SELECT statement FROM mission_trees WHERE id=?", (identity,)).fetchone()
        if old and old[0] != canonical(statement):
            raise LedgerError("mission reference already belongs to a different signed charter")
        if old:
            _bound(db, history, identity)
        else:
            db.execute("INSERT INTO mission_trees VALUES (?,?,?,0,?,?)",
                       (identity, canonical(statement), canonical(signatures), chain.height, chain.tip))
        _attach(db, identity, statement["root"], root_node)
    return {"mission": identity, "root": statement["root"], "authority": "coordination-only"}


def _bound(db, history, identity):
    chain = history.ledger
    saved = db.execute("SELECT statement,cancelled,height,tip FROM mission_trees WHERE id=?", (identity,)).fetchone()
    if not saved:
        raise LedgerError("unknown mission")
    statement = loads(saved[0])
    if (statement["chain"] != chain.chain_id or saved[2] > chain.height
            or history.tip_at(saved[2]) != saved[3]):
        raise LedgerError("mission requires a verified extension of its durable checkpoint")
    db.execute("UPDATE mission_trees SET height=?,tip=? WHERE id=?", (chain.height, chain.tip, identity))
    return statement, bool(saved[1])


def _policy(chain, charter, cancelled):
    if cancelled:
        return "cancelled"
    if chain._state["accounts"][charter["owner"]]["policy"]["version"] != charter["version"]:
        return "credentials-changed"
    if chain.height >= charter["expires"]:
        return "expired"
    return "active"


def _leaf(chain, charter, node):
    rec = chain._state["compute"]["grants"].get(node["grant"], {})
    if (rec.get("type") != mandates.PROFILE or rec["owner"] != charter["owner"]
            or scope_id(rec["scope"]) != node["scope"] or rec["limit"] > node["budget"]):
        raise LedgerError("native grant differs from its owner, reserved ceiling or permitted scope")
    status = "active"
    if rec["revoked"]:
        status = "revoked"
    elif any(chain._state["accounts"][rec[r]]["policy"]["version"] != rec[r + "_version"] for r in ("owner", "agent")):
        status = "credentials-changed"
    elif rec["uses"] == rec["max_uses"]:
        status = "complete"
    elif chain.height >= rec["expires"]:
        status = "expired"
    return {"status": status, "spent": rec["spent"], "uses": rec["uses"], "trail": rec["trail"]}


def _latest(db, identity, node, tip):
    row = db.execute("SELECT result FROM mission_tree_nodes WHERE tree=? AND node=?", (identity, node)).fetchone()
    result = loads(row[0]) if row and row[0] else None
    return result if result and result["tip"] == tip else None


def _join(db, identity, node, tip):
    children = [_latest(db, identity, c["node"], tip) for c in node["children"]]
    if any(c is None or c["status"] == "pending" for c in children):
        return {"status": "pending"}
    stopped = next((c["status"] for c in children if c["status"] not in ("complete", "active")), None)
    if any("spent" not in c for c in children):
        return {"status": stopped or "pending"}
    status = stopped or ("complete" if all(c["status"] == "complete" for c in children) else "active")
    spent = sum(c["spent"] for c in children)
    if spent > node["budget"]:
        raise LedgerError("cumulative certified spending exceeds the signed node budget")
    return {"status": status, "spent": spent, "uses": sum(c["uses"] for c in children)}


def observe(journal, history, identity, node):
    db, chain = journal.db, history.ledger
    _tables(db)
    with db:
        db.execute("BEGIN IMMEDIATE")
        charter, cancelled = _bound(db, history, identity)
        name = _attach(db, identity, charter["root"], node)
        status = _policy(chain, charter, cancelled)
        result = (_leaf(chain, charter, node) if "grant" in node else _join(db, identity, node, chain.tip))
        if status != "active":
            result["status"] = status
        result.update(node=name, tip=chain.tip, height=chain.height)
        db.execute("UPDATE mission_tree_nodes SET result=? WHERE tree=? AND node=?", (canonical(result), identity, name))
        return result


def advance(journal, history, identity, leaf, request):
    db, chain = journal.db, history.ledger
    _tables(db)
    with db:
        db.execute("BEGIN IMMEDIATE")
        charter, cancelled = _bound(db, history, identity)
        root = _latest(db, identity, charter["root"], chain.tip)
        node = _latest(db, identity, leaf, chain.tip)
        if (_policy(chain, charter, cancelled) != "active" or not root or root["status"] != "active"
                or not node or node["status"] != "active"):
            raise LedgerError("continuation requires a current active leaf and fully evaluated mission")
        row = db.execute("SELECT grant_id,data FROM mission_tree_nodes WHERE tree=? AND node=?", (identity, leaf)).fetchone()
        definition = loads(row[1])
        if (not row[0] or node_id(definition) != leaf or definition.get("grant") != row[0]
                or _leaf(chain, charter, definition)["status"] != "active" or root["spent"] > charter["limit"]):
            raise LedgerError("continuation requires its live enrolled native grant")
        signatures = db.execute("SELECT signatures FROM mission_trees WHERE id=?", (identity,)).fetchone()
        agent._authorize(chain, charter["owner"], loads(signatures[0]), message(charter))
        rec = chain._state["compute"]["grants"][row[0]]
        return mandates.act(chain, rec["agent"], row[0], request)


def cancel(journal, history, identity, signatures):
    db, chain = journal.db, history.ledger
    _tables(db)
    with db:
        db.execute("BEGIN IMMEDIATE")
        charter, _ = _bound(db, history, identity)
        owner = charter["owner"]
        version = chain._state["accounts"][owner]["policy"]["version"]
        agent._authorize(chain, owner, signatures, cancel_message(chain.chain_id, identity, version))
        receipt = {"owner": owner, "chain": chain.chain_id, "version": version, "mission": identity,
                   "height": chain.height, "tip": chain.tip, "signatures": signatures}
        db.execute("INSERT OR IGNORE INTO mission_tree_cancellations VALUES (?,?)", (identity, canonical(receipt)))
        db.execute("UPDATE mission_trees SET cancelled=1 WHERE id=?", (identity,))
    return {"mission": identity, "status": "cancelled"}
