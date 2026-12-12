"""Verify independently supplied public TEST pilot records. Never start or enroll a signer.

  python -m qualification.rotating_pilot preflight INTAKE --intake-sha256 PIN
  python -m qualification.rotating_pilot verify INTAKE --intake-sha256 PIN
      ARCHIVE EVIDENCE --evidence-sha256 PIN

Use independent protected-channel pins. INTAKE/intake.json fixes the campaign,
source, tree, site representatives, custody commitments, witness administrators
and TEST roster assignments. Each domain-N holds roster.json and policy.json.
EVIDENCE/evidence.json binds cuts.json, observations.json, signed boundary
bundles (rotating_window), outage heights, backup and witnessed recovery.
EVIDENCE/restored contains only the affected domain's restored public genesis
and component seals through its signed opening cut.

Both directories require detached approvals.json with sites (dual-family public
representative signatures keyed by site) and witnesses (one checkpoint quorum
approval map per allocation slot), over approval_message() for that stage.
The protected channel establishes real site ownership and enrollment. Signatures
bind those attestations. They cannot independently prove who controls hardware.
"""
from argparse import ArgumentParser, RawDescriptionHelpFormatter
from hashlib import sha256
from pathlib import Path
import re
from time import time

from cryptogenesis import codec, history, validator_registry_governance as registry, wallet
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS, SOV_DYNAMIC_ROSTER_OPERATION, _identifier, _integer, _object
from cryptogenesis.research_storage import HEX

from . import rotating_site_replay as replay, rotating_window, validator_certificate_duties as duties
from .unified_network import StandardCrypto
from .validation_transcendence import require


INTAKE = "sovereign.rotating-test-pilot-intake.v1"
EVIDENCE = "sovereign.rotating-test-pilot-evidence.v1"
SCOPE = {"network": "TEST", "production_authorized": False, "scale_authorized": False,
         "live_concurrency_verified": False, "physical_independence_verified": False}


def _pin(value):
    require(type(value) is str and HEX.fullmatch(value) and value != "0" * 64, "missing public receipt digest")
    return value


def _pinned(path, pin):
    return rotating_window._pinned(path, _pin(pin))


def approval_message(stage, intake_sha256, evidence_sha256=None):
    require(stage in (INTAKE, EVIDENCE) and (stage == INTAKE) == (evidence_sha256 is None),
            "mismatched TEST pilot approval stage")
    return b"sovereign/rotating-test-pilot/v1\x00" + codec.canonical({
        "stage": stage, "intake_sha256": _pin(intake_sha256),
        "evidence_sha256": None if stage == INTAKE else _pin(evidence_sha256)})


def _approvals(directory, sites, policies, message, backend):
    approvals = _object(wallet.read_json(directory / "approvals.json"), {"sites", "witnesses"}, "pilot approvals")
    signed = _object(approvals["sites"], set(sites), "site approvals")
    for name, site in sites.items():
        pair = _object(signed[name], set(PQ_ONLY_ALGORITHMS), "site signature bundle")
        for family, key in site["public_keys"].items():
            require(backend.verify(family, key, pair[family], message), "invalid site acceptance signature")
    attestations = approvals["witnesses"]
    require(type(attestations) is list and len(attestations) == len(policies), "missing witness approval")
    for policy, signatures in zip(policies, attestations, strict=True):
        history.verify_approvals(policy, signatures, message, backend)


def _scope(plan, now, backend):
    _object(plan, {"schema", "campaign", "source", "tree", "accepted_at", "valid_until", "sites",
                   "witness_administrator", "witness_group", "outage_site", "domains"}, "pilot intake")
    require(plan["schema"] == INTAKE, "only rotating TEST pilot intake is accepted")
    _identifier(plan["campaign"], "pilot campaign")
    for field in ("source", "tree"):
        value = plan[field]
        require(type(value) is str and re.fullmatch("[0-9a-f]{40}", value) and value != "0" * 40,
                f"invalid pilot {field}")
    _integer(plan["accepted_at"], 1, now, "intake acceptance time")
    _integer(plan["valid_until"], now + 1, label="intake expiry")
    sites = _object(plan["sites"], label="accepted sites")
    admins, groups, keys, receipts = set(), set(), set(), set()
    for site, row in sites.items():
        _identifier(site, "site")
        _object(row, {"administrator", "operator_group", "public_keys", "exclusive_custody_sha256",
                      "enrollment_sha256"}, "site admission")
        admins.add(_identifier(row["administrator"], "site administrator"))
        groups.add(_identifier(row["operator_group"], "site operator group"))
        for name in ("exclusive_custody_sha256", "enrollment_sha256"):
            require(_pin(row[name]) not in receipts, "a site reused an enrollment or custody receipt")
            receipts.add(row[name])
        pair = _object(row["public_keys"], set(PQ_ONLY_ALGORITHMS), "site representative public keys")
        for family, key in pair.items():
            require(backend.validate_public_key(family, key) and key not in keys, "invalid or reused site key")
            keys.add(key)
    require(min(len(sites), len(groups), len(admins)) >= 2, "need separate sites, operators and administrations")
    require(_identifier(plan["witness_administrator"]) not in admins | groups
            and _identifier(plan["witness_group"]) not in admins | groups, "witness administration overlaps a site")
    require(plan["outage_site"] in sites, "outage site must be enrolled")
    require(type(plan["domains"]) is list and len(plan["domains"]) >= 2, "missing federation domains")
    return keys


