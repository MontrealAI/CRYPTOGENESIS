"""Independently replay native seals and identify authenticated validator duties."""

from argparse import ArgumentParser
from base64 import b64decode
from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time

from cryptogenesis import codec, history, native_committee_handoff as committee, wallet
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS, SOV_DYNAMIC_ROSTER_OPERATION, _integer, _object
from cryptogenesis.research_storage import read_bounded

from . import proof_components
from .native_history import seal_reader
from .unified_network import StandardCrypto, verify_certified
from .unified_rules import StandardNativeLedger


RECEIPT = "sovereign.validator-certificate-duties.v1"
FORMATS = ("native", "node-store", "component")
CHECKPOINT_FIELDS = {"chain_id", "height", "block_id", "state_root"}
TRANSCRIPT_DOMAIN = b"SOVEREIGN/validator-certificate-duties/v1\x00"


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def checkpoint(value, *, minimum_height=1):
    if type(value) is dict and set(value) == (CHECKPOINT_FIELDS - {"block_id"}) | {"tip"}:
        value = {("block_id" if key == "tip" else key): field for key, field in value.items()}
    _object(value, CHECKPOINT_FIELDS, "retained native checkpoint")
    for field in CHECKPOINT_FIELDS - {"height"}:
        history._commitment(value[field], field)
    _integer(value["height"], minimum_height, label="retained checkpoint height")
    return value


def _head(ledger):
    return {"chain_id": ledger.chain_id, "height": ledger.height, "block_id": ledger.tip,
            "state_root": ledger.state_commitment()}


def _credentials(policy):
    keys = policy["keys"]
    _require(set(keys) == set(PQ_ONLY_ALGORITHMS), "validator duty requires both registered native families")
    return {name: sha256(b64decode(public, validate=True)).hexdigest() for name, public in sorted(keys.items())}


def _committee(ledger):
    return ledger._state.get(committee.FIELD)


def _duties(parent, seal, block_id):
    state = parent._state
    enrollment = _committee(parent)
    selection_epoch = enrollment["selection_epoch"] if enrollment is not None else None
    phase_bundles = {"application_certificate": seal["native_block"]["certificate"]}
    for phase in ("prevote", "precommit"):
        if phase + "s" in seal:
            phase_bundles[phase] = seal[phase + "s"]["signatures"]
    validators = state["validators"]
    scope = {"chain_id": parent.chain_id, "height": parent.height + 1, "parent": parent.tip,
             "block_id": block_id, "authorization_epoch": state["epoch"], "committee_epoch": selection_epoch,
             "committee": sha256(codec.canonical(validators)).hexdigest()}
    for role in sorted(set().union(*phase_bundles.values())):
        proofs = {phase: sha256(codec.canonical(bundles[role])).hexdigest()
                  for phase, bundles in phase_bundles.items() if role in bundles}
        _require(role in validators and all(set(bundles[role]) == set(PQ_ONLY_ALGORITHMS)
                                          for bundles in phase_bundles.values() if role in bundles),
                 "certified duty does not have the exact parent role and dual-family signature bundle")
        yield {**scope, "validator": role, "credentials": _credentials(validators[role]), "proof_sha256": proofs}


def _rotation(parent, advanced, block):
    previous, current = _committee(parent), _committee(advanced)
    if previous is None or current["selection_epoch"] == previous["selection_epoch"]:
        return None
    _require(current["selection_epoch"] == previous["selection_epoch"] + 1,
             "certified committee selection epochs are not successive")
    rotations = [item for item in block["body"]["transactions"]
                 if item["body"]["kind"] == SOV_DYNAMIC_ROSTER_OPERATION
                 and item["body"]["payload"]["change"].get("kind") == committee.ROTATE]
    _require(len(rotations) == 1, "committee epoch changed without one certified selection and handoff")
    prior_roles, next_roles = set(parent._state["validators"]), set(advanced._state["validators"])
    return {"height": advanced.height, "parent": parent.tip, "block_id": advanced.tip,
            "from_epoch": previous["selection_epoch"], "to_epoch": current["selection_epoch"],
            "changed_membership": prior_roles != next_roles, "joined_roles": sorted(next_roles - prior_roles),
            "departing_roles": sorted(prior_roles - next_roles),
            "outgoing_certifiers": sorted(block["certificate"]),
            "incoming_handoff_approvers": sorted(rotations[0]["proof"]["handoff"])}


