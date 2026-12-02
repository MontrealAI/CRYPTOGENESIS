"""Build an unsigned economic plan from an objective and enrolled action choices."""

from pathlib import Path
from base64 import b64encode
import json
from subprocess import DEVNULL, run
from tempfile import TemporaryDirectory, TemporaryFile

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object

from . import agent


SCHEMA = "sovereign.agent-planning-catalogue.v1"
LIMIT = 32 * 1024


def _text(value, limit, label):
    if type(value) is not str or not value.strip() or len(value.encode("utf-8")) > limit:
        raise LedgerError(f"{label} requires nonempty bounded text")
    return value.strip()


def provider(executable):
    path = Path(executable)
    if not path.is_absolute() or not path.is_file():
        raise LedgerError("the planner must be an operator-enrolled absolute executable")

    def choose(brief):
        with TemporaryDirectory(prefix="sovereign-planning-") as directory, TemporaryFile() as output:
            command = json.dumps(brief, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            response = run([str(path)], input=command, stdout=output, stderr=DEVNULL, cwd=directory,
                           env={"PATH": "/usr/bin:/bin", "LANG": "C"}, timeout=22, check=False)
            output.seek(0)
            data = output.read(LIMIT + 1)
        if response.returncode or not 1 <= len(data) <= LIMIT:
            raise LedgerError("the enrolled planner did not produce one bounded decision")
        return loads(data)

    return choose


def draft(ledger, owner, objective, catalogue, choose=None):
    """A planner may select enrolled steps, and the wallet reviews their exact parameters."""
    objective = _text(objective, 2048, "mission objective")
    _object(catalogue, {"schema", "chain", "owner", "principal", "lifetime", "funds", "fees", "actions"},
            "agent planning catalogue")
    if (catalogue["schema"] != SCHEMA or catalogue["owner"] != owner or catalogue["chain"] != ledger.chain_id
            or len(json.dumps(catalogue, ensure_ascii=False).encode("utf-8")) > 4 * LIMIT):
        raise LedgerError("planning choices do not belong to this enrolled owner and chain")
    lifetime = _integer(catalogue["lifetime"], 1, 100_000, "planning lifetime in certified blocks")
    actions, brief = {}, []
    options = catalogue["actions"]
    if type(options) is not list or not 1 <= len(options) <= agent.LIMIT:
        raise LedgerError("provide a bounded catalogue of exact actions")
    for entry in options:
        _object(entry, {"label", "step"}, "enrolled planning action")
        step = _object(entry["step"], {"id", "after", "kind", "parameters"}, "enrolled planning step")
        name = _identifier(step["id"], "enrolled action ID")
        if name in actions:
            raise LedgerError("enrolled actions repeat an identity")
        if type(step["after"]) is not list or any(type(item) is not str for item in step["after"]):
            raise LedgerError("enrolled action dependencies must be explicit")
        actions[name] = step
        brief.append({"id": name, "label": _text(entry["label"], 256, "enrolled action label"), "after": step["after"]})

    if choose is None:
        prerequisites = {parent for step in brief for parent in step["after"]}
        if len(actions.keys() - prerequisites) != 1:
            raise LedgerError("multiple enrolled routes require an explicit planning choice")
        selection = {"steps": list(actions)}
    else:
        selection = choose({"objective": objective, "actions": brief,
                            "decision_schema": {"steps": ["enrolled action ID"]}})
    _object(selection, {"steps"}, "planner decision")
    selected = selection["steps"]
    if (type(selected) is not list or not 1 <= len(selected) <= agent.LIMIT
            or any(type(item) is not str or item not in actions for item in selected)
            or len(set(selected)) != len(selected)):
        raise LedgerError("planner must choose unique enrolled action identities")
    reference = b64encode(objective.encode("utf-8")).decode("ascii")
    result = agent.prepare(ledger, {
        "objective": digest("sovereign-agent-objective-v1", reference),
        "owner": owner, "principal": catalogue["principal"], "expires": ledger.height + lifetime,
        "funds": catalogue["funds"], "fees": catalogue["fees"], "steps": [actions[name] for name in selected],
    })
    canonical(result)
    return result
