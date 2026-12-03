"""Durable evidence and unsigned proposal orchestration over certified native Jobs."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sqlite3

from cryptogenesis import extensions
from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.ledger import LedgerError, _identifier, _object
from cryptogenesis.wallet import write_json, _read_regular
from cryptogenesis.wallet_storage import private_directory

from . import ordinary_job_archive
from . import native, native_frontier, native_jobs, native_sdk, proof_bundle


class Workbench:
    """A local agent or paired companion may prepare. Only native principals may sign."""

    def __init__(self, directory, chain_id):
        root = private_directory(directory, "the workbench requires private local storage")
        self.objects = root / "objects"
        path = root / "workbench.sqlite3"
        if path.is_symlink():
            raise LedgerError("workbench database cannot be a symbolic link")
        self.chain_id = native.commitment(chain_id)
        self.db = sqlite3.connect(path)
        try:
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS binding (slot INTEGER PRIMARY KEY, chain TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS cases (job TEXT PRIMARY KEY, plan BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS heads (slot INTEGER PRIMARY KEY, height INTEGER NOT NULL, tip TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS capacities (
                    id TEXT PRIMARY KEY, job TEXT NOT NULL UNIQUE, evidence BLOB NOT NULL, revoked BLOB
                );
            """)
            with self.db:
                self.db.execute("INSERT OR IGNORE INTO binding VALUES (1, ?)", (self.chain_id,))
                if self.db.execute("SELECT chain FROM binding WHERE slot=1").fetchone()[0] != self.chain_id:
                    raise LedgerError("workbench belongs to another native chain")
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.db.close()

    def _observe(self, ledger):
        if ledger.chain_id != self.chain_id or ledger.compute_config() is None:
            raise LedgerError("workbench requires its verified native Compute chain")
        saved = self.db.execute("SELECT height, tip FROM heads WHERE slot=1").fetchone()
        if saved and (ledger.height < saved[0] or ledger.height == saved[0] and ledger.tip != saved[1]):
            raise LedgerError("workbench refuses an older or conflicting certified head")
        self.db.execute("INSERT OR REPLACE INTO heads VALUES (1, ?, ?)", (ledger.height, ledger.tip))

    def enroll(self, ledger, registry, registry_pin, signed, artifact, **mission):
        plan = native_frontier.prepare_job(ledger, registry, registry_pin, signed, artifact, **mission)
        request = plan["proposal"]
        slot = request["payload"]["input"]["job"]
        # Keep immutable terms and participant roles. Recompute fees and validity from verified state.
        stored = {"terms": plan["terms"], "sponsor": request["actor"], "commission": request["payload"]["input"]}
        self._store_missions(ledger, [(slot, stored)])
        return plan

    def _store_missions(self, ledger, missions):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._observe(ledger)
            for slot, stored in missions:
                content = canonical(stored)
                previous = self.db.execute("SELECT plan FROM cases WHERE job=?", (slot,)).fetchone()
                if previous is None:
                    self.db.execute("INSERT INTO cases VALUES (?,?)", (slot, content))
                elif previous[0] != content:
                    raise LedgerError("a different mission already occupies this native Job ID")

    def enroll_milestones(self, ledger, registry, registry_pin, signed, artifact, *, now, sponsor, milestones):
        """Freeze one protected opportunity, one sponsor and exact per-milestone Jobs dockets."""
        steps, cases = [], []
        native_jobs.bundle_steps({"steps": milestones})
        for mission in milestones:
            _object(mission, {"worker", "reviewer", "arbiter", "job", "amount", "expires", "docket_pins"},
                    "workbench milestone")
            plan = native_frontier.prepare_job(ledger, registry, registry_pin, signed, artifact,
                                               now=now, sponsor=sponsor, **mission)
            commission = plan["proposal"]["payload"]["input"]
            steps.append(commission)
            cases.append({"terms": plan["terms"], "sponsor": sponsor, "commission": commission})
        result = self._prepare(ledger, sponsor, native_jobs.BUNDLE_ACTION, {"steps": steps})
        plan_id = native_jobs.plan(sponsor, steps)
        enrolled = []
        for index, case in enumerate(cases):
            case["bundle"] = {"steps": steps}
            case["milestone"] = {"plan": plan_id, "position": index, "previous": steps[index - 1]["job"] if index else None}
            enrolled.append((case["commission"]["job"], case))
        self._store_missions(ledger, enrolled)
        return result

    def _job(self, ledger, identity):
        identity = _identifier(identity, "workflow Job")
        record = self.db.execute("SELECT plan FROM cases WHERE job=?", (identity,)).fetchone()
        if record is None:
            raise LedgerError("unknown workflow case")
        stored = loads(record[0])
        native_record = ordinary_job_archive.lookup(ledger.state["compute"], identity)
        if native_record and (native_record["spec"] != stored["commission"]["spec"]
                              or native_record["sponsor"] != stored["sponsor"]
                              or native_record.get("milestone") != stored.get("milestone")
                              or any(native_record[key] != stored["commission"][key]
                                     for key in ("worker", "reviewer", "arbiter", "expires", "amount"))):
            raise LedgerError("certified Job differs from the enrolled workflow terms")
        return stored, native_record

    @staticmethod
    def _prepare(ledger, actor, action, values):
        suggested = native_sdk.proposal(ledger, actor, action, values)
        body = ledger.transaction("compute", actor, suggested["payload"], valid_for=1)
        result = native_sdk.simulate(ledger, body)
        if result["execution"]["status"] != "committed":
            raise LedgerError("the verified head declines this action")
        return {"proposal": suggested, "simulation": result, "authority": "unsigned-only"}

    def next(self, ledger, identity, actor, *, docket=None, decision=None):
        """Return one role-specific unsigned action bounded by the certified phase."""
        _identifier(actor, "workflow principal")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._observe(ledger)
            stored, job = self._job(ledger, identity)
            if job is None:
                if actor != stored["sponsor"]:
                    raise LedgerError("only the named sponsor can commission the enrolled Job")
                if "bundle" in stored:
                    return self._prepare(ledger, actor, native_jobs.BUNDLE_ACTION, stored["bundle"])
                return self._prepare(ledger, actor, "job_commission", stored["commission"])

            phase = job["status"]
            current = {"job": identity, "spec": job["spec"], "evidence": job["evidence"]}
            if decision is not None:
                _object(decision, {"action", "commitment", "approve"}, "explicit workflow decision")
                action = decision["action"]
                if action == "review":
                    if type(decision["approve"]) is not bool:
                        raise LedgerError("review requires an explicit decision")
                    if decision["approve"]:
                        self._check_docket(ledger, identity, stored, job, docket)
                    return self._prepare(ledger, actor, "job_review", {**current,
                        "verdict": native.commitment(decision["commitment"]), "approve": decision["approve"]})
                if decision["approve"] is not None:
                    raise LedgerError("only review accepts an approval flag")
                if action == "dispute":
                    details = {"job": identity, "challenge": native.commitment(decision["commitment"])}
                    return self._prepare(ledger, actor, "job_dispute", details)
                if decision["commitment"] is None and action in ("cancel", "refund"):
                    return self._prepare(ledger, actor, "job_" + action, {"job": identity})
                raise LedgerError("unknown workflow decision")

            if phase == "open" and actor == job["worker"] and docket is not None:
                result = native_frontier.prepare_submission(ledger, identity, stored["terms"], docket,
                                                             stored["terms"]["docket"])
                return self._prepare(ledger, actor, "job_submit", result["proposal"]["payload"]["input"])
            if phase == "approved" and actor == job["sponsor"]:
                self._check_docket(ledger, identity, stored, job, docket)
                return self._prepare(ledger, actor, "job_accept", {**current, "verdict": job["verdict"]})
            if phase == "accepted" and actor in (job["sponsor"], job["worker"]):
                return self._prepare(ledger, actor, "job_settle", {"job": identity})
            return {"phase": phase, "tip": ledger.tip, "authority": "none"}

    @staticmethod
    def _check_docket(ledger, identity, stored, job, docket):
        if docket is None:
            raise LedgerError("a preserved docket is required for this proposal")
        observed = native_frontier.verify_docket(ledger, identity, stored["terms"], docket, stored["terms"]["docket"])
        if observed["commitment"] != job["evidence"]:
            raise LedgerError("the docket does not reproduce the certified evidence")

    def retain(self, ledger, identity, docket, *, dependencies=()):
        """Persist an evidence-only capability outside consensus after exact settlement."""
        dependencies = list(dependencies)
        if any(type(item) is not str for item in dependencies) or len(set(dependencies)) != len(dependencies):
            raise LedgerError("capability dependencies must be unique references")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._observe(ledger)
            stored, job = self._job(ledger, identity)
            if job is None or job["status"] != "settled":
                raise LedgerError("this workflow has no certified settlement")
            self._check_docket(ledger, identity, stored, job, docket)
            existing = self.db.execute("SELECT evidence FROM capacities WHERE job=?", (identity,)).fetchone()
            if existing:
                verified = loads(existing[0])
                if verified["references"] != sorted(dependencies):
                    raise LedgerError("retained capability dependencies are immutable")
                return verified
            for dependency in dependencies:
                if not self.eligible(dependency):
                    raise LedgerError("a dependency is absent or invalidated")
            source = native_frontier.retain(ledger, identity, stored["terms"], docket, stored["terms"]["docket"])
            evidence = {**source, "references": sorted(dependencies), "licence": "unassessed"}
            identity_key = digest("sovereign-retained-capability-v1", [source["id"], evidence["references"]])
            evidence["id"] = identity_key
            self.db.execute("INSERT INTO capacities VALUES (?,?,?,NULL)", (identity_key, identity, canonical(evidence)))
        return deepcopy(evidence)

    def retain_artifact(self, ledger, job, terms, artifact):
        """Retain an available artifact whose rights and inputs were frozen by the sponsor."""
        _object(terms, {"schema", "use", "licence", "references", "inputs"}, "capability terms")
        if terms["schema"] != "sovereign.artifact-retention-terms.v1" or terms["licence"] != "authorized-local-replay-v1":
            raise LedgerError("the artifact requires explicit bounded reuse terms")
        _identifier(terms["use"], "capability use")
        references, inputs = terms["references"], terms["inputs"]
        if type(references) is not list or type(inputs) is not list or not inputs:
            raise LedgerError("capability requires provenance and explicit dependencies")
        if sorted({_identifier(item, "prerequisite Job") for item in references}) != references:
            raise LedgerError("capability dependencies must be unique and ordered")
        for item in inputs:
            native.commitment(item)
        content = _read_regular(Path(artifact))
        artifact_id = digest("sovereign-retained-artifact-v1", content)
        wanted = [["jobs", job]]
        root = ledger.state_commitment()
        proof = proof_bundle.create(ledger, wanted)
        record = proof_bundle.verify(proof, root, wanted)[0]["value"]
        if (record["status"] != "settled" or record["spec"] != digest("sovereign-capability-terms-v1", terms)
                or record["evidence"] != artifact_id):
            raise LedgerError("the artifact and reuse terms do not match the certified settlement")
        object_dir = private_directory(self.objects, "capability objects require private storage")
        path = object_dir / (artifact_id.split(":")[0] + ".json")
        node = {"schema": "sovereign.artifact-capability.v1", "job": job, "evidence": artifact_id, "chain_id": ledger.chain_id,
                "terms": terms, "state_root": root, "tip": ledger.tip, "authority": "evidence-only"}
        identity = digest("sovereign-artifact-capability-v1", node)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._observe(ledger)
            links = []
            for dependency in references:
                row = self.db.execute("SELECT id FROM capacities WHERE job=?", (dependency,)).fetchone()
                if row is None or not self.eligible(row[0]):
                    raise LedgerError("a prerequisite artifact is unavailable or invalidated")
                links.append(row[0])
            value = {"node": node, "id": identity, "references": sorted(links), "licence": terms["licence"], "proof": proof}
            old = self.db.execute("SELECT evidence FROM capacities WHERE job=?", (job,)).fetchone()
            if old is not None:
                earlier = loads(old[0])
                if earlier["node"].get("evidence") != artifact_id or earlier["node"].get("terms") != terms:
                    raise LedgerError("the settled Job already has a different retained capability")
                if _read_regular(path, private=True) != content:
                    raise LedgerError("the retained artifact is unavailable or modified")
                return earlier
            if path.exists():
                if _read_regular(path, private=True) != content:
                    raise LedgerError("content-addressed artifact has a conflicting copy")
            else:
                write_json(path, content)
            self.db.execute("INSERT INTO capacities VALUES (?,?,?,NULL)", (identity, job, canonical(value)))
        return deepcopy(value)

    def _artifact(self, entry):
        pin = entry["node"]["evidence"]
        content = _read_regular(self.objects / (pin.split(":")[0] + ".json"), private=True)
        if digest("sovereign-retained-artifact-v1", content) != pin:
            raise LedgerError("content-addressed capability is unavailable or modified")
        return content

    def open_artifact(self, reference):
        if not self.eligible(reference):
            raise LedgerError("capability is unavailable or invalidated")
        row = self.db.execute("SELECT evidence FROM capacities WHERE id=?", (reference,)).fetchone()
        entry = loads(row[0])
        if entry["node"]["schema"] != "sovereign.artifact-capability.v1":
            raise LedgerError("capability does not include a locally retained artifact")
        return self._artifact(entry)

    def discover(self, use):
        use = _identifier(use, "successor use")
        matches = []
        for identity, evidence in self.db.execute("SELECT id,evidence FROM capacities WHERE revoked IS NULL ORDER BY id"):
            entry = loads(evidence)
            if entry["node"].get("terms", {}).get("use") == use and self.eligible(identity):
                matches.append({"id": identity, "job": entry["node"]["job"], "licence": entry["licence"]})
        return matches

    def eligible(self, reference):
        """Check recorded evidence validity and its dependencies without traversing untrusted recursion."""
        pending, seen = [native.commitment(reference)], set()
        while pending:
            current = pending.pop()
            if current in seen:
                continue
            seen.add(current)
            stored = self.db.execute("SELECT evidence,revoked FROM capacities WHERE id=?", (current,)).fetchone()
            if stored is None or stored[1] is not None:
                return False
            record = loads(stored[0])
            if record["node"]["schema"] == "sovereign.artifact-capability.v1":
                try:
                    self._artifact(record)
                except (OSError, ValueError):
                    return False
            pending.extend(record["references"])
        return True

    def invalidate(self, ledger, registry, pin, signed, artifact, *, now):
        """Apply a scoped, externally signed invalidation without granting token authority."""
        receipt = extensions.verify(ledger, registry, pin, signed, at_unix=now)
        if (receipt["principal"], receipt["capability"]) != ("living-capability-graph", "capability-receipt"):
            raise LedgerError("the capability graph lane must authorize invalidation")
        signed_content = signed["body"]["artifact"]
        if signed_content["format"] != "application/json" or signed_content["size"] > 4096:
            raise LedgerError("invalid capability invalidation artifact")
        with Path(artifact).open("rb") as source:
            raw = source.read(signed_content["size"] + 1)
        if len(raw) != signed_content["size"] or sha256(raw).hexdigest() != signed_content["sha256"]:
            raise LedgerError("capability invalidation differs from its signed content")
        parsed = _object(loads(raw), {"schema", "reference", "reason"}, "capability invalidation")
        if parsed["schema"] != "sovereign.capability-invalidation.v1":
            raise LedgerError("unknown capability invalidation format")
        content = canonical({"receipt": receipt["id"], "reason": native.commitment(parsed["reason"])})
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._observe(ledger)
            row = self.db.execute("SELECT revoked FROM capacities WHERE id=?", (native.commitment(parsed["reference"]),)).fetchone()
            if row is None or row[0] not in (None, content):
                raise LedgerError("capability is absent or already invalidated by another statement")
            self.db.execute("UPDATE capacities SET revoked=? WHERE id=?", (content, parsed["reference"]))
        return receipt["id"]
