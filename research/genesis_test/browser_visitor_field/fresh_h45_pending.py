"""Inspect a reserved browser request. Never allocate, sign, admit or clear a claim."""
from cryptogenesis.codec import canonical, loads
from fresh_h45_provider import H3, SEATS, digest, pin
from fresh_h45_receipts import check_intent, need
from fresh_h45_recovery import private, read
from fresh_h45_link import fingerprint


def inventory(root):
    private(root)
    return {p.name: fingerprint(read(p, 2048)) for p in root.iterdir()}


def audit(root, request_path, funded, *, previous, run, authority, rebuilt,
          preview, browser_id, request_sha, ttl=1, interrupted=None):
    """Check all three seat phases and the one reserved nonce against a pinned baseline."""
    need(all(pin(x) for x in (previous, run, authority, rebuilt, preview, browser_id, request_sha)))
    need(authority != rebuilt and type(ttl) is int and ttl == 1)
    before = inventory(root)
    prior = dict(before)
    raw = read(request_path, 131072)
    need(fingerprint(raw) == request_sha)
    req = loads(raw, max_bytes=131072)
    need(raw in (canonical(req), canonical(req) + b'\n') and req.pop('id') == browser_id)
    check_intent(funded, req, browser_id, ttl)

    def take(name):
        need(name in prior)
        data = read(root / name, 2048)
        need(name in prior and prior.pop(name) == fingerprint(data))
        doc = loads(data, max_bytes=2048)
        need(data == canonical(doc) + b'\n')
        return doc

    wires = set()
    for label, decision in (('source', preview), ('preview', preview), ('active', rebuilt)):
        for seat in SEATS:
            doc = take(f'h4-fresh-{label}-{run}-{seat}.claim')
            wire = doc['wire']
            need(pin(wire) and wire not in wires and
                 doc == dict(run=run, seat=seat, decision=decision, wire=wire))
            wires.add(wire)
    if interrupted is not None:
        closed=before.copy()
        items=interrupted if type(interrupted) is list else [interrupted]
        need(len(items) in (1,2))
        for entry in reversed(items):
            need(set(entry)=={'run','preview','baseline'})
            extra=entry['run']
            need(all(pin(v) for v in entry.values()) and extra!=run)
            for label,seats in [('source',SEATS),('preview',SEATS[:1])]:
                for seat in seats:
                    name=f'h4-fresh-{label}-{extra}-{seat}.claim'
                    doc=take(name)
                    closed.pop(name)
                    wire=doc['wire']
                    need(pin(wire) and wire not in wires and doc == dict(
                        run=extra,seat=seat,decision=entry['preview'],wire=wire))
                    wires.add(wire)
            need(digest(closed)==entry['baseline'])
    nonce = digest(dict(floor=H3, nonce=1))
    for phase, key, decision, reference in (('run', run, authority, authority),
                                            ('sponsor', nonce, rebuilt, browser_id)):
        need(take(f'fresh-controller-{phase}-{key}.claim') ==
             dict(role='controller', phase=phase, run=run, decision=decision,
                  floor=H3, reference=reference))
    need(not any(n.startswith(('fresh-controller-admit-', 'fresh-controller-sponsor-'))
                 for n in prior))
    need(digest(prior) == previous and inventory(root) == before)
    need(read(request_path, 131072) == raw)
    return dict(inventory=digest(before), activation=False, settlement=False,
                owner_reconciliation_required=True, request=browser_id, height=3)


def owner_only(claims, sponsor, expected):
    """Compare the entire local inventory after the old controller has closed."""
    need(claims != sponsor and len(expected) == 2 and all(pin(v) for v in expected))
    need(not any(private(sponsor).iterdir()))
    current = inventory(claims)
    need(len(current) == 2 and set(current.values()) == set(expected))
    for name in current:
        data = read(claims / name, 2048)
        doc = loads(data, max_bytes=2048)
        need(pin(doc['run']) and name == 'fresh-owner-renew-' + doc['run'] + '.claim')
        need(doc['role'] == 'owner' and doc['phase'] == 'renew' and doc['floor'] == H3)
        need(canonical(doc) + b'\n' == data and fingerprint(data) == current[name])
    need(inventory(claims) == current and not any(private(sponsor).iterdir()))
    return dict(inventory=digest(current), activation=False, settlement=False)
