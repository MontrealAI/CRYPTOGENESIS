"""Assemble a chartered native SOV founding on the enrolled ceremony workstation."""

from base64 import b64encode
from contextlib import contextmanager
from hashlib import sha256
import os
from pathlib import Path
import re
from shutil import copyfileobj
from subprocess import SubprocessError
from tempfile import TemporaryDirectory
from time import time
from urllib.parse import urlsplit
from uuid import uuid4
from zipfile import ZipFile

from cryptogenesis import (
    codec, financial_gate, founder_continuity, genesis_ceremony, history, ledger, pre_genesis_continuity,
    reserve_mandates, sov_constitution, wallet,
)
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet_storage import private_directory, sync_directory
from cryptogenesis.wallet_update import _mirror

from . import founding_genesis_readback, founding_monetary_rehearsal, founding_session, production_release


BOOTSTRAP = "sovereign.genesis-bootstrap.v1"
ENROLLMENT = "sovereign.genesis-enrollment.v1"
ENROLLMENT_REQUEST = "sovereign.genesis-enrollment-request.v1"
REVIEW_REQUEST = "sovereign.genesis-financial-review-request.v1"
INSTRUMENTS = {"constitution": financial_gate.FOUNDING_FILES["constitution"],
               "charter": pre_genesis_continuity.FILES[pre_genesis_continuity.CHARTER]}
NATIVE_OPTIONS = set(genesis_ceremony.MONETARY_OPTIONS) | {
    "native_batch", "native_compute", "compute_admission", "commerce_admission", "evolution_registry",
}


def proposal():
    return {
        "schema": founding_monetary_rehearsal.PROFILE, "status": "owner-review", "symbol": "SOV",
        "decimals": sov_constitution.DECIMALS,
        "genesis_supply_whole_units": sov_constitution.OPENING_ATOMS // 10**sov_constitution.DECIMALS,
        "post_genesis_issuance_atoms": 0, "allocation_basis_points": dict(sov_constitution.ALLOCATION_BPS),
    }


@contextmanager
def assemble_directory(destination):
    """Publish a complete generation at once. An interrupted generation can be retried."""
    with TemporaryDirectory(dir=destination.parent) as temporary:
        assembled = Path(temporary) / "assembled"
        assembled.mkdir(mode=0o700)
        yield assembled
        sync_directory(assembled)
        os.rename(assembled, destination)
        sync_directory(destination.parent)


def _retain_bytes(path, raw):
    # This runs inside an unpublished, private generation directory.
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _enrollment(path, ceremony):
    value = founding_session.read(path)
    ledger._object(value, {"schema", "ceremony", "network", "allocation_accounts", "account_policies",
                           "governors", "review_authorities", "founder", "reserve_mandates", "native_fees",
                           "validator_economics", "registrations", "peers", "observer_pins", "constitution",
                           "charter", "capability_profile", "test_genesis", "native_options"}, "Genesis enrollment")
    if value["schema"] != ENROLLMENT or value["ceremony"] != ceremony["id"]:
        raise ValueError("the public enrollment belongs to a different Genesis session")
    if type(value["registrations"]) is not list or len(value["registrations"]) != 4:
        raise ValueError("enroll the four opening validation seats")
    options = ledger._object(value["native_options"], label="admitted native options")
    if not options.keys() <= NATIVE_OPTIONS:
        raise ValueError("the enrollment may not override constitutional Genesis controls")
    return value