def _roster(rows, sites, identities, credentials):
    require(type(rows) is dict and rows, "empty pilot roster")
    for role, item in rows.items():
        _identifier(role, "enrolled validator")
        _object(item, {"identity_sha256", "site", "key_fingerprints"}, "enrolled TEST role")
        require(_pin(item["identity_sha256"]) not in identities, "duplicate validator identity across pools")
        identities.add(item["identity_sha256"])
        require(item["site"] in sites, "validator lacks an accepted site")
        keys = item["key_fingerprints"]
        require(type(keys) is list and len(keys) == len(PQ_ONLY_ALGORITHMS), "missing signer fingerprints")
        for key in keys:
            history._commitment(key, "enrolled signer fingerprint")
            require(key not in credentials, "signer credential is shared across validator identities")
            credentials.add(key)
        require(keys == sorted(keys), "use canonical registry fingerprint order")


def _load(directory, pin, now, backend):
    plan = _pinned(directory / "intake.json", pin)
    site_keys = _scope(plan, now, backend)
    policies, rosters = [], []
    witnesses, chains, identities, credentials, used = set(), set(), set(), set(), set()
    for slot, domain in enumerate(plan["domains"]):
        _object(domain, {"chain_id", "roster_sha256", "witness_policy_sha256"}, "pilot domain")
        folder = directory / f"domain-{slot}"
        policy = _pinned(folder / "policy.json", domain["witness_policy_sha256"])
        witnesses.update(history.validate_policy(policy, history.policy_digest(policy), backend))
        history.require_dual_family_witnesses(policy)
        require(policy["chain_id"] == domain["chain_id"] and domain["chain_id"] not in chains,
                "witness policy does not name a distinct enrolled chain")
        chains.add(domain["chain_id"])
        policies.append(policy)
        rows = _pinned(folder / "roster.json", domain["roster_sha256"])
        _roster(rows, plan["sites"], identities, credentials)
        used.update(row["site"] for row in rows.values())
        rosters.append(rows)
    require(used == set(plan["sites"]), "claimed site has no enrolled validators")
    require(not witnesses & site_keys and not credentials.intersection(registry._fingerprints(witnesses | site_keys)),
            "witness, operator and validator public credentials must be separate")
    _approvals(directory, plan["sites"], policies, approval_message(INTAKE, pin), backend)
    return plan, policies, rosters


def preflight(intake, intake_sha256):
    plan, policies, rosters = _load(Path(intake), intake_sha256, int(time()), StandardCrypto())
    return {**SCOPE, "intake_sha256": intake_sha256, "source": plan["source"], "tree": plan["tree"],
            "sites": len(plan["sites"]), "domains": len(policies), "enrolled": sum(map(len, rosters)),
            "intake_signatures_verified": True, "rehearsal_completed": False}


