"""Durable local coordination for the Guardian TEST observer.

Only one private coordinator database may serve a TEST scope. This does not
confer distributed exclusivity or alter any signer, vote, roster or payment.
The only automated effect is publication of a verified local checkpoint copy.
"""

from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
import sqlite3

from cryptogenesis import codec, guardian_test, history, ledger, wallet, wallet_storage

POLICY = "sovereign.guardian-test-maintenance.v1"
HEALTH = "sovereign.guardian-test-health.v1"
POLICY_DOMAIN = b"SOVEREIGN/guardian-test-maintenance/v1\0"
HEALTH_DOMAIN = b"SOVEREIGN/guardian-test-health/v1\0"


def _test(chain):
    genesis = chain.genesis
    if (genesis.get("validator_capacity") not in (ledger.COMPONENT_TEST_PROFILE, ledger.COMMITTEE_TEST_PROFILE)
            or genesis.get("native_asset") != {"symbol": "TEST", "decimals": 0}
            or "financial_authority" in genesis or "evolution_registry" in genesis):
        raise ValueError("requires the isolated Guardian TEST profile")


def observe(profile_path, pin, service_profile=None):
    """Collect live enrolled mTLS readback. No observer can become a signer here."""
    from cryptogenesis.research_storage import read_bounded, sha256

    if sha256(read_bounded(Path(profile_path), 64 * 1024)) != pin:
        raise ValueError("live observer differs from its retained pin")
    with closing(guardian_test.LiveObserver(profile_path)) as observer:
        # First establish matching endpoints, then look for a new certified duty.
        observer.refresh()
        result = observer.refresh()
        if sha256(read_bounded(Path(profile_path), 64 * 1024)) != pin:
            raise ValueError("live observer profile changed during observation")
        if service_profile is not None:
            from cryptogenesis import guardian_service
            service, *_ = guardian_service.checked(*service_profile)
            if (service.chain_id, service.identity) != (result["chain_id"], result["role"]):
                raise ValueError("service is for a different Guardian role")
            result["local_service"] = guardian_service.current(service)
        return {**result, "signing_authorized": False}


