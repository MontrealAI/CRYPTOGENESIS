"""One continuation of a verified unsigned reservation. No key or network access."""
from fresh_h45_pending import audit, inventory, read, digest, pin, need, fingerprint, SEATS, H3, canonical, loads
from fresh_h45_claims import journal


class Reservation:
    def __init__(self, root, path, funded, closed_pin, **pins):
        self.root, self.path, self.pins = root, path, pins
        self.before = inventory(root)
        need(pin(closed_pin) and digest(self.before) == closed_pin)
        need(audit(root, path, funded, **pins)['inventory'] == closed_pin)
        self.used = False

    def original(self):
        raw = read(self.path, 131072)
        need(fingerprint(raw) == self.pins['request_sha'])
        return raw

    def reserve_once(self, run, authority, preview, rebuilt, browser_id, raw):
        need(not self.used and pin(run) and run != self.pins['run'])
        need(all(pin(x) for x in (authority, preview, rebuilt)) and authority != rebuilt)
        need(browser_id == self.pins['browser_id'] and raw == self.original())
        current = inventory(self.root)
        delta = current.copy()
        for key, value in self.before.items():
            need(delta.pop(key, None) == value)
        def take(name):
            data = read(self.root / name, 2048)
            doc = loads(data, max_bytes=2048)
            need(delta.pop(name, None) == fingerprint(data) and data == canonical(doc) + b'\n')
            return doc
        need(take(f'fresh-controller-run-{run}.claim') ==
             dict(role='controller', phase='run', run=run, floor=H3,
                  decision=authority, reference=authority))
        seen = set()
        for label, decision in [('source',preview),('preview',preview),('active',rebuilt)]:
            for seat in SEATS:
                record = take(f'h4-fresh-{label}-{run}-{seat}.claim')
                wire = record['wire']
                need(pin(wire) and wire not in seen and
                     record == dict(run=run, decision=decision, seat=seat, wire=wire))
                seen.add(wire)
        need(not delta and inventory(self.root) == current)
        self.used = True
        claim = journal(self.root, 'controller', run, rebuilt)
        need(claim(run, 'resume', browser_id) is True)
        name = 'fresh-controller-resume-' + digest(dict(floor=H3,nonce=1)) + '.claim'
        mark = dict(role='controller', phase='resume', run=run, decision=rebuilt,
                    floor=H3, reference=browser_id)
        need(inventory(self.root) == {**current,name:fingerprint(canonical(mark)+b'\n')})
        return True


def from_record(root, funded, record):
    from pathlib import Path
    need(set(record) == {'path','closed_pin','pins'})
    return Reservation(root, Path(record['path']), funded, record['closed_pin'], **record['pins'])