def _outage(result, plan, cuts, now):
    _object(result, {"schema", "intake_sha256", "cuts_sha256", "observations_sha256", "outage",
                     "restore", "site_loss_sha256", "reconnection_sha256"}, "pilot evidence")
    require(result["schema"] == EVIDENCE, "wrong pilot evidence schema")
    outage = _object(result["outage"], {"site", "lost_at", "returned_at", "heights"}, "site outage")
    require(outage["site"] == plan["outage_site"], "outage target differs from predeclared site")
    loss = _integer(outage["lost_at"], plan["accepted_at"], now, "site loss")
    _integer(outage["returned_at"], loss + 1, now, "site return")
    intervals = outage["heights"]
    require(type(intervals) is list and len(intervals) == len(cuts), "missing outage checkpoints")
    for span, cut in zip(intervals, cuts, strict=True):
        _object(span, {"first", "last"}, "site loss height interval")
        first = _integer(span["first"], cut["opening"]["height"] + 1, cut["isolated"]["height"], "first lost height")
        _integer(span["last"], first, cut["isolated"]["height"], "last lost height")
    restore = _object(result["restore"], {"slot", "scheduled_backup_sha256", "witnessed_restore_sha256",
                                          "backup_at", "restored_at", "public_history_sha256"}, "witnessed restore")
    _integer(restore["slot"], 0, len(cuts) - 1, "restore slot")
    _integer(restore["backup_at"], plan["accepted_at"], loss - 1, "scheduled backup time")
    _integer(restore["restored_at"], loss + 1, outage["returned_at"], "witnessed restore time")
    records = [result["site_loss_sha256"], result["reconnection_sha256"], restore["scheduled_backup_sha256"],
               restore["witnessed_restore_sha256"], restore["public_history_sha256"]]
    require(len({_pin(item) for item in records}) == len(records), "outage, backup and restore need distinct evidence")
    return outage, restore


class _PilotAudit:
    """Consume replayed events and check duty, churn and outage evidence."""

    def __init__(self, plan, rosters, outage):
        self.sites, self.lost = plan["sites"], plan["outage_site"]
        self.rosters, self.spans = rosters, outage["heights"]
        self.enrolled, self.joined, self.retired, self.activated = set(), set(), set(), set()
        self.worked, self.departed = set(), set()
        self.site_keys = set(registry._fingerprints(key for site in self.sites.values()
                                                   for key in site["public_keys"].values()))
        self.signers, self.transports = {}, {}
        self.before, self.absent, self.after = set(), set(), set()
        self.performing_sites = [set() for _ in rosters]

    def _bind(self, slot, role, row):
        requested = self.rosters[slot].get(role)
        require(requested is not None, "unexpected enrollment in pilot history")
        identity = (slot, role)
        if identity not in self.enrolled:
            require(row["key_fingerprints"] == requested["key_fingerprints"], "signer differs from accepted custody")
            self.enrolled.add(identity)
        for key in row["key_fingerprints"]:
            require(key not in self.site_keys and self.signers.setdefault(key, identity) == identity,
                    "duplicate pilot signing credential")
        require(self.transports.setdefault(row["transport"], identity) == identity, "duplicate pilot transport identity")

    def __call__(self, slot, parent, advanced, seal, phase):
        if not parent.height:
            for role, row in parent._state[registry.FIELD].items():
                self._bind(slot, role, row)
        span = self.spans[slot]
        down = span["first"] <= advanced.height <= span["last"]
        for role in parent._state["validators"]:
            if down and self.rosters[slot][role]["site"] == self.lost:
                self.absent.add((slot, role))
        for duty in duties._duties(parent, seal, advanced.tip):
            role = duty["validator"]
            identity = slot, role
            site = self.rosters[slot][role]["site"]
            require(identity not in self.retired, "retired signer performed a duty")
            self.worked.add(identity)
            if phase == "isolated":
                self.performing_sites[slot].add(site)
                if identity in self.joined:
                    self.activated.add(slot)
            if site == self.lost:
                require(not down, "lost site performed a duty during the attested outage")
                (self.before if advanced.height < span["first"] else self.after).add(identity)
        for tx in seal["native_block"]["body"]["transactions"]:
            if tx["body"]["kind"] != SOV_DYNAMIC_ROSTER_OPERATION:
                continue
            change = tx["body"]["payload"]["change"]
            if change["kind"] in (registry.REGISTER, registry.ROTATE_TEST_KEYS, registry.EXIT):
                role = change["role"]
                self._bind(slot, role, advanced._state[registry.FIELD][role])
                if change["kind"] == registry.REGISTER:
                    self.joined.add((slot, role))
                if change["kind"] == registry.EXIT:
                    self.retired.add((slot, role))
                    if (slot, role) in self.worked:
                        self.departed.add(slot)

    def finish(self, replayed, restore_slot):
        require(len(self.enrolled) == sum(map(len, self.rosters)), "submitted identities are absent from the replay")
        require(any(slot == restore_slot for slot, _ in self.before & self.absent & self.after),
                "missing a returning duty performer across the actual site loss on the restored chain")
        require(set.union(*self.performing_sites) == set(self.sites), "an enrolled site did not perform during isolation")
        for domain in replayed["domains"]:
            slot = domain["slot"]
            deployments = [self.sites[name] for name in self.performing_sites[slot]]
            if (slot in self.activated and slot in self.departed and domain["retirements"]
                    and domain["disjoint_handoffs_spanned_by_settlement"]
                    and len({row["administrator"] for row in deployments}) >= 2
                    and len({row["operator_group"] for row in deployments}) >= 2):
                return slot
        raise ValueError("no same-chain join, activation, disjoint handoff and retirement across administrations")