class Coordinator:
    """A single signed interval with durable reservations and one-way spending."""

    def __init__(self, directory, chain, policy, approvals, witness_policy, *, clock=time):
        _test(chain)
        self.chain = chain
        self.clock = clock
        config = ledger._object(policy, {"schema", "chain_id", "roster", "witness_pin", "expires",
                                          "allowance", "committed", "maximum_actions"}, "Guardian TEST limits")
        state = chain.state
        if (config["schema"] != POLICY or config["chain_id"] != chain.chain_id
                or config["roster"] != codec.digest("guardian-roster", state["validators"])):
            raise ValueError("controller requires exact enrolled TEST roster")
        ledger._integer(config["expires"], 1)
        ledger._integer(config["maximum_actions"], 1, 10000)
        ledger._integer(config["committed"], 0, ledger._integer(config["allowance"]))
        chain._quorum(state, approvals, POLICY_DOMAIN + codec.canonical(config), governance=True)
        keys = history.validate_policy(witness_policy, config["witness_pin"], chain.crypto)
        history.require_dual_family_witnesses(witness_policy)
        history._check_no_role_overlap(state, keys)
        if witness_policy["chain_id"] != chain.chain_id:
            raise ValueError("wrong witness chain")
        self._policy = dict(config)
        self._witness = codec.loads(codec.canonical(witness_policy))
        self._pin = codec.digest("guardian-maintenance-policy", config)
        self._root = wallet_storage.private_directory(Path(directory), "use private Guardian storage")
        self._db = self._root / "guardian-coordination.sqlite3"
        if self._db.is_symlink():
            raise ValueError("private coordinator file required")
        with self._write() as db:
            db.execute("CREATE TABLE IF NOT EXISTS scope (id INTEGER PRIMARY KEY, pin TEXT, latest BLOB)")
            db.execute("CREATE TABLE IF NOT EXISTS actions (id TEXT PRIMARY KEY, seat TEXT, cost INTEGER, "
                       "status TEXT, point BLOB, observation INTEGER)")
            db.execute("CREATE TABLE IF NOT EXISTS applications (role TEXT PRIMARY KEY, commitment TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS events (id TEXT, verdict TEXT, observed INTEGER)")
            db.execute("INSERT OR IGNORE INTO scope VALUES(1, ?, NULL)", (self._pin,))
            if db.execute("SELECT pin FROM scope").fetchone()[0] != self._pin:
                raise ValueError("existing coordinator belongs to another interval")

    @contextmanager
    def _write(self):
        with closing(sqlite3.connect(self._db, timeout=10, isolation_level=None)) as db:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()

    def register(self, public):
        """Record a verified Guardian application once, with no automatic admission."""
        guardian_test.verify_identity(self.chain, public)
        fp = codec.digest("guardian-test-application", {k: v for k, v in public.items() if k != "proof"})
        role = public["role"]
        with self._write() as db:
            prior = db.execute("SELECT commitment FROM applications WHERE role=?", (role,)).fetchone()
            if prior and prior[0] != fp:
                raise ValueError("application changed, obtain a separate review")
            if not prior:
                pin = public["checkpoint"]
                state = self.chain.state
                if (pin["tip"] != self.chain.tip or pin["height"] != self.chain.height
                        or role in state["validators"] or role in state.get("retired_validators", ())
                        or role in state["accounts"] or role in state.get("governors", {})):
                    raise ValueError("stale or unavailable role")
                db.execute("INSERT INTO applications VALUES(?,?)", (role, fp))
        return {"application": fp, "status": "pending", "signing_authorized": False}

    def _check(self, db, bundle, report, now):
        config = self._policy
        pin, prev = db.execute("SELECT pin, latest FROM scope").fetchone()
        if pin != self._pin or now >= config["expires"]:
            raise ValueError("unknown or expired controller interval")
        current = self.chain.state
        roster = current["validators"]
        if config["roster"] != codec.digest("guardian-roster", roster):
            raise ValueError("roster changed, require a reviewed handoff")
        anchor, keys = history.authenticate(self._witness, config["witness_pin"], bundle,
                                             at_unix=now, previous=codec.loads(prev)["anchor"] if prev else None,
                                             minimum_height=1, backend=self.chain.crypto)
        history._check_no_role_overlap(current, keys)
        if (anchor["height"] != self.chain.height or anchor["block_id"] != self.chain.tip
                or anchor["state_root"] != self.chain.state_commitment()):
            raise ValueError("witness does not match the verified local chain")
        ledger._object(report, {"observation", "approvals"}, "health report")
        sample = ledger._object(report["observation"], {"schema", "interval", "anchor", "healthy", "observed"},
                                "health observation")
        observed = ledger._integer(sample["observed"], anchor["issued_at"], now)
        if (sample["schema"] != HEALTH or sample["interval"] != self._pin
                or sample["anchor"] != codec.digest("guardian-anchor", anchor)
                or now - observed > guardian_test.FRESHNESS_SECONDS):
            raise ValueError("stale or unrelated health sample")
        healthy = sample["healthy"]
        if (type(healthy) is not list or any(type(role) is not str or role not in roster for role in healthy)
                or sorted(set(healthy)) != healthy):
            raise ValueError("health requires unique enrolled roles")
        history.verify_approvals(self._witness, report["approvals"], HEALTH_DOMAIN + codec.canonical(sample),
                                 self.chain.crypto)
        if prev:
            last = codec.loads(prev)["sample"]
            if last["observed"] > observed or (last["observed"] == observed and sample != last):
                raise ValueError("stale or conflicting health observation")
        db.execute("UPDATE scope SET latest=?", (codec.canonical({"anchor": anchor, "sample": sample}),))
        return sample

    def _record(self, db, action, verdict, now):
        db.execute("INSERT INTO events VALUES (?,?,?)", (action, verdict, now))
        return {"id": action, "status": verdict, "signing_authorized": False}

    def reserve(self, action, seat, cost, bundle, report):
        """Reserve quorum headroom and a finite accounting allowance in one transaction."""
        ledger._identifier(action)
        ledger._identifier(seat)
        ledger._integer(cost)
        with self._write() as db:
            now = int(self.clock())
            prior = db.execute("SELECT seat,cost,status FROM actions WHERE id=?", (action,)).fetchone()
            if prior:
                if prior[:2] != (seat, cost):
                    raise ValueError("conflicting action identifier")
                return self._record(db, action, prior[2], now)
            try:
                sample = self._check(db, bundle, report, now)
            except (ValueError, TypeError, KeyError):
                return self._record(db, action, "unknown", now)
            held = {row[0] for row in db.execute("SELECT seat FROM actions WHERE status!='completed'")}
            count, used = db.execute("SELECT COUNT(*),COALESCE(SUM(cost),0) FROM actions").fetchone()
            healthy = set(sample["healthy"])
            if seat in held or seat not in healthy or len(healthy - held - {seat}) < self.chain.quorum:
                return self._record(db, action, "deferred_quorum", now)
            if count >= self._policy["maximum_actions"]:
                return self._record(db, action, "escalate", now)
            if self._policy["committed"] + used + cost > self._policy["allowance"]:
                return self._record(db, action, "unfunded", now)
            db.execute("INSERT INTO actions VALUES(?,?,?,?,?,?)",
                       (action, seat, cost, "reserved", codec.canonical(bundle), sample["observed"]))
            return self._record(db, action, "reserved", now)

    def refresh_backup(self, action, bundle, report):
        """Write at most once, then read back on ambiguous outcome. Never touch signer storage."""
        ledger._identifier(action)
        with self._write() as db:
            now = int(self.clock())
            row = db.execute("SELECT seat,status,point,observation FROM actions WHERE id=?", (action,)).fetchone()
            if not row:
                raise ValueError("unknown action")
            seat, status, point, observed = row
            if status == "completed":
                return self._record(db, action, status, now)
            try:
                sample = self._check(db, bundle, report, now)
            except (ValueError, TypeError, KeyError):
                return self._record(db, action, "unknown", now)
            held = {r[0] for r in db.execute("SELECT seat FROM actions WHERE status!='completed'")}
            if seat not in sample["healthy"] or len(set(sample["healthy"]) - held) < self.chain.quorum:
                return self._record(db, action, "deferred_quorum", now)
            target = self._root / ("checkpoint-" + action + ".json")
            if status == "reserved":
                if point != codec.canonical(bundle):
                    return self._record(db, action, "escalate", now)
                db.execute("UPDATE actions SET status='dispatched', observation=? WHERE id=?",
                           (sample["observed"], action))
        if status == "reserved":
            # The reservation and dispatch have committed before the external write.
            # A failed or lost response retains this reservation until reconciliation.
            wallet.write_json(target, codec.loads(point))
            return {"id": action, "status": "dispatched", "signing_authorized": False}
        with self._write() as db:
            now = int(self.clock())
            try:
                sample = self._check(db, bundle, report, now)
                if sample["observed"] <= observed or codec.canonical(wallet.read_json(target)) != point:
                    return self._record(db, action, "awaiting_readback", now)
            except (ValueError, OSError, TypeError, KeyError):
                return self._record(db, action, "awaiting_readback", now)
            db.execute("UPDATE actions SET status='completed' WHERE id=?", (action,))
            return self._record(db, action, "completed", now)

    def checkpoint_tick(self, seat, cost, bundle, report):
        """One scheduled pass. Call again with fresh signed health for independent readback.

        The same exact checkpoint and seat retain their action across coordinator
        restarts. Unresolved older reservations continue to count against quorum.
        """
        ledger._identifier(seat)
        point = codec.digest("guardian-checkpoint-copy", {"seat": seat, "bundle": bundle})
        action = "copy-" + point[:56]
        reservation = self.reserve(action, seat, cost, bundle, report)
        if reservation["status"] in ("reserved", "dispatched"):
            return self.refresh_backup(action, bundle, report)
        return reservation

    def journal(self):
        with self._write() as db:
            return [{"id": i, "status": s, "time": t} for i, s, t in
                    db.execute("SELECT id,verdict,observed FROM events ORDER BY rowid")]


