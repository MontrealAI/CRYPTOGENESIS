"""Predecessor-controlled evidence programs for explicitly enrolled TEST origins.

A report is a pair of signed, nonempty eight-bit sets of completed checks.
The published evidence policy assigns their meaning. A straight-line program
maps the two sets to the eight checks it considers covered. Only full coverage
passes. Its only power is to refuse a prospective procedure change. The VM
cannot access ledger state, install code, or omit any required signature.

The two operators and affected owners use their current account policies.
Their signatures bind the same case, phase, state and evidence as the three
electorates. Neither independence of control nor truth of off-chain reports
can be inferred from distinct keys.
"""
from . import founder_continuity as fc
from .codec import canonical, digest
from .ledger import LedgerError, _integer, _object

FIELD = "procedure_admission"
VM = "sovereign.test.evidence.u8.v1"
FULL = 255
CHARTER = ("f57cf67e91301d3b350e470a1669a240e340cfbe6642f455fb785cde4478a13a3f7d7a94d4422a9d55af64e6d9ea9b01:"
           "9bb23a53c68f72180b17746535b4f8b7cae52f34ee6258dfce643d8c4fb61d27e301bee394f62cbd0c5db1b39cd1bf41")
CONSTITUTION = ("a1f329d2cc81689873f0ea8362b48566e2c09c04d952605771477e04c6128ee07a18322c512e53be878b9400fab06bc5:"
                "7ec75f2a90cfd62387a688dccf5fc900ac80c0176336171af7c352fe3f8d27bbe5d58fe5bb17903154ffdbe40bf9b132")


# Unsigned review commitments. Never change the prior replay constants.
V333_CHARTER = "0a10e3bbb3eef1dc6f17dc738d4d6a5f53376d5080b5f7c4d6cc5125fa2553fd3d24303d531514c27a5e4301ed8c0ad4:f3a492f6603daf830c178db9856b623f20d138eb0aa5c94d4825926ebc03279ffdcbf4ae0ee269559918878b6860e12a"
V333_CONSTITUTION = "5ebd319a8e8f1a4008e187a1b220c5884b9c0b15483338c0dd52d2ec894cf3668eb4af6dac841738bd4889223c14ec55:0bfb305593aff958caffb580cc0e8adc4675f3b5eab201b0cd4e212bf3ebc409ed019cbb1eb90adcf720c46399fcf1cb"


def configure(genesis, schedule):
    roles = _object(schedule[FIELD], {"operators", "owners"}, "procedure roles")
    expected = V333_CHARTER if schedule.get("candidate_text") == V333_CONSTITUTION else CHARTER
    if _object(genesis.get("founder_authority")).get(fc.CHARTER) != expected:
        if expected == V333_CHARTER:
            raise LedgerError("wrong candidate Charter")
        raise LedgerError("procedure trial requires the prospective Edition 2.4 Charter")
    if not schedule.get("enforce_coverage"):
        raise LedgerError("procedure admission requires effective coverage")
    names = set()
    accounts = _object(genesis.get("accounts"))
    for role, participants in roles.items():
        if (type(participants) is not list or not 1 <= len(participants) <= 8
                or (role == "operators" and len(participants) != 2)):
            raise LedgerError("incomplete procedure roles")
        for name in participants:
            if type(name) is not str or name in names or name not in accounts:
                raise LedgerError("procedure roles require distinct enrolled accounts")
            names.add(name)


def message(body, role, name):
    return b"SOVEREIGN/TEST/procedure/v1\x00" + canonical([role, name, body])


def consent(chain, state, item, roles):
    """Require fresh signatures even when replaying a ratified case at activation."""
    proofs = _object(item["proof"][FIELD], set(roles), "readiness and affected rights")
    policies = {}
    for role, participants in roles.items():
        signatures = _object(proofs[role], set(participants), role)
        for name in participants:
            if name not in state["accounts"]:
                raise LedgerError("missing current procedure participant")
            policy = state["accounts"][name]["policy"]
            fc._authorize(chain, state, policy, signatures[name], message(item["body"], role, name))
            policies[name] = policy
    return digest(VM + ".consent", [roles, policies])


def _reports(reports):
    if type(reports) is not list or len(reports) != 2:
        raise LedgerError("require both coverage reports")
    return [_integer(value, 1, FULL, "coverage report") for value in reports]


def accepts(program, reports):
    """Registers 0 and 1 are the two reports. Each instruction appends one byte."""
    regs = _reports(reports)
    if type(program) is not list or not 1 <= len(program) <= 64:
        raise LedgerError("invalid evidence program length")
    for instruction in program:
        if type(instruction) is not list or len(instruction) != 3:
            raise LedgerError("invalid evidence instruction")
        op, left, right = instruction
        a = regs[_integer(left, 0, len(regs) - 1, "earlier register")]
        if op == "rotate":
            shift = _integer(right, 1, 7, "rotation")
            result = (a << shift | a >> (8 - shift)) & FULL
        elif op == "mask":
            result = a & _integer(right, 0, FULL, "mask")
        elif op == "nand":
            b = regs[_integer(right, 0, len(regs) - 1, "earlier register")]
            result = FULL ^ (a & b)
        else:
            raise LedgerError("unsupported evidence instruction")
        regs.append(result)
    return regs[-1] == FULL


def bindings(current, rule, procedure, roles):
    """Exact, scope-limited migration. The rest of the ledger remains untouched."""
    from .chartered_test import transition_pins
    pins = transition_pins(current, rule)
    return {
        **pins,
        "rights": digest(VM + ".roles", roles),
        "rehearsal": digest(VM + ".vectors", [procedure["accept"], procedure["refuse"]]),
        "evidence_policy": digest(VM + ".policy", [
            pins, current["verification"], procedure,
        ]),
    }


def check(current, terms, roles):
    # Only the predecessor judges the reports for this case. Dry runs of the
    # candidate are on distinct, explicitly hypothetical inputs.
    reports = _reports(terms["reports"])
    previous = current["verification"]
    if previous and not accepts(previous["program"], reports):
        raise LedgerError("predecessor refused reported coverage")
    new = _object(terms["verification"], {"vm", "program", "policy", "accept", "refuse"},
                  "successor evidence procedure")
    fc._evidence(new["policy"])
    if new["vm"] != VM:
        raise LedgerError("unsupported evidence machine")
    if not accepts(new["program"], new["accept"]) or accepts(new["program"], new["refuse"]):
        raise LedgerError("successor must demonstrate both acceptance and refusal")
    if any(terms[field] != value for field, value in bindings(current, terms["procedure"], new, roles).items()):
        raise LedgerError("procedure bindings do not match reviewed terms")
