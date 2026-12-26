"""Validate the replacement watch under the original incident lock. No unlock."""
from retained_reconciliation import LAST, START, STOP, SCOPE, need, pin
from reboot_guard import DEPLOYMENT, inspect_locked


def remaining(root, index):
    need(type(index) is int and 6 <= index < 108)
    slots = []
    for i in range(index, 108):
        end = min(START + i * 3200 + 3300, STOP)
        run = pin(["community-00001-local-lease/1", root, START, i, end])
        slots.append(dict(run=run, stop=end, descriptor=root))
    need(slots[-1]["stop"] == STOP)
    return slots


def verify_transition(old, new, independent_digest, scope, period, watch, clock):
    """Caller supplies a separately authenticated digest and an OwnerWatch."""
    need(pin(old) == DEPLOYMENT and pin(scope) == SCOPE)
    need(pin(new) == independent_digest)
    need(set(new) == {"previous", "retained", "deployment", "first_index"})
    need(new["previous"] == DEPLOYMENT and new["retained"] == LAST)
    i = new["first_index"]
    need(i == period["index"] and period["signing"] is False)
    slots = remaining(new["deployment"]["protection_pin"], i)
    root = slots[0]["descriptor"]
    need(root != old["protection_pin"])
    need(new["deployment"] == dict(old, protection_pin=root,
         approval=pin(dict(plans=slots, scope=scope))))
    need(watch.bound["plan"] == old["plan"] and watch.bound["run"] == old["run"])
    need(watch.bound["stop"] == STOP)
    need(set(watch.keys) == {"ml-dsa-65", "slh-dsa-sha2-128f"})
    begin = clock()
    # Do not start during the overlap with the preceding slot.
    need(START + i*3200 + 100 <= begin < slots[0]["stop"])
    watch.update()
    need(pin(dict(bound=watch.bound, keys=watch.keys)) == root)
    need(watch(old["run"], STOP) is True)
    need(begin <= clock() < min(START + (i+1)*3200, STOP))
    need(pin(new) == independent_digest)
    return dict(first_index=i, remaining=len(slots), stop=STOP, signing=False)


def inspect_successor(root, old, new, independent_digest, scope, watch, clock):
    """Under the same exclusive custody lock, before and after fresh watch proof."""
    prior = inspect_locked(root, old, scope, clock)
    result = verify_transition(old, new, independent_digest, scope, prior, watch, clock)
    need(inspect_locked(root, old, scope, clock) == prior)
    return result
