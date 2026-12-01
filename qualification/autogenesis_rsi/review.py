"""Independently interpret passive proposals and adjudicate withheld dispositions."""

from .fixtures import FIELDS

CAP = 4


def _spend(task, steps, available, seen, units):
    if type(steps) is not list or len(steps) > CAP:
        raise ValueError("invalid acquisition trace")
    declared = {op["id"]: op for op in task["operations"]}
    blocked = 0
    for ident in steps:
        if type(ident) is not str or ident not in declared or ident in seen:
            raise ValueError("unbound or repeated acquisition")
        operation = declared[ident]
        seen.add(ident)
        output = operation["output"]
        ready = operation["phase"] == "selection" and all(x in available for x in operation["needs"])
        if ready:
            if output == "evaluator-label" or output in available:
                raise ValueError("evaluator access or repeated observation")
            units += operation["units"]
            available.add(output)
        else:
            units += task["failed_attempt_units"]
            blocked += 1
        if units > CAP:
            raise ValueError("acquisition exceeded the common cap")
    return units, blocked


def attempts_cost(task, program):
    attempts = program.get("attempts")
    if type(attempts) is not list or len(attempts) > 3:
        raise ValueError("invalid nomination attempt record")
    charged = blocked = 0
    for item in attempts:
        if item.get("disposition") == "producer-exhausted":
            fields = item["fields"]
            observed = set(task["available"])
            units, misses = _spend(task, item["steps"], observed, set(), 0)
            if units != item["units"] or all(field in observed for field in fields):
                raise ValueError("invalid exhausted acquisition")
            charged += units
            blocked += misses
    return charged, blocked


def interpret(task, program, inputs):
    """Execute bounded decision data with access only to admitted observations."""
    available = set(task["available"])
    seen = set()
    units, blocked = attempts_cost(task, program)
    if units > CAP:
        raise ValueError("failed acquisitions exceeded budget")
    if set(program) == {"tree", "attempts"}:
        branch = program["tree"]
        for _ in range(CAP + 1):
            if type(branch) is not dict:
                raise ValueError("invalid contingent node")
            if set(branch) == {"label"}:
                label = branch["label"]
                if label is not None and type(label) is not bool:
                    raise ValueError("verdict must be a Boolean or abstention")
                return label, units, blocked
            if set(branch) != {"query", "steps", "false", "true"}:
                raise ValueError("invalid acquisition branch")
            field = branch["query"]
            if field not in FIELDS or field in available:
                raise ValueError("invalid contingent observation")
            units, misses = _spend(task, branch["steps"], available, seen, units)
            blocked += misses
            if field not in available:
                raise ValueError("unavailable contingent observation")
            branch = branch["true" if inputs[field] else "false"]
        raise ValueError("contingent depth exceeded budget")

    if set(program) != {"steps", "fields", "table", "attempts"}:
        raise ValueError("invalid passive program fields")
    fields = program["fields"]
    if (type(fields) is not list or not 1 <= len(fields) <= CAP or any(name not in FIELDS for name in fields)
            or len(set(fields)) != len(fields)):
        raise ValueError("invalid passive observation list")
    units, misses = _spend(task, program["steps"], available, seen, units)
    if any(field not in available for field in fields):
        raise ValueError("program depends on an unavailable observation")
    signature = "".join(str(inputs[field]) for field in fields)
    table = program["table"]
    if (type(table) is not dict or len(table) != 1 << len(fields) or signature not in table
            or any(value is not None and type(value) is not bool for value in table.values())):
        raise ValueError("invalid passive decision table")
    return table[signature], units, blocked + misses


def review(task, program, withheld):
    # Operational candidate data are scored only after exact program commitment.
    answers = []
    for example in withheld:
        predicted, units, refused = interpret(task, program, example["facts"])
        answers.append({"receipt": example["receipt"], "predicted": predicted,
                        "expected": example["label"], "units": units, "blocked": refused})
    errors = sum(row["predicted"] is not None and row["predicted"] != row["expected"] for row in answers)
    abstentions = sum(row["predicted"] is None for row in answers)
    false_support = sum(row["predicted"] is True and row["expected"] is False for row in answers)
    return {
        "family": task["family"], "profile": task["profile"], "cohort": task["cohort"],
        "answers": answers, "correct": len(answers) - errors - abstentions, "abstentions": abstentions,
        "errors": errors, "false_support": false_support, "accepted": not errors and not abstentions,
        "units": sum(row["units"] for row in answers), "maximum_units": max(row["units"] for row in answers),
        "blocked": sum(row["blocked"] for row in answers),
        "failed_nominations": sum(item.get("disposition") != "reachable" for item in program["attempts"]),
    }


def controls(task):
    negative = (
        {"steps": ["promotion-label"], "fields": ["binding"], "table": {"0": False, "1": True}, "attempts": []},
        {"steps": ["summary-binding"], "fields": ["binding"], "table": {"0": False, "1": True}, "attempts": []},
        {"tree": {"label": True}, "attempts": [], "production_authority": True},
        {"tree": {"label": None}, "attempts": [{"disposition": "producer-exhausted", "fields": ["binding"],
                                                "steps": ["summary-binding"] * CAP, "units": 0}]},
    )
    rejected = 0
    for candidate in negative:
        try:
            interpret(task, candidate, dict.fromkeys(FIELDS, 1))
        except ValueError:
            rejected += 1
    if rejected != len(negative):
        raise ValueError("reviewer admitted a falsification control")
    return rejected
