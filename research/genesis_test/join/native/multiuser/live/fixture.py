# Single administrative domain. Only synthetic role fixtures share this worker.
# Never load this adapter in a visitor, observer or validator.
fixture_dispatch = dispatch
fixtures = {}
def dispatch(name, op, *args):
    global actor
    if name not in (*PARTIES, "gov") or op in ("seat", "enroll_role", "unlock"):
        raise ValueError("Unknown fixture")
    actor = fixtures.get(name)
    try:
        result = fixture_dispatch(op, *args)
        fixtures[name] = actor
        return result
    finally:
        actor = None