def _fixture(evidence=None):
    """Generate only disposable local TEST keys for the rehearsal."""
    from cryptogenesis import history_renewal, wallet_sdk
    from .one_device import _fixture as test_chain
    from .wallet_journey import SealingFixture

    chain, roles, keys = test_chain()
    request = wallet_sdk.prepare(chain, "transfer", "alice", {"to": "bob", "amount": 1})["request"]
    approved = codec.digest("offline-transaction-request", request)
    fragments = [wallet_sdk._fragment(chain, request, approved, key, "authorize") for key in keys["alice"].values()]
    network = SealingFixture(chain, roles, keys)
    network.include(wallet_sdk.assemble(chain, request, approved, fragments)["envelope"])
    chain = network.ledger
    if evidence is not None:
        (evidence / "seals").mkdir(mode=0o700)
        wallet.write_json(evidence / "genesis.json", chain.genesis)
        wallet.write_json(evidence / "seals" / "00000001.json", network.seals[0])
    witnesses, observer_keys = history_renewal._fixture_policy(chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, chain.crypto)
    now = int(time())
    policy = {"schema": POLICY, "chain_id": chain.chain_id, "roster": codec.digest("guardian-roster", chain.state["validators"]),
              "witness_pin": history.policy_digest(witnesses), "allowance": 100, "committed": 70,
              "maximum_actions": 4, "expires": now + 300}
    approvals = {name: wallet.sign_message(chain.crypto, keys[name], POLICY_DOMAIN + codec.canonical(policy))
                 for name in sorted(chain.state["governors"])[:3]}

    def attest(message):
        return {name: wallet.sign_message(chain.crypto, observer_keys[name], message)
                for name in sorted(observer_keys)[:2]}

    statement = {"schema": history.STATEMENT, "chain_id": chain.chain_id, "policy_digest": policy["witness_pin"],
                 "policy_version": 1, "height": chain.height, "block_id": chain.tip,
                 "state_root": chain.state_commitment(), "issued_at": now, "valid_until": now + 120}
    bundle = {"schema": history.BUNDLE, "statement": statement,
              "approvals": attest(history.checkpoint_message(statement))}

    def report(tick, healthy=roles):
        observation = {"schema": HEALTH, "interval": codec.digest("guardian-maintenance-policy", policy),
                       "anchor": codec.digest("guardian-anchor", history.retained_anchor(statement)),
                       "healthy": sorted(healthy), "observed": tick}
        return {"observation": observation, "approvals": attest(HEALTH_DOMAIN + codec.canonical(observation))}

    return (chain, policy, approvals, witnesses), now, bundle, report


