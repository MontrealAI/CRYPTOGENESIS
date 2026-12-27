"""Disposable LIGHT integration and process loss tests. No operational inputs."""
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent/"browser_visitor_service"/"renewal_review")]
import lab_ledger as f  # checks the independent runtime inventory before importing port
import light_continuity as q


def digest(text):
    return sha256(text.encode()).hexdigest()


class Fixture:
    def __init__(self):
        self.lab = f.Lab()
        self.identities = {seat: digest("disposable-"+seat) for seat in q._SEATS}
        self.now = int(time.time())
        self.stop = self.now + 3600

    def advance(self):
        lab = self.lab
        if lab.head.height == 5:
            self.visitor = f.fresh()
            body = lab._registration(f.port.policy(self.visitor), 25)
            proof = f.wallet.sign_message(f.c, self.visitor, f.ledger.proof_message(body))
            lab.grant(dict(body=body, proof=proof))
        elif lab.head.height == 6:
            body = lab.head.transaction("transfer", lab.visitor, dict(to=lab.recipient, amount=7))
            lab.pay(f.wire(f.signed(self.visitor, body)))
        else:
            # A second disposable wallet permits a real certified H8.
            other = f.fresh()
            body = lab._registration(f.port.policy(other), 25)
            proof = f.wallet.sign_message(f.c, other, f.ledger.proof_message(body))
            lab._include(f.signed(lab._sponsor, body, proof))
        self.now = int(time.time())

    def report(self, checkpoint):
        head = self.lab.head
        common = dict(height=head.height, tip=head.tip, state=head.state_commitment())
        rows = {seat: dict(seat=seat, runtime=q._RUNTIME, identity=ident,
                           profile=f.port.digest(self.lab._profile), pending=[], **common)
                for seat, ident in self.identities.items()}
        return dict(run=digest("run-"+str(self.now)), stop=self.now+300,
                    checkpoint=f.port.digest(checkpoint), rows=rows, **common)

    @contextmanager
    def review(self):
        # Only the disposable chain commitments change. No altered verifier.
        lab = self.lab
        h5 = lab._checkpoints[4]["statement"]
        bindings = tuple(map(f.port.digest, (lab.chain, lab._profile["pin"], h5["block_id"],
                         h5["state_root"], lab.head.state["accounts"]["sponsor"]["policy"])))
        base = dict(observed_at=self.now, report=self.report(lab._checkpoints[-1]))
        payload = lab.payload()
        scope = q.scope_pin(payload, self.identities, self.stop, base)
        with patch.object(q, "_LIGHT", bindings):
            yield dict(payload=payload, identities=self.identities, stop=self.stop, base=base,
                       scope=scope, guard=lambda: self.now)

    def next(self):
        self.now += 1
        # The fixture clock is deterministic. Native signatures and proofs are real.
        with patch.object(f.time, "time", return_value=self.now):
            cp = self.lab._checkpoint()
        return dict(observed_at=self.now, report=self.report(cp), checkpoint=cp,
                    receipt=self.lab._settlements(cp)[0])


def append(folder, args, prior, event):
    expected = q.event_pin(args["scope"], prior, event)
    return q.append_locked(folder, previous=prior, observation=event, expected=expected, **args)


def recover(folder, args, expected, **kw):
    return q.recover_locked(folder, expected=expected, **args, **kw)


def snapshot(folder):
    return {p.name: p.read_bytes() for p in folder.iterdir()}