def _make_genesis(output, opening, ceremony, instruments):
    monetary = proposal()
    _, allocations = founding_monetary_rehearsal.exact_allocations(monetary)
    bindings = ledger._object(opening["allocation_accounts"], allocations.keys(), "opening allocation accounts")
    policies = ledger._object(opening["account_policies"], label="public account policies")
    accounts = {name: {"balance": 0, "policy": policy} for name, policy in policies.items()}
    if len(set(bindings.values())) != len(allocations) or not set(bindings.values()) <= accounts.keys():
        raise ValueError("the five allocation roles require distinct public account policies")
    for role, atoms in allocations.items():
        accounts[bindings[role]]["balance"] = atoms

    constitution, charter = (instruments[name] for name in INSTRUMENTS)
    for name, raw in instruments.items():
        if not raw.decode("utf-8").strip() or opening[name] != financial_gate.document_commitment(raw):
            raise ValueError("the exact UTF-8 instrument differs from its enrollment commitment")
    founder = ledger._object(opening["founder"], {"identity", "policy"}, "constitutional Founder")
    activation_policy = {
        "schema": financial_gate.DYNASTY_POLICY, "founder": founder, "authorities": opening["review_authorities"],
        "monetary_terms": {"schema": sov_constitution.TERMS, "allocation_accounts": bindings,
                           "document": financial_gate.document_commitment(constitution)},
    }
    founder_authority = {
        "schema": founder_continuity.SCHEMA, **founder, "allocation_accounts": bindings,
        reserve_mandates.FIELD: opening["reserve_mandates"],
        pre_genesis_continuity.CHARTER: financial_gate.document_commitment(charter),
    }
    spec = {
        **opening["native_options"], "network": opening["network"], "profile": "pq-only",
        "native_asset": {"symbol": "SOV", "decimals": monetary["decimals"]}, "accounts": accounts,
        "native_rounds": True, "sustained_rounds": True, "validator_replacement": True,
        "governors": opening["governors"], "native_fees": opening["native_fees"],
        "validator_economics": opening["validator_economics"], "founder_authority": founder_authority,
        "financial_authority": financial_gate.policy_pin(activation_policy),
    }
    with TemporaryDirectory(dir=output) as registrations:
        paths = []
        for index, record in enumerate(opening["registrations"]):
            path = Path(registrations) / f"{index}.json"
            wallet.write_json(path, record)
            paths.append(path)
        candidate = genesis_ceremony.prepare(spec, paths)

    chain_id = candidate["chain_id"]
    topology = {"format": "cryptogenesis.peer-topology.v1", "chain_id": chain_id,
                "peers": opening["peers"], "observer_pins": opening["observer_pins"]}
    peers = ledger._object(topology["peers"], candidate["ports"].keys(), "enrolled production endpoints")
    if any(entry["port"] != candidate["ports"][role] for role, entry in peers.items()):
        raise ValueError("a TLS transit endpoint differs from the validator's signed registration port")
    topology_path = output / "topology.json"
    wallet.write_json(topology_path, topology)
    test = opening["test_genesis"]
    review = {
        "schema": founding_genesis_readback.REVIEW, "chain_id": chain_id, "source": ceremony["source"],
        "topology_sha256": sha256(read_bounded(topology_path, codec.MAX_BYTES)).hexdigest(),
        "test_chain_id": ledger.Ledger(test).chain_id, "allocation_accounts": bindings,
        "proposal": codec.digest(founding_monetary_rehearsal.PROFILE, monetary),
    }
    review_pin = codec.digest(founding_genesis_readback.REVIEW, review)
    chain, receipt = founding_genesis_readback.review_candidate(
        candidate["genesis"], monetary, review, review_pin, topology_path, test_genesis=test,
    )
    # This digest is a proposal for independent reviewers. It is never installed as a trusted pin.
    opening_requests = []
    for role, identity in sorted(genesis_ceremony.consent_roles(chain)):
        statement = genesis_ceremony.statement(chain, candidate, role, identity)
        message = genesis_ceremony.DOMAIN + codec.canonical(statement)
        opening_requests.append({"statement": statement, "transcript_base64": b64encode(message).decode("ascii")})

    for name, value in {
        "candidate": candidate, "proposal": monetary, "genesis-review": review, "test-genesis": test,
        "genesis-readback": receipt, "opening-requests": opening_requests,
    }.items():
        wallet.write_json(output / (name + ".json"), value)
    admission = private_directory(output / "admission", "Genesis admission must be private")
    documents = private_directory(admission / "founding-package", "Genesis documents must be private")
    _retain_bytes(documents / financial_gate.FOUNDING_FILES["constitution"], constitution)
    _retain_bytes(documents / pre_genesis_continuity.FILES[pre_genesis_continuity.CHARTER], charter)
    wallet.write_json(documents / financial_gate.FOUNDING_FILES["capability_profile"], opening["capability_profile"])
    wallet.write_json(admission / "activation-policy.json", activation_policy)
    wallet.write_json(admission / "release.json", {"release_sha": review["source"],
                                                  "topology_sha256": review["topology_sha256"]})
    return receipt


