"""Local TEST revision history of research questions, evidence and decision value."""

from contextlib import closing
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import sqlite3

from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.ledger import _identifier, _integer, _object
from cryptogenesis.wallet_storage import private_directory
from .productive_cycle_discovery import discover, information


PROFILE = "sovereign.discovery-portfolio.test.v1"


def _pin(data):
    return sha256(canonical(data)).hexdigest()


def example():
    return {"schema": PROFILE, "previous": None, "beneficiary": "publisher", "objective": "pilot",
            "graph": {"pilot": ["licence", "duplicate-rate", "volume"],
                      "licence": [], "duplicate-rate": [], "volume": []},
            "tests": {"duplicate-rate": {"cost": 12, "outcomes": [[1, 80, 10000], [1, -60, 0]]},
                      "volume": {"cost": 31, "outcomes": [[1, 80, 10000], [1, -60, 0]]}},
            "observations": [{"id": "terms", "question": "licence", "origin": "licence-review",
                              "finding": "supported", "evidence": "internal-use-permitted"}],
            "question_limit": 32, "budget": 20}


def _resolve(request, old, revision):
    _object(request, set(example()), "portfolio")
    if request["schema"] != PROFILE:
        raise ValueError("unsupported research portfolio")
    _identifier(request["beneficiary"])
    root = _identifier(request["objective"])
    _integer(request["budget"], 0)
    graph = request["graph"]
    _object(graph)
    if len(graph) > 256:
        raise ValueError("too many questions")
    tests = _object(request["tests"])
    if not tests.keys() <= graph.keys():
        raise ValueError("unknown test question")
    values = {}
    for node, spec in tests.items():
        _object(spec, {"cost", "outcomes"})
        values[node] = information(spec["outcomes"], spec["cost"])
    observations = request["observations"]
    if type(observations) is not list or len(observations) > 128:
        raise ValueError("invalid observations")
    facts, sources = {}, {}
    for observation in observations:
        _object(observation, {"id", "question", "origin", "finding", "evidence"})
        identity = _identifier(observation["id"])
        question = _identifier(observation["question"])
        origin = _identifier(observation["origin"])
        finding = observation["finding"]
        evidence = observation["evidence"]
        if (identity in facts or question not in graph or graph[question]
                or finding not in ("supported", "negative", "withdrawn")
                or type(evidence) is not str or not evidence.strip() or len(evidence) > 1024):
            raise ValueError("invalid or repeated leaf observation")
        facts[identity] = observation
        sources.setdefault(question, {}).setdefault(origin, set()).add(finding)
    previous = {} if old is None else {row["id"]: row for row in old["observations"]}
    if old is not None:
        if any(old[k] != request[k] for k in ("beneficiary", "objective", "graph")):
            raise ValueError("new objective or graph requires a separate portfolio")
        if not previous.keys() <= facts.keys():
            raise ValueError("withdraw evidence explicitly")
        for name, row in previous.items():
            if any(row[k] != facts[name][k] for k in ("origin", "question")):
                raise ValueError("observation identity changed")
    changed = sorted(k for k in facts if facts[k] != previous.get(k))
    known, adverse = set(), set()
    for node, groups in sources.items():
        findings = set.union(*groups.values())
        if "negative" in findings:
            adverse.add(node)
        elif "supported" in findings:
            known.add(node)
    affected = {facts[k]["question"] for k in changed if k in previous}
    graph_state = discover(graph, root, known, budget=request["question_limit"])
    invalidated = discover(graph, root, known, withdrawn=affected)["invalidated"]
    adverse = sorted(adverse.intersection(graph_state["visited"]))
    queue = []
    for node in graph_state["questions"]:
        if node in adverse:
            continue
        if node not in values:
            queue.append({"question": node, "cost": None, "increment": None, "decision": "unpriced"})
            continue
        cost = tests[node]["cost"]
        value = values[node]
        queue.append({"question": node, "cost": cost, **value,
                      "decision": "over-budget" if cost > request["budget"] else value["decision"]})
    # Select just the next experiment. Recalculate marginal value after each new observation.
    queue.sort(key=lambda x: (x["decision"] != "experiment", -Fraction(x["increment"] or 0), x["question"]))
    if adverse:
        recommendation = "stop"
    elif graph_state["unvisited"] or graph_state["cycles"]:
        recommendation = "incomplete"
    elif graph_state["resolved"]:
        recommendation = "propose"
    elif queue and queue[0]["decision"] == "experiment":
        recommendation = "experiment"
    else:
        recommendation = "defer"
    result = {"network": "TEST", "production_authorized": False, "revision": revision,
              "recommendation": recommendation, "queue": queue, "adverse": adverse,
              "next_question": queue[0]["question"] if recommendation == "experiment" else None,
              "graph": graph_state, "invalidated": invalidated, "changed": changed,
              "source_counts": {k: len(v) for k, v in sources.items()},
              "request_pin": _pin(request)}
    return {**result, "head": _pin(result)}


def _access(directory, request=None, *, history=False):
    writing = request is not None
    folder = private_directory(Path(directory), "private portfolio directory required", create=writing)
    path = folder / "research.sqlite3"
    if path.is_symlink() or (not writing and not path.is_file()):
        raise ValueError("missing or invalid research journal")
    if writing:
        request = loads(canonical(request))
        _object(request, set(example()))
    records = []
    prior = head = None
    uri = path.resolve().as_uri() + ("?mode=rwc" if writing else "?mode=ro")
    with closing(sqlite3.connect(uri, uri=True, isolation_level=None)) as db:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 2 * MAX_BYTES)
        db.execute("PRAGMA trusted_schema=OFF")
        if writing:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, request BLOB, head TEXT)")
        db.execute("BEGIN IMMEDIATE" if writing else "BEGIN")
        for seq, raw, pin in db.execute("SELECT seq,request,head FROM events ORDER BY seq"):
            item = loads(raw)
            if seq > 128 or seq != len(records) + 1 or item["previous"] != head:
                raise ValueError("broken event history")
            reply = _resolve(item, prior, seq)
            if reply["head"] != pin:
                raise ValueError("portfolio head mismatch")
            records.append([item, reply])
            prior, head = item, pin
        if writing:
            for item, reply in records:
                if canonical(item) == canonical(request):
                    return reply
            if request["previous"] != head or len(records) >= 128:
                raise ValueError("stale revision or exhausted portfolio capacity")
            reply = _resolve(request, prior, len(records) + 1)
            db.execute("INSERT INTO events VALUES(?,?,?)", (reply["revision"], canonical(request), reply["head"]))
            db.commit()
            return reply
        if not records:
            raise ValueError("empty portfolio")
        return records if history else records[-1][1]


def record(directory, request):
    return _access(directory, request)


def replay(directory, *, history=False):
    """Set history=True for every original input and recomputed result in order."""
    return _access(directory, history=history)


def rehearse(directory):
    request = example()
    before = record(directory, request)
    request["previous"] = before["head"]
    request["observations"][0].update(finding="negative", evidence="corrected-licence-excludes-use")
    after = record(directory, request)
    return {"network": "TEST", "production_authorized": False, "before": before, "after": after}