def rehearse(directory):
    from os import name
    # This enrollment path uses the existing POSIX Guardian ceremony and a disposable local CSR.
    join = {"status": "POSIX enrollment unavailable", "signing_authorized": False}
    with TemporaryDirectory() as folder:
        evidence = Path(folder)
        args, start, bundle, report = _fixture(evidence)
        if name == "posix":
            anchor = evidence / "checkpoint.json"
            wallet.write_json(anchor, bundle["statement"])
            request = guardian_test.create_identity(evidence, anchor, "guardian-01", evidence)
            application = wallet.read_json(request)
            registration = Coordinator(directory, *args, clock=lambda: start)
            join = registration.register(application)
            if join != registration.register(application):
                raise ValueError("Guardian enrollment did not converge")

    tick = start
    def supervisor():
        return Coordinator(directory, *args, clock=lambda: tick)
    manager = supervisor()
    sample = report(tick)
    def reserve(name, role, cost):
        return manager.reserve(name, role, cost, bundle, sample)["status"]
    results = {"over_budget": reserve("too-large", "seat-0", 31),
               "first": reserve("first", "seat-0", 20),
               "concurrent": reserve("second", "seat-1", 10)}
    manager.refresh_backup("first", bundle, sample)
    manager = supervisor()
    results["after_restart"] = reserve("first", "seat-0", 20)
    tick += 1
    sample = report(tick)
    results["reconciled"] = manager.refresh_backup("first", bundle, sample)["status"]
    results["second_cost"] = reserve("second", "seat-1", 20)
    results["missing_health"] = manager.reserve("missing", "seat-2", 1, bundle, None)["status"]
    return {"network": "TEST", "profile": "local-checkpoint-maintenance", "height": args[0].height,
            "application": join, "quorum": args[0].quorum, "outcomes": results, "events": manager.journal(),
            "signing_authorized": False, "independent_operators_proven": False}


if __name__ == "__main__":
    with TemporaryDirectory() as root:
        print(codec.canonical(rehearse(root)).decode("ascii"))