@dataclass(frozen=True)
class WitnessFiles:
    policy: Path
    bundle: Path
    expected_policy_sha256: str
    at_unix: int

    def authenticate(self, terminal, backend):
        raw = read_bounded(self.policy, codec.MAX_BYTES)
        _require(sha256(raw).hexdigest() == self.expected_policy_sha256,
                 "witness policy differs from the independently retained file digest")
        policy = codec.loads(raw)
        history.require_dual_family_witnesses(policy)
        anchor, keys = history.authenticate(policy, history.policy_digest(policy), wallet.read_json(self.bundle),
                                            at_unix=self.at_unix, backend=backend)
        _require({name: anchor[name] for name in CHECKPOINT_FIELDS} == terminal,
                 "separately witnessed checkpoint differs from the retained terminal state")
        return keys


def read_archive(directory, seal_format):
    """Load public genesis and a sequential reader for the exact retained seal format."""
    directory = Path(directory)
    _require(seal_format in FORMATS, "unknown native seal archive format")
    genesis = wallet.read_json(directory / "genesis.json")
    seals = directory / "seals"
    if seal_format == "component":
        def fetch(parent, height):
            return proof_components.load(seals / f"{height:08d}", "seal", proof_components.anchor(parent))["seal"]
    else:
        def fetch(parent, height):
            return seal_reader(seals, sealed_store=seal_format == "node-store",
                               max_bytes=parent.round_envelope_budget)(height)
    return genesis, fetch


