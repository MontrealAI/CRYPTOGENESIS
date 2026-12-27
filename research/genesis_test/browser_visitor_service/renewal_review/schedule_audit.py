"""Offline schedule audit only. Does not open a lease or authorize signing."""
from retained_reconciliation import START, STOP, SCOPE, need, pin


def audit_schedule(descriptor, expected, scope, claimed, now):
    need(pin(descriptor) == expected)
    need(descriptor["schema"] == "community-public-owner-launch/3")
    need((descriptor["start"], descriptor["stop"]) == (START, STOP))
    need(pin(scope) == SCOPE and type(now) is int and START <= now < STOP)
    root = descriptor["protection_pin"]
    slots = []
    for i, start in enumerate(range(START, STOP, 3200)):
        end = min(start + 3300, STOP)
        run = pin(["community-00001-local-lease/1", root, START, i, end])
        slots.append(dict(run=run, stop=end, descriptor=root))
        if end == STOP:
            break
    need(pin(dict(plans=slots, scope=scope)) == descriptor["approval"])
    need(tuple(claimed) == tuple(s["run"] for s in slots[:6]))
    live = [i for i,s in enumerate(slots) if START + i*3200 <= now < s["stop"]]
    need(len(live) == 1 and live[0] >= len(claimed))
    i = live[0]
    return dict(index=i, start=START+i*3200, end=slots[i]["stop"],
                skipped=list(range(len(claimed), i)), stop=STOP, signing=False)
