"""Read-only replacement verifiers for the opt-in chartered TEST ledger.

The installed predecessor checks all actual evidence. A candidate supplies its
own executable interpreter and report format, not a dispatch name or a host
path. The adapter is an installed protocol version, not a right to arbitrary
host execution. Unknown substrates require separately reviewed software.
"""
from . import chartered_procedure as legacy
from . import founder_continuity as fc
from .codec import digest
from .ledger import LedgerError, _integer, _object

FIELD = "verification_handoff"
ABI = "sovereign.test.readonly-evidence.v1"
LINEAR = "sovereign.test.exact-linear.v1"
FUEL = 250_000
MAX_WORDS = 128


def bindings(current, vote, successor, roles):
    """Bind the exact old and new decision procedures and identity state migration."""
    pins = legacy.bindings(current, vote, successor, roles)
    migration = [pins["migration"], current["verification"], successor,
                 "replace-verifier-only", "preserve-accounts-escrows-authorities-and-history"]
    pins.update(implementation=digest(ABI + ".implementation", [pins["implementation"], successor]),
                migration=digest(ABI + ".migration", migration))
    return pins


def evaluate(descriptor, reports):
    """Run only the ledger's isolated query interface. No economic state enters it."""
    if descriptor is None or descriptor["vm"] == legacy.VM:
        legacy._reports(reports)
        return descriptor is None or legacy.accepts(descriptor["program"], reports)
    if descriptor["vm"] == LINEAR:
        # A separate exact arithmetic engine. No conversion through Wasm or floats.
        spec = _object(descriptor["program"], {"weights", "target"}, "linear predicate")
        weights = spec["weights"]
        if type(weights) is not list or not 1 <= len(weights) <= MAX_WORDS:
            raise LedgerError("invalid linear arity")
        for w in weights:
            _integer(w, -65535, 65535, "linear coefficient")
        target = _integer(spec["target"])
        if type(reports) is not list or not 1 <= len(reports) <= MAX_WORDS:
            raise LedgerError("invalid evidence word count")
        values = [_integer(x, label="evidence word") for x in reports]
        return len(values) == len(weights) and sum(w*x for w, x in zip(weights, values)) == target
    if descriptor["vm"] != ABI:
        raise LedgerError("unknown installed verifier adapter")
    code = _object(descriptor["program"], {"module", "language", "input_format"}, "verifier implementation")
    fc._evidence(code["language"])
    fc._evidence(code["input_format"])
    if type(reports) is not list or not 1 <= len(reports) <= MAX_WORDS:
        raise LedgerError("invalid evidence word count")
    words = {str(i): n for i, n in enumerate(reports, 1) if _integer(n, label="evidence word")}
    words["0"] = len(reports)
    if type(code["module"]) is not str:
        raise LedgerError("expected a canonical encoded verifier")
    from sovereign_compute import isolated_vm
    from sovereign_compute.runtime import ExecutionFailure
    # A missing or failed worker must stop local validation, never select
    # another machine or count as the candidate's required negative verdict.
    isolated_vm.validate(code["module"], strict=True)
    target = dict(module=code["module"], owner=0, balance=0, words=words)
    try:
        effects = isolated_vm.execute({"1": target}, 1, 0, 0, (0, 0, 0), FUEL, "", {},
                                      readonly=True, strict=True)
    except ExecutionFailure as error:
        raise LedgerError("evidence machine did not complete") from error
    if effects["result"] not in (0, 1):
        raise LedgerError("verifier must return an explicit binary decision")
    return effects["result"] == 1


def check(current, terms, roles):
    previous = current["verification"]
    if not evaluate(previous, terms["reports"]):
        raise LedgerError("predecessor refused reported coverage")
    successor = _object(terms["verification"], {"vm", "program", "policy", "accept", "refuse"},
                        "replacement verifier")
    if successor["vm"] == LINEAR and current.get("candidate_text") != legacy.V333_CONSTITUTION:
        raise LedgerError("unknown installed verifier adapter")
    fc._evidence(successor["policy"])
    expected = bindings(current, terms["procedure"], successor, roles)
    if any(terms[name] != value for name, value in expected.items()):
        raise LedgerError("reviewed verifier or migration differs from the installed predecessor")
    # Only hypothetical reports reach the proposed implementation. The installed
    # rules must remain in force until a successful certified activation.
    if not evaluate(successor, successor["accept"]) or evaluate(successor, successor["refuse"]):
        raise LedgerError("replacement verifier must demonstrate both acceptance and refusal")
