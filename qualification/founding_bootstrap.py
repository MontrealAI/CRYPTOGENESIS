"""Assemble a chartered native SOV founding on the enrolled ceremony workstation."""

from base64 import b64encode
from datetime import datetime
from hashlib import sha256
import os
from pathlib import Path
import re
from subprocess import SubprocessError
from tempfile import TemporaryDirectory, mkdtemp
from time import time
from uuid import uuid4

from cryptogenesis import (
    codec, financial_gate, founder_continuity, genesis_ceremony, history, ledger, pre_genesis_continuity,
    reserve_mandates, sov_constitution, wallet,
)
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet_storage import private_directory

from . import founding_genesis_readback, founding_monetary_rehearsal, founding_session, production_release
from . import repository_distribution, repository_financial_admission
from .production_preparation import SoftwarePreparation, assemble_directory
from .repository_release_identity import LEGACY_IDENTITY, RepositoryReleaseIdentity


BOOTSTRAP = "sovereign.genesis-bootstrap.v1"
REPOSITORY_BOOTSTRAP = "sovereign.genesis-bootstrap.v2"
ENROLLMENT = "sovereign.genesis-enrollment.v1"
ATOMIC_ENROLLMENT = "sovereign.genesis-enrollment.v2"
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


def _retain_bytes(path, raw):
    # This runs inside an unpublished, private generation directory.
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _enrollment(path, ceremony):
    atomic = (ceremony.get("repository_release") or {}).get("tag") == "sovereign-v3.3.3"
    value = founding_session.read(path)
    ledger._object(value, {"schema", "ceremony", "network", "allocation_accounts", "account_policies",
                           "governors", "review_authorities", "founder", "reserve_mandates", "native_fees",
                           "validator_economics", "registrations", "peers", "observer_pins", "constitution",
                           "charter", "capability_profile", "test_genesis", "native_options"}
                   | ({"continuity_book"} if atomic else set()), "Genesis enrollment")
    if value["schema"] != (ATOMIC_ENROLLMENT if atomic else ENROLLMENT) or value["ceremony"] != ceremony["id"]:
        raise ValueError("the public enrollment belongs to a different Genesis session")
    if type(value["registrations"]) is not list or len(value["registrations"]) != 4:
        raise ValueError("enroll the four opening validation seats")
    options = ledger._object(value["native_options"], label="admitted native options")
    allowed = NATIVE_OPTIONS
    if atomic and "opening_continuity" in options:
        if "certified_time" not in options:
            raise ValueError("opening continuity needs an enrolled time policy")
        allowed = allowed | {"opening_continuity", "certified_time"}
    if not options.keys() <= allowed:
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
    if opening["schema"] == ATOMIC_ENROLLMENT:
        founder_authority.update(schema=founder_continuity.ATOMIC, continuity_book=opening["continuity_book"])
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
    repository_release = ceremony.get("repository_release")
    if repository_release is not None:
        review.update(schema=founding_genesis_readback.REPOSITORY_REVIEW, repository_release=repository_release)
    review_pin = codec.digest(review["schema"], review)
    chain, receipt = founding_genesis_readback.review_candidate(
        candidate["genesis"], monetary, review, review_pin, topology_path, test_genesis=test,
        repository_release=repository_release,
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
    if enrolled["schema"] == founder_continuity.ATOMIC:
        expected.add("participant-procedure")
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
                 published_verifier=production_release.verify_published, publication_pin=None,
                 fetch_release=production_release.fetch_published, repository_release=None, release_identity=LEGACY_IDENTITY):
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
        self.software = SoftwarePreparation(self.root, self.identity, clock)
        if publication_pin is not None:
            history._commitment(publication_pin, "independently trusted production publication policy")
        self.publication_pin = publication_pin
        self.release_identity = release_identity
        self.repository_scope = None
        if release_identity != LEGACY_IDENTITY and repository_release is None:
            raise ValueError("a successor ceremony requires an independently pinned immutable repository release")
        if repository_release is not None:
            release_id, manifest_sha256 = repository_release
            if publication_pin is None:
                raise ValueError("repository software requires an independently pinned manifest and admission policy")
            exact = repository_financial_admission.release_scope(release_identity, source, tree, release_id, manifest_sha256)
            if release_identity != LEGACY_IDENTITY:
                self.repository_scope = exact
        self.repository_release = repository_release
        self.fetch_release = fetch_release
        self.released = None
        self.next_release_readback = 0

    def begin(self):
        if not self.marker.exists() and not self.marker.is_symlink():
            wallet.write_json(self.marker, self._case_marker(uuid4().hex))
        return self.state()

    def _case_marker(self, case_id):
        marker = {"schema": BOOTSTRAP, "id": case_id, **self.identity}
        if self.repository_scope is not None:
            marker.update(schema=REPOSITORY_BOOTSTRAP, repository_release=self.repository_scope,
                          publication_policy=self.publication_pin)
        return marker

    def _status(self, milestone, ceremony=None, receipt=None):
        state = {"milestone": milestone, **self.identity, "ceremony": ceremony, "draft": receipt}
        if milestone == "enrolling":
            request = read_bounded(self.root / "enrollment-request.json", codec.MAX_BYTES)
            state["enrollment_request"] = request.decode("ascii")
        if self.released is not None:
            state["publication"] = self.released[2]
        return state

    def _draft(self, ceremony):
        enrollment = {"schema": ENROLLMENT_REQUEST, "response_schema": ENROLLMENT, "ceremony": ceremony["id"],
                      "proposal": proposal(), **self.identity}
        if self.repository_scope is not None:
            enrollment["repository_release"] = self.repository_scope
            if self.repository_scope["tag"] == "sovereign-v3.3.3":
                enrollment["response_schema"] = ATOMIC_ENROLLMENT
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
        readback = founding_session.read(self.draft / "genesis-readback.json")
        if readback.get("repository_release") != self.repository_scope:
            raise ValueError("the retained draft belongs to another immutable release")
        return readback

    def _prepare_software(self):
        self.software.prepare()

    def _check_pins(self, receipt, pins):
        if (any(pins[key] != value for key, value in self.identity.items()) or pins["genesis_review"] != receipt["review"]):
            raise ValueError("independently enrolled pins differ from the generated engine or Genesis")

    def _released_software(self, pin):
        if self.publication_pin is not None and pin != self.publication_pin:
            raise ValueError("the Genesis enrollment differs from the independently configured publication policy")
        if self.released is not None:
            if self.released[0] != pin:
                raise ValueError("the Genesis enrollment differs from the verified software publication")
            return self.released[1:]
        now = self.clock()
        if now < self.next_release_readback:
            return None
        directory = Path(mkdtemp(dir=self.staging)) / "software"
        try:
            if self.repository_release is None:
                publication = self.fetch_release(self.identity["source"], self.identity["tree"], pin, directory)
            else:
                release_id, manifest_sha256 = self.repository_release
                selected = {"identity": self.release_identity} if self.repository_scope is not None else {}
                publication = repository_distribution.fetch_published(
                    self.identity["source"], self.identity["tree"], manifest_sha256, release_id, directory, **selected,
                )
        except (OSError, SubprocessError):
            publication = None
        finally:
            if not directory.exists():
                directory.parent.rmdir()
        if publication is None:
            self.next_release_readback = now + 60
            return None
        if self.repository_scope is not None:
            repository_financial_admission.verify_release_scope(self.repository_scope, publication)
        if datetime.fromisoformat(publication["published_at"].replace("Z", "+00:00")).timestamp() > self.clock():
            raise ValueError("the immutable release publication time is in the future on this workstation")
        self.released = pin, directory, publication
        return self.released[1:]

    def _staged(self, receipt, pins):
        self._check_pins(receipt, pins)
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

    def _financial_attempt(self, pins, directory, *, release_first=False):
        request = self.inbox / "financial-review-inputs.json"
        if not request.exists():
            return None
        inputs = founding_session.read(request)
        review_inputs = {"stage": pins, "inputs": inputs}
        detached = {}
        manifest = directory / "release-manifest.json"
        accepted = directory / "acceptance-record.json"
        if self.repository_release is not None:
            if not release_first or self.released is None:
                raise ValueError("repository admission requires an immutable public release readback")
            manifest = directory / repository_distribution.MANIFEST
            detached_names = ("publication-policy.json", repository_financial_admission.APPROVAL_FILE)
            accepted = self.inbox / accepted.name
            if not accepted.is_file() or not all((self.inbox / name).is_file() for name in detached_names):
                return None
            detached = {name: read_bounded(self.inbox / name, codec.MAX_BYTES) for name in detached_names}
            accepted_raw = read_bounded(accepted, codec.MAX_BYTES)
            repository_financial_admission.verify(
                self.released[2], accepted_raw, codec.loads(detached["publication-policy.json"]),
                pins["publication_policy"], codec.loads(detached[repository_financial_admission.APPROVAL_FILE]),
                at_unix=int(self.clock()), identity=self.release_identity,
            )
            readback_name = financial_gate.FOUNDING_REPOSITORY_FILES["repository_release_readback"]
            detached[readback_name] = codec.canonical(self.released[2]) + b"\n"
            review_inputs["repository_admission"] = {
                name: financial_gate.document_commitment(raw) for name, raw in detached.items()
            }
            review_inputs["repository_admission"]["acceptance"] = financial_gate.document_commitment(accepted_raw)
        runtimes = {}
        if release_first:
            filenames = financial_gate.FOUNDING_RUNTIME_FILES.values()
            if not all((self.inbox / name).is_file() for name in filenames):
                return None
            runtimes = {name: read_bounded(self.inbox / name, codec.MAX_BYTES) for name in filenames}
            review_inputs["runtimes"] = {name: financial_gate.document_commitment(raw) for name, raw in runtimes.items()}
        digest = sha256(codec.canonical(review_inputs)).hexdigest()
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
                for name, path in (("release_manifest", manifest), ("acceptance_record", accepted)):
                    filename = financial_gate.FOUNDING_FILES[name]
                    _retain_bytes(package / filename, read_bounded(path, codec.MAX_BYTES))
                for name, raw in detached.items():
                    _retain_bytes(package / name, raw)
                for filename, raw in runtimes.items():
                    _retain_bytes(package / filename, raw)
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
            if "staged_artifact_id" in pins:
                stage = {name: pins[name] for name in founding_session.STAGE_PINS}
                directory, run, _ = self._staged(receipt, stage)
                publication = None
            else:
                self._check_pins(receipt, pins)
                released = self._released_software(pins["publication_policy"])
                if released is None:
                    return "awaiting_release"
                directory, publication = released
                run = None
            return self._open(attempt, pins, directory, run, founding_session.read(attempt / "opening-consents.json"),
                              founding_session.read(attempt / "founding-review.json"), publication=publication)

        stage_pin_path = self.inbox / "stage-pins.json"
        if stage_pin_path.exists() and self.publication_pin is None:
            pins = founding_session.stage_enrollment(founding_session.read(stage_pin_path))
            directory, run, window = self._staged(receipt, pins)
            publication = None
        else:
            enrollment = self.inbox / "genesis-pins.json"
            if not enrollment.is_file():
                if self.publication_pin is not None:
                    return "awaiting_review" if self.released is not None else "awaiting_release"
                self._prepare_software()
                return "awaiting_stage"
            pins = founding_session.genesis_enrollment(founding_session.read(enrollment))
            self._check_pins(receipt, pins)
            released = self._released_software(pins["publication_policy"])
            if released is None:
                return "awaiting_release"
            directory, publication = released
            run = window = None
        now = self.clock()
        bound = (self.draft / "decisions" / "binding.json").is_file()
        if not bound and window is not None and not window[0] <= now < window[1]:
            return "authorization_closed"
        attempt = self._financial_attempt(pins, directory, release_first=publication is not None)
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
        return self._open(attempt, pins, directory, run, founding_session.read(consents), recorded,
                          publication=publication)

    def _open(self, attempt, pins, stage, run, consent_records, recorded, *, publication=None):
        active = founding_session.FoundingSession(
            self.draft, pins, stage, run, admission=attempt, observation=self.inbox / "observation",
            opening_consents=consent_records,
            founding_review=recorded, clock=self.clock, published_verifier=self.published_verifier,
            publication=publication, repository_scope=self.repository_scope,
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
        marker = None
        if self.marker.exists() or self.marker.is_symlink():
            marker = founding_session.read(self.marker)
            if (marker != self._case_marker(marker["id"])
                    or not re.fullmatch(r"[a-f0-9]{32}", marker["id"])):
                raise ValueError("the ceremony was started for a different engine or immutable release")
        if self.publication_pin is not None and self.released is None:
            self._released_software(self.publication_pin)
        if marker is None:
            return self._status("uninitialized")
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


def require_repository_admission_profile(*, identity=LEGACY_IDENTITY):
    """Return the publication profile supported by the separate native admission."""
    if not isinstance(identity, RepositoryReleaseIdentity):
        raise ValueError("the repository admission must use an exact release identity")
    if repository_financial_admission.APPROVAL_FILE != financial_gate.FOUNDING_REPOSITORY_FILES["repository_admission"]:
        raise ValueError("repository admission is outside the reviewed founding package")
    return repository_distribution.SCHEMA