def _restore(archive, evidence, restore, cut):
    """Reconstruct a scheduled backup with no signer, provider or trusted live state."""
    directory = evidence / "restored"
    source = archive / f"domain-{restore['slot']}"
    require(directory.resolve() != source.resolve(), "restore cannot reuse the live archive")
    genesis, read = duties.read_archive(directory, "component")
    witness = duties.WitnessFiles(source / "recovery-witness-policy.json",
                                 evidence / f"domain-{restore['slot']}" / "opening.json",
                                 cut["witness_policy_sha256"], restore["backup_at"])
    digest = sha256(b"sovereign/rotating-test-backup/v1\x00")
    digest.update(codec.canonical(genesis) + b"\n")

    def fetch(parent, height):
        seal = read(parent, height)
        digest.update(codec.canonical(seal, max_bytes=parent.round_envelope_budget) + b"\n")
        return seal

    receipt, _ = duties.replay(genesis, fetch, cut["opening"], witness=witness)
    require(digest.hexdigest() == restore["public_history_sha256"], "restore differs from the scheduled backup")
    return receipt["terminal_checkpoint"]


def verify(archive, intake, intake_sha256, evidence, evidence_sha256):
    archive, intake, evidence = Path(archive), Path(intake), Path(evidence)
    now, backend = int(time()), StandardCrypto()
    plan, policies, rosters = _load(intake, intake_sha256, now, backend)
    result = _pinned(evidence / "evidence.json", evidence_sha256)
    require(result["intake_sha256"] == intake_sha256, "evidence is for a different pilot intake")
    _approvals(evidence, plan["sites"], policies, approval_message(EVIDENCE, intake_sha256, evidence_sha256), backend)
    cuts = replay.read_cuts(evidence / "cuts.json", _pin(result["cuts_sha256"]), require_witnesses=True)
    require(len(cuts) == len(rosters), "different pilot domain count")
    for domain, cut in zip(plan["domains"], cuts, strict=True):
        require(domain["chain_id"] == cut["opening"]["chain_id"]
                and domain["witness_policy_sha256"] == cut["witness_policy_sha256"],
                "chain or witness policy differs from original intake")
    outage, restore = _outage(result, plan, cuts, now)
    audit = _PilotAudit(plan, rosters, outage)
    replayed = replay.verify(archive, cuts, at_unix=now, observer=audit,
                             witnesses=(evidence, _pin(result["observations_sha256"])))
    signed = replayed["signed_observations"]
    require(plan["accepted_at"] <= signed["common_from_unix"] <= restore["backup_at"] < outage["lost_at"]
            < outage["returned_at"] <= signed["common_until_unix"], "outage outside the common observed window")
    slot = audit.finish(replayed, restore["slot"])
    restored = _restore(archive, evidence, restore, cuts[restore["slot"]])
    return {**SCOPE, "source": plan["source"], "tree": plan["tree"], "intake_sha256": intake_sha256,
            "evidence_sha256": evidence_sha256, "site_attestations_verified": True,
            "operator_independence_requires_external_review": True, "same_chain_lifecycle_slot": slot,
            "restored_checkpoint": restored, "unique_enrollments": len(audit.enrolled), "replay": replayed}


def main():
    parser = ArgumentParser(description=__doc__, formatter_class=RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    check, verify_command = (commands.add_parser(name) for name in ("preflight", "verify"))
    for command in (check, verify_command):
        command.add_argument("intake", type=Path)
        command.add_argument("--intake-sha256", required=True)
    verify_command.add_argument("archive", type=Path)
    verify_command.add_argument("evidence", type=Path)
    verify_command.add_argument("--evidence-sha256", required=True)
    args = parser.parse_args()
    try:
        if args.command == "preflight":
            result = preflight(args.intake, args.intake_sha256)
        else:
            result = verify(args.archive, args.intake, args.intake_sha256, args.evidence, args.evidence_sha256)
        print(codec.canonical(result).decode("ascii"))
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(2, f"HOLD: {error}\n")


if __name__ == "__main__":
    main()
