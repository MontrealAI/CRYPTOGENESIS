"""Original inputs and exact reference projections for the two studied domains."""

from itertools import groupby

from qualification.observation_frontier import sources

from . import aggregate, constructor

FEATURES = {
    "history": {"balance_before": "int", "balance_after": "int", "transaction_count": "int"},
    "proof": {"partition": "text", "axioms": "list", "ordinal": "int"},
}
CHOICES = {"history": [], "proof": ["paper1", "papers2to4", "machine"]}


def scope(domain, program):
    return {"domain": domain, "source_sha256": aggregate.digest(sources.SCOPE[domain]),
            "program_sha256": aggregate.digest(program)}


def history_rows():
    observations, receipt = sources.history()
    rows = []
    for _, entries in groupby(sorted(observations), key=lambda key: key.split("/")[1]):
        previous = None
        for key in entries:
            current = observations[key]
            if previous is not None:
                rows.append({"balance_before": previous["balance"]["alice"], "balance_after": current["balance"]["alice"],
                             "transaction_count": len(current["transactions"])})
            previous = current
    return rows, receipt


def proof_rows():
    observations, receipt = sources.proof()
    names = sorted(key for key in observations if key.startswith("statement/"))
    return [{"partition": observations[key]["part"], "axioms": observations[key]["axioms"], "ordinal": i}
            for i, key in enumerate(names)], receipt


def project(domain, program):
    constructor.validate(program, FEATURES[domain], CHOICES[domain])
    rows, receipt = {"history": history_rows, "proof": proof_rows}[domain]()
    return [constructor.evaluate(program, row) for row in rows], receipt


def exact(domain):
    """Read the independently reconstructed source without using the generated expression."""
    if domain == "history":
        records, receipt = sources.history(reference=True)
        values = []
        for name, entries in groupby(sorted(records), key=lambda key: key.rsplit("/", 1)[0]):
            prefix = [records[key]["balance"]["alice"] for key in entries]
            values.extend(max(before, after) - min(before, after) for before, after in zip(prefix, prefix[1:]))
        return values, receipt
    if domain == "proof":
        records, receipt = sources.proof(reference=True)
        paper_one = {key for key, row in records.items()
                     if key.startswith("statement/") and row["part"] == "paper1"}
        statements = sorted(key for key in records if key.startswith("statement/"))
        return [int(key in paper_one) for key in statements], receipt
    raise ValueError("unsupported original source")