def _prepare_financial_request(inputs, directory, candidate, review):
    """Bind the exact generated package to the independent reviewers' evidence."""
    ledger._object(inputs, {"issued_at", "valid_until", "review_evidence", "continuity", "security_budget"},
                   "independent founding review inputs")
    issued = ledger._integer(inputs["issued_at"], label="founding review issuance")
    expiry = ledger._integer(inputs["valid_until"], issued + 1, label="founding review expiry")
    enrolled = candidate["genesis"]["founder_authority"]
    continuity = ledger._object(inputs["continuity"], {"disposition", "legal_authority", "designation",
                                                       "independent_retention", "disposition_evidence"},
                                "continuity evidence")
    record = {"schema": pre_genesis_continuity.SCHEMA, "holder": enrolled["identity"], **continuity}
    founding_session.retain(directory / pre_genesis_continuity.FILES[pre_genesis_continuity.RECORD], record)
    terms = founding_session.read(directory.parent / "activation-policy.json")["monetary_terms"]
    constitution = read_bounded(directory / financial_gate.FOUNDING_FILES["constitution"], codec.MAX_BYTES)
    reserve = sov_constitution.verify_terms(candidate["genesis"], terms, financial_gate.document_commitment(constitution))
    supplied = ledger._object(inputs["security_budget"], {"evidence", "transition", "steady_state"}, "security budget data")
    budget = {"schema": sov_constitution.BUDGET, "chain_id": candidate["chain_id"], **supplied}
    sov_constitution.verify_budget(candidate["genesis"], candidate["chain_id"], budget, reserve)
    budget_file = directory / sov_constitution.BUDGET_FILE
    founding_session.retain(budget_file, budget)
    evidence = ledger._object(inputs["review_evidence"], label="independent evidence commitments")
    expected = {"security", "operators", "hardware", "recovery", "legal", "founder-authority", "reserve-mandates",
                "founder-continuity"}
    if "commerce_admission" in candidate["genesis"]:
        expected.add("commerce")
    ledger._object(evidence, expected, "independent evidence commitments")
    for name, commitment in evidence.items():
        history._commitment(commitment, name)
    statement = {
        "schema": financial_gate.FOUNDING_APPROVAL, "chain_id": candidate["chain_id"], "release": review["source"],
        "topology_sha256": review["topology_sha256"], "issued_at": issued, "valid_until": expiry,
        "founding_package": financial_gate.package_commitments(directory, continuity=True),
        "review_evidence": {**evidence, "economics": financial_gate.document_commitment(read_bounded(budget_file, codec.MAX_BYTES))},
    }
    pre_genesis_continuity.inspect(record, founding_statement=statement, enrolled=enrolled)
    return {"schema": REVIEW_REQUEST, "statement": statement,
            "transcript_base64": b64encode(financial_gate.message(statement)).decode("ascii")}