class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fx = Fixture()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def test_renewals(self):
        case = Fixture()
        for height in (5, 6, 7, 8):
            if height > 5:
                case.advance()
            root = self.root/str(height)
            root.mkdir(mode=0o700)
            with case.review() as args:
                data = deepcopy(args["payload"])
                initial, info = recover(root, args, args["scope"])
                self.assertEqual(initial, data)
                self.assertEqual(info["renewals"], 0)
                digests = [info["digest"]]
                tx = info["txid"]
                for i in (1, 2):
                    event = case.next()
                    before = info["head"]
                    renewed, info = append(root, args, before, event)
                    self.assertEqual(info["renewals"], i)
                    self.assertEqual((info["txid"], info["prior_digest"]), (tx, digests[-1]))
                    digests.append(info["digest"])
                    self.assertEqual(renewed["seals"], data["seals"])
                    for name in ("receipts", "checkpoints"):
                        self.assertEqual(renewed[name][:-1], data[name][:-1])
                    replay = f.port.Reader(f.port.decode_parts(renewed),
                                           dict(case.lab.reader_pins(), head=info["checkpoint"]))
                    self.assertEqual(replay.rows[-1]["settlements"], [info["digest"]])
                    self.assertEqual(replay.current.state_commitment(), case.lab.head.state_commitment())
                    self.assertEqual(len(snapshot(root)), i)
                seen = []
                def read(payload, meta):
                    seen.append(meta["digest"])
                    payload.clear()  # must not alter the retained record
                self.assertEqual(recover(root, args, info["head"], observe=read), (renewed, info))
                self.assertEqual(seen, digests)
                self.assertEqual(len(set(seen)), 3)
                self.assertEqual(args["payload"], data)
                self.assertIs(info["live"], False)
                self.assertIs(info["signing"], False)
                self.assertEqual(append(root, args, before, event), (renewed, info))
                self.assertRaises(ValueError, recover, root, args, before)

    def test_invalid(self):
        with self.fx.review() as args:
            event = self.fx.next()
            scope = args["scope"]
            refused = []
            for field, value in (("run", args["base"]["report"]["run"]),
                                 ("stop", args["base"]["report"]["stop"])):
                bad = deepcopy(event)
                bad["report"][field] = value
                refused.append(bad)
            for key, bad in (("tip", "other"), ("height", 6), ("state", "changed"),
                             ("checkpoint", "different"), ("stop", args["stop"]+1)):
                item = deepcopy(event)
                item["report"][key] = bad
                refused.append(item)
            for key, bad in (("pending", ["tx"]), ("identity", digest("other")),
                             ("runtime", digest("other")), ("profile", digest("other"))):
                item = deepcopy(event)
                item["report"]["rows"]["seat-a"][key] = bad
                refused.append(item)
            item = deepcopy(event)
            del item["report"]["rows"]["seat-b"]
            refused.append(item)
            item = deepcopy(event)
            item["receipt"]["certificate"].popitem()
            refused.append(item)
            item = deepcopy(event)
            item["receipt"]["packet"]["id"] = digest("other")
            refused.append(item)
            item = deepcopy(event)
            item["checkpoint"]["approvals"].popitem()
            item["report"] = self.fx.report(item["checkpoint"])
            refused.append(item)
            item = deepcopy(event)
            item["checkpoint"]["statement"]["valid_until"] += 1
            item["report"] = self.fx.report(item["checkpoint"])
            refused.append(item)
            for i, bad in enumerate(refused):
                with self.subTest(i=i):
                    self.assertRaises(ValueError, append, self.root, args, scope, bad)
                    self.assertEqual(snapshot(self.root), {})
            self.assertRaises(ValueError, append, self.root, dict(args, stop=args["stop"]+1), scope, event)
            self.assertRaises(ValueError, append, self.root, dict(args, guard=lambda:args["stop"]), scope, event)
            self.assertRaises(ValueError, append, self.root,
                              dict(args, guard=lambda:self.fx.lab._checkpoints[-1]["statement"]["valid_until"]),
                              scope, event)
            corrupt = deepcopy(args["payload"])
            corrupt["seals"][-1] = corrupt["seals"][-2]
            self.assertRaises(ValueError, append, self.root, dict(args, payload=corrupt), scope, event)
            self.assertEqual(snapshot(self.root), {})

    def test_interrupted_or_conflicting_observations(self):
        case = self.fx
        with case.review() as args:
            scope = args["scope"]
            event = case.next()
            expiry = args["base"]["report"]["stop"]
            # Neither the absolute STOP nor the longer checkpoint expiry
            # can authorize a new append after the previously covered lease.
            expired = dict(args, guard=lambda: expiry)
            self.assertRaises(ValueError, append, self.root, expired, scope, event)
            self.assertRaises(ValueError, recover, self.root, expired, scope)
            gap = dict(event, observed_at=expiry)
            self.assertRaises(ValueError, append, self.root, expired, scope, gap)
            self.assertEqual(snapshot(self.root), {})
            # Stop immediately before the first write, retain the unique
            # bound filename and forbid all competing replacements.
            def closed():
                return args["stop"] if any(self.root.iterdir()) else case.now
            self.assertRaises(ValueError, append, self.root, dict(args, guard=closed), scope, event)
            self.assertEqual(list(snapshot(self.root).values()), [b""])
            self.assertRaises(ValueError, append, self.root, args, scope, case.next())
            _, result = append(self.root, args, scope, event)
            self.assertEqual(result["lease"], event["report"]["stop"])
            self.assertRaises(ValueError, recover, self.root,
                              dict(args, guard=lambda: result["lease"]), result["head"])

    def test_altered_or_missing_files(self):
        with self.fx.review() as args:
            scope = args["scope"]
            event = self.fx.next()
            _, result = append(self.root, args, scope, event)
            path, = self.root.iterdir()
            raw = path.read_bytes()
            path.write_bytes(b"!" + raw[1:])
            self.assertRaises(ValueError, recover, self.root, args, result["head"])
            self.assertRaises(ValueError, append, self.root, args, scope, event)
            self.assertEqual(path.read_bytes(), b"!" + raw[1:])
            path.unlink()
            self.assertRaises(ValueError, recover, self.root, args, result["head"])
            path.symlink_to("missing")
            self.assertRaises(ValueError, recover, self.root, args, result["head"])
            self.assertTrue(path.is_symlink())

    def test_unit_commitment(self):
        # A commitment to a sequence must cover every part in original order.
        with self.fx.review() as args:
            source = args["payload"]
            for field in ("receipts", "checkpoints", "seals"):
                other = dict(source, **{field:list(reversed(source[field]))})
                self.assertNotEqual(q.scope_pin(other, args["identities"], args["stop"], args["base"]),
                                    args["scope"])
            self.assertNotEqual(q.event_pin(args["scope"], args["scope"], args["base"]),
                                q.event_pin(args["scope"], digest("other"), args["base"]))

    def test_interrupted_commit(self):
        with self.fx.review() as args:
            scope = args["scope"]
            event = self.fx.next()
            other = self.fx.next()
            end = q.event_pin(scope, scope, event)
            for stage in ("partial", "synced"):
                root = self.root/stage
                root.mkdir(mode=0o700)
                pid = os.fork()
                if pid == 0:
                    original = os.write
                    def killed(fd, data):
                        original(fd, data[:123])
                        os._exit(74)
                    def after(*args):
                        os._exit(74)
                    try:
                        if stage == "partial":
                            q.os.write = killed
                        else:
                            q._Review.result = after
                        append(root, args, scope, event)
                    finally:
                        os._exit(1)
                self.assertEqual(os.waitpid(pid, 0)[1], 74 << 8)
                raw = snapshot(root)
                self.assertEqual(len(raw), 1)
                if stage == "partial":
                    self.assertEqual(len(next(iter(raw.values()))), 123)
                    self.assertRaises(ValueError, recover, root, args, end)
                else:
                    self.assertEqual(recover(root, args, end)[1]["renewals"], 1)
                self.assertRaises(ValueError, append, root, args, scope, other)
                self.assertEqual(snapshot(root), raw)
                result = append(root, args, scope, event)
                self.assertEqual(result, recover(root, args, end))
                self.assertEqual(len(snapshot(root)), 1)


if __name__ == "__main__":
    os.umask(0o077)
    unittest.main(verbosity=2)
