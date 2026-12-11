"""Audit TEST roster continuity, authenticated duties and signed observation cuts.

Run rotating_site_replay with --duty-window for the roster audit. Add
--window-witnesses DIR --window-sha256 PIN for independently captured boundaries.
DIR/observations.json is a separately retained, SHA-256 pinned object with schema
"sovereign.rotating-test-window.v1" and a domains list in allocation order. Each
row has opening, isolated and terminal records, each with observed_at_unix and
bundle_sha256. Signed public bundles are DIR/domain-N/{opening,isolated,terminal}.json.
The policy comes from the corresponding pinned domain in the replay archive.

The witness times must overlap across sites. Even signed cuts cannot date each
individual vote or establish physical concurrency, custody or administration.
"""
from hashlib import sha256

from cryptogenesis import codec, history, validator_registry_governance as registry
from cryptogenesis.ledger import _integer, _object
from cryptogenesis.research_storage import read_bounded

from .validation_transcendence import require
from .validator_certificate_duties import CHECKPOINT_FIELDS


PHASES = ("opening", "isolated", "terminal")


def _pinned(path, expected):
    raw = read_bounded(path, codec.MAX_BYTES)
    require(sha256(raw).hexdigest() == expected, f"{path.name} differs from its independent digest")
    return codec.loads(raw)


def _interval(times):
    # Use the latest observed opening and the earliest signed close. Overlap
    # alone never licenses counting all between-cut votes as concurrent.
    start = max(row["opening"][1] for row in times)
    end = min(row["isolated"][0] for row in times)
    require(start < end, "no positive common signed observation interval")
    require(max(row["isolated"][1] for row in times) <= min(row["terminal"][0] for row in times),
            "a terminal predates completion of the isolated observations")
    return {"common_from_unix": start, "common_until_unix": end}


def boundaries(root, cuts, directory, pin, at_unix, backend):
    plan = _object(_pinned(directory / "observations.json", pin), {"schema", "domains"}, "site window observations")
    rows = plan["domains"]
    require(plan["schema"] == "sovereign.rotating-test-window.v1"
            and type(rows) is list and len(rows) == len(cuts) >= 2, "missing signed domain observations")
    times = []
    for slot, (row, cut) in enumerate(zip(rows, cuts, strict=True)):
        _object(row, set(PHASES), "domain observation phases")
        name = f"domain-{slot}"
        policy = _pinned(root / name / "recovery-witness-policy.json", cut["witness_policy_sha256"])
        policy_pin = history.policy_digest(policy)
        prior = None
        times.append({})
        for phase in PHASES:
            record = _object(row[phase], {"observed_at_unix", "bundle_sha256"}, "witness observation")
            instant = _integer(record["observed_at_unix"], 0, at_unix, "retained observation time")
            bundle = _pinned(directory / name / f"{phase}.json", record["bundle_sha256"])
            anchor, _ = history.authenticate(policy, policy_pin, bundle, at_unix=instant, previous=prior,
                                             backend=backend)
            history.require_dual_family_witnesses(policy)
            require({field: anchor[field] for field in CHECKPOINT_FIELDS} == cut[phase],
                    f"{name} signed {phase} differs from its retained cut")
            prior = anchor
            times[-1][phase] = anchor["issued_at"], instant
    return {**_interval(times), "observations_sha256": pin, "signed_cuts": len(times) * len(PHASES)}


class DutyWindow:
    """Index verified parent assignments by (chain, permanent role) across rotations."""

    def __init__(self):
        self.owners = {}
        self.opening = set()
        self.closing = set()
        self.assigned = set()
        self.performed = set()
        self.included = set()
        self.scheduled = self.verified = self.certified = 0
        self.transcripts = {}
        self.pending = set()

    def _remember(self, chain_id, role, row):
        identity = (chain_id, role)
        # Re-keys preserve the same role. Refuse any signer overlap across
        # distinct roles even when only one signature family was recycled.
        for key in row["key_fingerprints"]:
            require(self.owners.setdefault(key, identity) == identity,
                    "a TEST signing credential is shared across validator identities")
        return identity

    def cut(self, phase, chains):
        if phase == "terminal":
            return
        members = self.opening if phase == "opening" else self.closing
        for chain in chains:
            for role, row in chain._state[registry.FIELD].items():
                if not row["exited"]:
                    members.add(self._remember(chain.chain_id, role, row))

    def schedule(self, parent):
        self.pending.clear()
        for role in parent._state["validators"]:
            row = parent._state[registry.FIELD][role]
            require(not row["exited"], "retired validator assigned a duty")
            self.assigned.add(self._remember(parent.chain_id, role, row))
            self.pending.add((parent.chain_id, parent.height + 1, role))
            self.scheduled += 1

    def duty(self, proof):
        # Called once per authenticated parent role per block, across phases.
        identity = (proof["chain_id"], proof["validator"])
        position = (proof["chain_id"], proof["height"], proof["validator"])
        require(position in self.pending, "duplicate duty or missing parent assignment")
        self.pending.remove(position)
        self.performed.add(identity)
        self.verified += 1
        if "application_certificate" in proof["proof_sha256"]:
            self.included.add(identity)
            self.certified += 1
        chain = proof["chain_id"]
        if chain not in self.transcripts:
            self.transcripts[chain] = sha256(b"sovereign.rotating-window-duties.v1\x00")
        self.transcripts[chain].update(codec.canonical(proof) + b"\n")

    def report(self):
        # Registry exits are permanent. A later join and a departure during
        # isolation therefore cannot both be credited toward the same cohort.
        retained = self.opening & self.closing
        return {"eligible_at_open": len(self.opening), "eligible_at_close": len(self.closing),
                "eligible_throughout": len(retained), "assigned": len(self.assigned),
                "performed": len(self.performed), "certificate_included": len(self.included),
                "performers_eligible_throughout": len(self.performed & retained),
                "unassigned_eligible_throughout": len(retained - self.assigned),
                "scheduled_role_blocks": self.scheduled, "verified_role_blocks": self.verified,
                "certificate_role_blocks": self.certified,
                "transcript_sha256_by_chain": {key: digest.hexdigest() for key, digest in self.transcripts.items()},
                "common_window_active_count": None, "live_concurrency_verified": False,
                "independent_acceptance_verified": False}