def replay(genesis, read_seal, terminal, *, first=None, witness=None, requested=(), active_roster=None,
           minimum_eligible=0, credential_rotation=None, backend=None, transcript_stream=None):
    """Return deterministic proof summary and only the requested individual duty records."""
    terminal = checkpoint(terminal)
    first = checkpoint(first, minimum_height=0) if first is not None else None
    _require(first is None or (first["chain_id"] == terminal["chain_id"] and first["height"] <= terminal["height"]),
             "initial checkpoint does not belong to the expected range")
    backend = StandardCrypto() if backend is None else backend
    keys = witness.authenticate(terminal, backend) if witness else ()
    parent = StandardNativeLedger(genesis, backend)
    _require(parent.chain_id == terminal["chain_id"], "archive genesis is for another chain")
    if first is not None and not first["height"]:
        _require(_head(parent) == first, "genesis state differs from the retained first checkpoint")
    if keys:
        history._observes_history(keys)(parent, None)

    transcript = sha256(TRANSCRIPT_DOMAIN)

    def record_transcript(value):
        row = codec.canonical(value) + b"\n"
        transcript.update(row)
        if transcript_stream is not None:
            transcript_stream.write(row)

    certified_roles, rotated_with_duty = set(), set()
    duties, rotations = {}, []
    duty_count = 0
    wanted = set(requested)
    for height in range(1, terminal["height"] + 1):
        seal = read_seal(parent, height)
        advanced = verify_certified(parent, seal, witness_keys=keys)
        for duty in _duties(parent, seal, advanced.tip):
            record_transcript(duty)
            role = duty["validator"]
            certified_roles.add(role)
            if duty["committee_epoch"] is not None:
                rotated_with_duty.add(duty["committee_epoch"])
            if (height, role) in wanted:
                duties[height, role] = duty
            duty_count += 1
        rotation = _rotation(parent, advanced, seal["native_block"])
        if rotation is not None:
            record_transcript(rotation)
            rotations.append(rotation)
        if first is not None and height == first["height"]:
            _require(_head(advanced) == first, "replayed history differs from the retained first checkpoint")
        if active_roster is not None and height == active_roster["height"]:
            record = _committee(advanced)
            _require(record is not None and record["selection_epoch"] == active_roster["epoch"]
                     and record["registry"]["root"] == active_roster["registry_root"],
                     "reported active population does not match the certified registry root and selection epoch")
            _require(record["registry"]["count"] >= minimum_eligible,
                     "reported enrollment exceeds the independently replayed eligible registry count")
        if credential_rotation is not None and height == credential_rotation["height"]:
            role = credential_rotation["validator"]
            old, new = parent._state["validators"].get(role), advanced._state["validators"].get(role)
            _require(old is not None and new is not None and old != new
                     and _credentials(old) == credential_rotation["previous_credentials"]
                     and _credentials(new) == credential_rotation["current_credentials"],
                     "reported credential rotation does not match the exact certified predecessor and successor")
        parent = advanced

    _require(_head(parent) == terminal, "replayed history differs from the retained terminal checkpoint")
    _require(wanted == duties.keys(), "an observation does not have a duty in the exact retained certificate phases")
    reached = sorted(row["to_epoch"] for row in rotations
                     if row["changed_membership"] and row["to_epoch"] in rotated_with_duty)
    return {"schema": RECEIPT, "first_checkpoint": first, "terminal_checkpoint": terminal,
            "certificate_duties_sha256": transcript.hexdigest(), "distinct_certified_roles": len(certified_roles),
            "authenticated_role_block_duties": duty_count, "certified_committee_handoffs": rotations,
            "changed_selection_epochs_with_certified_duty": reached, "checkpoint_witness_signatures_verified": bool(keys),
            "witness_checked_at_unix": witness.at_unix if witness else None,
            "live_instances_verified": False, "physical_independence_verified": False,
            "independent_acceptance_verified": False, "production_authorized": False}, duties


def replay_to_transcript(output, genesis, read_seal, terminal, **options):
    """Export canonical duty and handoff rows only after the entire history verifies."""
    with TemporaryDirectory(dir=output.parent, prefix=".pending-certificate-transcript-") as directory:
        staged = Path(directory) / "duties.jsonl"
        with staged.open("xb") as stream:
            result = replay(genesis, read_seal, terminal, transcript_stream=stream, **options)
        os.link(staged, output)
    return result


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--seal-format", choices=FORMATS, default="native")
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--first-checkpoint", type=Path)
    parser.add_argument("--witness-policy", type=Path)
    parser.add_argument("--witness-policy-sha256")
    parser.add_argument("--witness-bundle", type=Path)
    parser.add_argument("--at-unix", type=int)
    parser.add_argument("--certificate-transcript", type=Path,
                        help="create a new JSONL file with every authenticated duty and committee handoff")
    args = parser.parse_args(argv)
    parts = (args.witness_policy, args.witness_policy_sha256, args.witness_bundle)
    if any(parts) and not all(parts) or args.at_unix is not None and not all(parts):
        parser.error("supply the complete independent witness policy, pinned digest, and bundle")
    try:
        genesis, fetch = read_archive(args.archive, args.seal_format)
        witness = WitnessFiles(parts[0], parts[2], parts[1],
                               int(time()) if args.at_unix is None else args.at_unix) if all(parts) else None
        terminal = wallet.read_json(args.checkpoint)
        first = wallet.read_json(args.first_checkpoint) if args.first_checkpoint else None
        if args.certificate_transcript is None:
            result, _ = replay(genesis, fetch, terminal, witness=witness, first=first)
        else:
            result, _ = replay_to_transcript(args.certificate_transcript, genesis, fetch, terminal,
                                             witness=witness, first=first)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"{error}\n")
    print(codec.canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