class FoundingBootstrap:
    """One durable ceremony workspace. The browser has no custody or release credentials."""

    def __init__(self, workspace, source, tree, staging, *, clock=time, fetch_stage=founding_session.fetch_stage,
                 published_verifier=production_release.verify_published):
        if any(type(value) is not str or not re.fullmatch(r"[a-f0-9]{40}", value) for value in (source, tree)):
            raise ValueError("the operator must configure the exact engine source and Git tree")
        self.root = private_directory(workspace, "the Genesis ceremony workspace must be private", create=False)
        self.staging = staging
        self.identity = {"source": source, "tree": tree}
        self.marker = self.root / "ceremony.json"
        self.inbox = self.root / "intake"
        self.draft = self.root / "genesis-package"
        self.clock = clock
        self.fetch_stage = fetch_stage
        self.published_verifier = published_verifier
        self.session = None
        self.stage = None
        self.software_request = None

    def begin(self):
        if not self.marker.exists():
            wallet.write_json(self.marker, {"schema": BOOTSTRAP, "id": uuid4().hex, **self.identity})
        return self.state()

    def _status(self, milestone, ceremony=None, receipt=None):
        return {"milestone": milestone, **self.identity, "ceremony": ceremony, "draft": receipt}

    def _draft(self, ceremony):
        enrollment = {"schema": ENROLLMENT_REQUEST, "response_schema": ENROLLMENT, "ceremony": ceremony["id"],
                      "proposal": proposal(), **self.identity}
        private_directory(self.inbox, "the Genesis intake must belong to its operator")
        founding_session.retain(self.root / "enrollment-request.json", enrollment)
        path = self.inbox / "enrollment.json"
        if not self.draft.exists() and not self.draft.is_symlink():
            if not path.exists() or not all((self.inbox / name).exists() for name in INSTRUMENTS.values()):
                return None
            instruments = {name: read_bounded(self.inbox / filename, codec.MAX_BYTES)
                           for name, filename in INSTRUMENTS.items()}
            with assemble_directory(self.draft) as output:
                _make_genesis(output, _enrollment(path, ceremony), ceremony, instruments)
        private_directory(self.draft, "the retained draft package must be private", create=False)
        return founding_session.read(self.draft / "genesis-readback.json")

    def _prepare_software(self):
        """Generate the exact publication request and a quorum-signed public staging archive."""
        config = self.inbox / "release-inputs.json"
        if not config.exists():
            return
        settings = ledger._object(founding_session.read(config), {"products", "policy_pin", "origin", "issued_at", "valid_until"},
                                  "enrolled publication preparation inputs")
        origin = _mirror(settings["origin"])
        if urlsplit(origin).path != "/":
            raise ValueError("staging requires the enrolled public HTTPS origin")
        issued = ledger._integer(settings["issued_at"], label="publication issuance")
        expiry = ledger._integer(settings["valid_until"], issued + 1, label="publication expiry")
        if not issued <= self.clock() < expiry:
            raise founding_session.AuthorizationClosed("software publication preparation is outside its authorized window")
        directory = private_directory(self.inbox / "software", "software intake must be private", create=False)
        manifest_path = directory / "release-manifest.json"
        source, tree = self.identity["source"], self.identity["tree"]
        if not manifest_path.exists():
            manifest = production_release.manifest(directory, settings["products"], source, tree)
            founding_session.retain(manifest_path, manifest)
        manifest = founding_session.read(manifest_path)
        if {name: item["product"] for name, item in manifest["files"].items()} != settings["products"]:
            raise ValueError("the publication inventory differs from the retained reviewed product classification")
        controls = {name: read_bounded(directory / name, codec.MAX_BYTES) for name in production_release.UNSIGNED_CONTROL}
        if self.software_request is None or self.software_request[:2] != (settings, controls):
            request = production_release.prepare(directory, source, tree, settings["policy_pin"], issued, expiry)
            production_release._check_controls_unchanged(directory, controls)
            self.software_request = settings, controls, request
        _, controls, request = self.software_request
        request_id = sha256(codec.canonical(request)).hexdigest()
        outbox = private_directory(self.root / "software-handoff", "the release coordination handoff must be private")
        request_path = outbox / (request_id + "-request.json")
        founding_session.retain(request_path, request)
        signatures_path = self.inbox / "publication-signatures.json"
        delivery = outbox / request_id
        if signatures_path.exists() and not delivery.exists():
            bundle = ledger._object(founding_session.read(signatures_path), {"request", "fragments"}, "release quorum response")
            if bundle["request"] != request_id:
                return
            if type(bundle["fragments"]) is not list or not 1 <= len(bundle["fragments"]) <= 7:
                raise ValueError("provide the enrolled publication quorum fragments")
            with TemporaryDirectory(dir=outbox) as temporary:
                fragments = []
                for index, signature in enumerate(bundle["fragments"]):
                    path = Path(temporary) / f"{index}.json"
                    wallet.write_json(path, signature)
                    fragments.append(path)
                approval = production_release.assemble(directory, source, tree, settings["policy_pin"], request_path, fragments)
            production_release._check_controls_unchanged(directory, controls)
            manifest = codec.loads(controls["release-manifest.json"])

            with assemble_directory(delivery) as output:
                archive = output / (production_release.TAG + "-" + request_id + ".zip")
                with archive.open("xb") as stream:
                    with ZipFile(stream, "w") as package:
                        for name, asset in sorted(manifest["files"].items()):
                            with (production_release.open_verified_asset(manifest, directory / name, product=asset["product"])
                                  as source_file, package.open(name, "w", force_zip64=True) as archived):
                                copyfileobj(source_file, archived)
                        for name, raw in sorted(controls.items()):
                            package.writestr(name, raw)
                        package.writestr(production_release.APPROVAL_FILE, codec.canonical(approval) + b"\n")
                    stream.flush()
                    os.fsync(stream.fileno())
                # The existing protected workflow verifies every byte against the canonical source and quorum.
                production_release._require_current((issued, expiry))
                wallet.write_json(output / "stage-request.json", {
                    "repository": production_release.delivery.REPO, "workflow": "production-stage.yml",
                    "ref": "release/" + production_release.TAG,
                    "inputs": {"approved_source": source, "archive_url": origin + archive.name,
                               "archive_sha256": production_release.delivery.checksum(archive)},
                    "valid_until": expiry,
                })

    def _staged(self, receipt, pins):
        if (any(pins[key] != value for key, value in self.identity.items()) or pins["genesis_review"] != receipt["review"]):
            raise ValueError("independently enrolled pins differ from the generated engine or Genesis")
        stage = self.staging / sha256(codec.canonical(pins)).hexdigest()
        if self.stage is None or self.stage[0] != pins:
            if not stage.exists():
                with assemble_directory(stage) as temporary:
                    try:
                        run = self.fetch_stage(pins, temporary / "delivery")
                    except (RuntimeError, OSError, SubprocessError) as error:
                        raise ValueError("the independently enrolled software stage is unavailable") from error
                    wallet.write_json(temporary / "run.json", run)
            directory = stage / "delivery"
            self.stage = pins, directory, founding_session.read(stage / "run.json"), production_release.verify(
                directory, pins["source"], pins["tree"], pins["publication_policy"],
            )
        return self.stage[1:]

    def _financial_attempt(self, pins, staged):
        directory, _, _ = staged
        request = self.inbox / "financial-review-inputs.json"
        if not request.exists():
            return None
        inputs = founding_session.read(request)
        digest = sha256(codec.canonical({"stage": pins, "inputs": inputs})).hexdigest()
        attempts = private_directory(self.draft / "review-attempts", "the review archive must be private")
        attempt = attempts / digest
        if not attempt.exists():
            with assemble_directory(attempt) as output:
                package = private_directory(output / "founding-package", "the founding documents must be private")
                initial = self.draft / "admission"
                for name in ("activation-policy.json", "release.json"):
                    founding_session.retain(output / name, founding_session.read(initial / name))
                for name in ("constitution", "capability_profile", pre_genesis_continuity.CHARTER):
                    filename = (financial_gate.FOUNDING_FILES | pre_genesis_continuity.FILES)[name]
                    _retain_bytes(package / filename, read_bounded(initial / "founding-package" / filename, codec.MAX_BYTES))
                for name in ("release_manifest", "acceptance_record"):
                    filename = financial_gate.FOUNDING_FILES[name]
                    _retain_bytes(package / filename, read_bounded(directory / filename, codec.MAX_BYTES))
                packet = _prepare_financial_request(inputs, package, founding_session.read(self.draft / "candidate.json"),
                                                    founding_session.read(self.draft / "genesis-review.json"))
                wallet.write_json(output / "financial-review-request.json", packet)
        private_directory(attempt, "the retained financial review generation must be private", create=False)
        return attempt

    def _connect(self, receipt):
        """Only independently pinned production evidence can enter the decision session."""
        continuation = self.draft / "continuation.json"
        if continuation.exists() or continuation.is_symlink():
            record = ledger._object(founding_session.read(continuation), {"pins", "attempt"}, "retained ceremony continuation")
            pins = founding_session.validate_enrollment(record["pins"])
            if type(record["attempt"]) is not str or not re.fullmatch(r"[a-f0-9]{64}", record["attempt"]):
                raise ValueError("invalid retained financial review generation")
            attempt = private_directory(self.draft / "review-attempts" / record["attempt"],
                                        "the retained financial review generation must be private", create=False)
            stage = {name: pins[name] for name in founding_session.STAGE_PINS}
            directory, run, _ = self._staged(receipt, stage)
            return self._open(attempt, pins, directory, run, founding_session.read(attempt / "opening-consents.json"),
                              founding_session.read(attempt / "founding-review.json"))

        stage_pin_path = self.inbox / "stage-pins.json"
        if not stage_pin_path.exists():
            self._prepare_software()
            return "awaiting_stage"
        pins = founding_session.stage_enrollment(founding_session.read(stage_pin_path))
        staged = self._staged(receipt, pins)
        directory, run, window = staged
        now = self.clock()
        bound = (self.draft / "decisions" / "binding.json").is_file()
        if not bound and not window[0] <= now < window[1]:
            return "authorization_closed"
        attempt = self._financial_attempt(pins, staged)
        if attempt is None:
            return "awaiting_review"
        packet = founding_session.read(attempt / "financial-review-request.json")
        if not bound and not packet["statement"]["issued_at"] <= now < packet["statement"]["valid_until"]:
            return "authorization_closed"
        review_pin = self.inbox / "founding-review-pin.json"
        review_path = self.inbox / "founding-review.json"
        consents = self.inbox / "opening-consents.json"
        witness = self.inbox / "observation"
        if not all(path.exists() for path in (review_pin, review_path, consents, witness)):
            return "awaiting_review"
        pins = founding_session.validate_enrollment({**pins, "founding_review": founding_session.read(review_pin)})
        recorded = founding_session.read(review_path)
        ledger._object(recorded, {"statement", "approvals"}, "signed founding review")
        if recorded["statement"] != packet["statement"]:
            raise ValueError("the signed founding review does not match the generated request")
        candidate = founding_session.read(self.draft / "candidate.json")
        for capability in ("compute", "commerce"):
            name = capability + "-admission.json"
            if capability + "_admission" in candidate["genesis"]:
                sidecar = founding_session.read(self.inbox / name)
                if bound:
                    founding_session.retain(attempt / name, sidecar)
                else:
                    wallet.write_json(attempt / name, sidecar, replace=True)
        return self._open(attempt, pins, directory, run, founding_session.read(consents), recorded)

    def _open(self, attempt, pins, stage, run, consent_records, recorded):
        active = founding_session.FoundingSession(
            self.draft, pins, stage, run, admission=attempt, observation=self.inbox / "observation",
            opening_consents=consent_records,
            founding_review=recorded, clock=self.clock, published_verifier=self.published_verifier,
        )
        snapshot = active.state()
        founding_session.retain(attempt / "opening-consents.json", consent_records)
        founding_session.retain(self.draft / "continuation.json", {"attempt": attempt.name, "pins": pins})
        self.session = active
        return snapshot

    def _protected_decisions(self, snapshot):
        while snapshot.get("request") is not None:
            step = snapshot["step"]
            request = codec.loads(snapshot["request"])
            digest = sha256(codec.canonical(request)).hexdigest()
            filename = f"{step}-{digest}.json"
            handoff = private_directory(self.draft / "handoff", "the authenticated Genesis handoff must be private")
            requests = private_directory(handoff / "decisions", "the protected signer handoff must be private")
            founding_session.retain(requests / filename, request)
            inbox = self.inbox / "protected-decisions"
            if not (inbox.exists() or inbox.is_symlink()):
                break
            private_directory(inbox, "the protected signer inbox must be private", create=False)
            response = inbox / filename
            if not (response.exists() or response.is_symlink()):
                break
            snapshot = self.session.submit(step, founding_session.read(response))
        return snapshot

    def state(self):
        if not self.marker.exists() and not self.marker.is_symlink():
            return self._status("uninitialized")
        marker = founding_session.read(self.marker)
        if (marker != {"schema": BOOTSTRAP, "id": marker["id"], **self.identity}
                or not re.fullmatch(r"[a-f0-9]{32}", marker["id"])):
            raise ValueError("the ceremony was started for a different engine")
        receipt = self._draft(marker)
        if receipt is None:
            return self._status("enrolling", marker["id"])
        try:
            if self.session is None:
                pending = self._connect(receipt)
                if type(pending) is str:
                    return self._status(pending, marker["id"], receipt)
                return self._protected_decisions(pending)
            return self._protected_decisions(self.session.state())
        except founding_session.AuthorizationClosed:
            return self._status("authorization_closed", marker["id"], receipt)

    def submit(self, step, evidence):
        if self.session is None:
            raise ValueError("the independent founding evidence is still pending")
        return self._protected_decisions(self.session.submit(step, evidence))

    def refresh_publication(self):
        if self.session is None:
            return self.state()
        try:
            return self._protected_decisions(self.session.refresh_publication())
        except founding_session.AuthorizationClosed:
            return self.state()
