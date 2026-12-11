"""Collect and verify the chartered Genesis decisions in the enrolled local workspace."""

from base64 import b64decode, b64encode
from dataclasses import asdict
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import re
from subprocess import SubprocessError
from time import time

from cryptogenesis import browser_access, codec, financial_gate, genesis_ceremony, history, pre_genesis_continuity, wallet
from cryptogenesis.ledger import _identifier, _integer, _object, block_id
from cryptogenesis.monetary_activity import financial_admission_inputs
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet_storage import private_directory, sync_directory

from . import commissioning_handoff, financial_continuity, founding_control, founding_genesis_readback, production_release
from . import repository_distribution, repository_financial_admission
from .deployment_runtime import approvals as runtime_approvals
from .repository_release_identity import LEGACY_IDENTITY


CONSENTS = ("founder_consent", "personal_consent")
DECISIONS = ("continuity_adoption", "constitution_adoption", "founder_activation")
STEPS = (*CONSENTS, "sealed_review", *DECISIONS)
GENESIS_PINS = {"source", "tree", "genesis_review", "publication_policy", "opening_witness", "current_witness"}
STAGE_PINS = GENESIS_PINS | {"staged_artifact_id", "staged_artifact_sha256"}


class AuthorizationClosed(ValueError):
    """A protected authorization is unavailable at the current time."""


def read(path):
    return codec.loads(read_bounded(path, codec.MAX_BYTES))


def retain(path, value):
    """A retry can recover the same signed bytes. A conflicting replay must stop."""
    try:
        wallet.write_json(path, value)
    except FileExistsError:
        if codec.canonical(read(path)) != codec.canonical(value):
            raise ValueError("a different receipt has already been retained for this step") from None


def genesis_enrollment(pins):
    _object(pins, GENESIS_PINS, "independently enrolled publication and Genesis pins")
    for name in ("source", "tree"):
        if type(pins[name]) is not str or not re.fullmatch(r"[0-9a-f]{40}", pins[name]):
            raise ValueError("the launch pins must name an exact source and tree")
    for name in ("genesis_review", "publication_policy", "opening_witness", "current_witness"):
        history._commitment(pins[name], name)
    return pins


def stage_enrollment(pins):
    _object(pins, STAGE_PINS, "independently enrolled publication and Genesis pins")
    genesis_enrollment({name: pins[name] for name in GENESIS_PINS})
    production_release.delivery.positive_id(pins["staged_artifact_id"])
    if type(pins["staged_artifact_sha256"]) is not str or not re.fullmatch(r"[0-9a-f]{64}", pins["staged_artifact_sha256"]):
        raise ValueError("the launch pins must name the authenticated staging archive digest")
    return pins


def validate_enrollment(pins):
    _object(pins, label="independently enrolled launch pins")
    if pins.keys() == GENESIS_PINS | {"founding_review"}:
        genesis_enrollment({key: pins[key] for key in GENESIS_PINS})
    else:
        _object(pins, STAGE_PINS | {"founding_review"}, "independently enrolled launch pins")
        stage_enrollment({key: pins[key] for key in STAGE_PINS})
    history._commitment(pins["founding_review"], "founding_review")
    return pins


def enrollment(path):
    pins = validate_enrollment(read(path))
    if "staged_artifact_id" not in pins:
        raise ValueError("open a release-first ceremony with the enrolled source, tree and publication pin")
    return pins


def fetch_stage(pins, destination):
    """Receive the protected workflow's exact artifact through the read-only release channel."""
    delivery = production_release.delivery
    branch = "release/" + production_release.TAG
    target = delivery.api("git/ref/heads/" + branch)["object"]
    delivery.checked((target.get("type"), target.get("sha")) == ("commit", pins["source"]),
                     "the protected release branch no longer points to the enrolled source")
    return production_release._receive(pins["staged_artifact_id"], pins["staged_artifact_sha256"],
                                       pins["source"], destination)


class FoundingSession:
    """An operator-owned, keyless ceremony journal. Every decision is checked on replay."""

    def __init__(self, workspace, pins, stage, stage_run, *, admission=None, observation=None, opening_consents=None,
                 founding_review=None, clock=time, publication=None,
                 published_verifier=production_release.verify_published, repository_scope=None):
        self.root = private_directory(workspace, "the Genesis workspace must be owned by its operator", create=False)
        self.pins = pins
        self.stage = stage
        self.stage_run = stage_run
        self.clock = clock
        self.check_publication = published_verifier
        self.release_first = publication is not None
        self.repository_release = self.release_first and publication.get("schema") == repository_distribution.RECEIPT
        self.repository_scope = repository_scope
        self.release_identity = LEGACY_IDENTITY
        if repository_scope is not None:
            if not self.repository_release:
                raise ValueError("a successor case requires an authenticated repository release")
            self.release_identity = repository_financial_admission.verify_release_scope(repository_scope, publication)
        if self.release_first and publication.get("schema") not in (None, repository_distribution.RECEIPT):
            raise ValueError("unrecognized immutable software readback profile")
        if (stage_run is None) != self.release_first:
            raise ValueError("supply either an authenticated stage run or the verified immutable software")

        self.admission = private_directory(admission or self.root / "admission", "financial admission must be private",
                                           create=False)
        self.journal = private_directory(self.root / "decisions", "the Genesis receipt journal must be private")
        self.observation = private_directory(observation or self.root / "observation", "the production witness inbox must be private",
                                             create=False)
        self.opening_consents = opening_consents
        self.founding_review = founding_review
        self.candidate = read(self.root / "candidate.json")
        self.proposal = read(self.root / "proposal.json")
        self.test_genesis = read(self.root / "test-genesis.json")
        self.review = read(self.root / "genesis-review.json")
        self.topology = self.root / "topology.json"
        genesis = self.candidate["genesis"]
        self.chain, self.readback = founding_genesis_readback.review_candidate(
            genesis, self.proposal, self.review, pins["genesis_review"], self.topology,
            test_genesis=self.test_genesis, repository_release=repository_scope,
        )
        if self.readback["reviewed_source"] != pins["source"]:
            raise ValueError("the independently reviewed Genesis and staged software use different sources")
        genesis_ceremony.inspect(self.candidate, self.chain.chain_id)
        authority = self.readback["founder_authority"]
        self.roles = {"founder_consent": ("founder", authority["identity"]),
                      "personal_consent": ("owner", authority["allocation_accounts"]["founder"])}
        self.manifest_path = stage / (repository_distribution.MANIFEST if self.repository_release
                                      else "release-manifest.json")
        self.manifest_hash = sha256(read_bounded(self.manifest_path, codec.MAX_BYTES)).hexdigest()
        self.manifest = read(self.manifest_path)
        if self.repository_release:
            repository_distribution.verify_directory(stage, pins["source"], pins["tree"], self.manifest_hash,
                                                     identity=self.release_identity)
            package = self.admission / "founding-package"
            self.acceptance_path = package / financial_gate.FOUNDING_FILES["acceptance_record"]
            self.publication_policy = read(package / "publication-policy.json")
            self.repository_admission = read(package / repository_financial_admission.APPROVAL_FILE)
            if read(package / financial_gate.FOUNDING_REPOSITORY_FILES["repository_release_readback"]) != publication:
                raise ValueError("the immutable repository readback differs from the protected founding package")
            self.window = self._verify_repository_admission(publication, self.repository_admission["statement"]["issued_at"])
        else:
            self.acceptance_path = stage / "acceptance-record.json"
            self.window = production_release.verify(stage, pins["source"], pins["tree"], pins["publication_policy"],
                                                    software_only=self.release_first)
        if self.release_first:
            expected_publication = {"source": pins["source"], "tree": pins["tree"], "tag": self.release_identity.tag,
                                    "manifest_sha256": self.manifest_hash}
            if any(publication.get(name) != value for name, value in expected_publication.items()):
                raise ValueError("the immutable release differs from the enrolled founding software")
            if not self.repository_release:
                production_release._check_publication_time(publication, self.window)
        else:
            self.opening_runtimes = self._runtime_approvals()
        witness_keys = set()
        for mode in ("opening", "current"):
            enrolled = read(self.observation / (mode + "-witness-policy.json"))
            witness_keys.update(history.validate_policy(enrolled, pins[mode + "_witness"], self.chain.crypto))
            if not self.release_identity.legacy:
                history.require_dual_family_witnesses(enrolled)
            if enrolled["chain_id"] != self.chain.chain_id or (mode == "opening" and enrolled["minimum_height"] != 1):
                raise ValueError("the production witness policy does not cover the enrolled chain and opening block")
        history._check_capability_review_roles(self.chain.genesis, witness_keys)
        history._check_no_role_overlap(self.chain.state, witness_keys)
        self.witness_keys = witness_keys
        self.external_keys = witness_keys
        if self.opening_consents is not None or self.repository_release:
            publication_policy = self.publication_policy if self.repository_release else read(stage / "publication-policy.json")
            publication_keys = {key for signer in publication_policy["signers"].values() for key in signer.values()}
            if publication_keys & witness_keys:
                raise ValueError("publication and witnessing require separate enrolled keys")
            history._check_capability_review_roles(self.chain.genesis, publication_keys)
            history._check_no_role_overlap(self.chain.state, publication_keys)
            self.external_keys = publication_keys | witness_keys
        self.binding = {**pins, "genesis": self.chain.chain_id,
                        "ports": codec.digest("genesis-ceremony-ports", self.candidate["ports"])}
        if self.opening_consents is not None:
            self.binding["opening_consents"] = codec.digest("genesis-opening-consents", self.opening_consents)
        if self.repository_release:
            self.binding["repository_admission"] = codec.digest("genesis-repository-admission", self.repository_admission)
        if repository_scope is not None:
            self.binding["repository_release"] = repository_scope
        bound = self.journal / "binding.json"
        if (bound.exists() or bound.is_symlink()) and read(bound) != self.binding:
            raise ValueError("the retained ceremony is bound to a different authorized package")
        self.published = publication

    def _verify_repository_admission(self, publication, at_unix):
        return repository_financial_admission.verify(
            publication, read_bounded(self.acceptance_path, codec.MAX_BYTES), self.publication_policy,
            self.pins["publication_policy"], self.repository_admission, at_unix=at_unix, backend=self.chain.crypto,
            identity=self.release_identity,
        )

    def _runtime_approvals(self, commitments=None):
        scope = {"founding_package": self.admission / "founding-package", "commitments": commitments}
        opening = runtime_approvals(self.manifest_path, self.manifest, opening=True, **scope)
        continuing = runtime_approvals(self.manifest_path, self.manifest, **scope)
        if opening.keys() != self.chain.state["validators"].keys() or continuing.keys() != opening.keys():
            raise ValueError("the approved opening and restart readbacks must cover the enrolled validators")
        return opening

    def _preflight(self, at_unix):
        policy, scope = financial_admission_inputs(self.chain, self.admission, self.external_keys, at_unix)
        scope["other_keys"] = self.witness_keys if self.repository_release else self.external_keys
        if self.repository_scope is not None:
            scope.update(repository_release=self.repository_scope, repository_policy_pin=self.pins["publication_policy"])
        recorded = self.founding_review if self.founding_review is not None else read(self.admission / "founding-review.json")
        statement = recorded["statement"]
        if not statement["issued_at"] <= at_unix < statement["valid_until"]:
            raise AuthorizationClosed("the financial founding review is unavailable or expired")
        if self.repository_release and not self.window[0] <= at_unix < self.window[1]:
            raise AuthorizationClosed("the detached repository financial admission is closed")
        review = financial_gate.inspect_founding(self.chain, policy, recorded, at_unix=at_unix, **scope)
        if (review.review_id != self.pins["founding_review"] or review.release_sha != self.pins["source"]
                or review.topology_sha256 != self.readback["topology_sha256"]
                or review.continuity is None or not review.continuity.clears_founding):
            raise ValueError("the current independent chartered founding review has not cleared this session")
        manifest = read_bounded(self.manifest_path, codec.MAX_BYTES)
        if (sha256(manifest).hexdigest() != self.manifest_hash
                or review.commitments["release_manifest"] != financial_gate.document_commitment(manifest)):
            raise ValueError("the founding approval differs from the exact authorized publication inventory")
        if self.release_first:
            accepted = read_bounded(self.acceptance_path, codec.MAX_BYTES)
            if review.commitments["acceptance_record"] != financial_gate.document_commitment(accepted):
                raise ValueError("the founding approval differs from the exact software acceptance record")
            if not financial_gate.FOUNDING_RUNTIME_FILES.keys() <= review.commitments.keys():
                raise ValueError("the signed founding review must bind both per-seat runtime measurements")
            self.opening_runtimes = self._runtime_approvals(review.commitments)
        return policy, scope, recorded, review

    def _consents(self):
        base = self.opening_consents if self.opening_consents is not None else read(self.root / "opening-consents.json")
        if type(base) is not list or len(base) > 128:
            raise ValueError("expected a bounded list of enrolled opening consents")
        verified = {}
        for item in base:
            role = genesis_ceremony.verify_consent(self.chain, self.candidate, item)
            if self.opening_consents is not None and role in self.roles.values():
                raise ValueError("Founder and personal custody consents must use their distinct protected steps")
            if role in verified:
                raise ValueError("duplicate enrolled opening consent")
            verified[role] = item
        expected = genesis_ceremony.consent_roles(self.chain)
        if (expected - set(self.roles.values())) - verified.keys():
            raise ValueError("authenticated consents for other opening roles are outstanding")
        done = []
        for step, role in self.roles.items():
            saved = self.journal / (step + ".json")
            if saved.exists() or saved.is_symlink():
                item = read(saved)
                if genesis_ceremony.verify_consent(self.chain, self.candidate, item) != role:
                    raise ValueError("a retained consent belongs to a different role")
                if role in verified and verified[role] != item:
                    raise ValueError("different consents were provided for the same opening role")
                verified[role] = item
            if role in verified:
                done.append(step)
        return done, list(verified.values())

    def _seal(self, fragments, *, create=True):
        output = self.root / "sealed"
        if not output.exists() and not output.is_symlink():
            if not create:
                raise ValueError("the sealed production Genesis has not been retained")
            genesis_ceremony.seal(self.candidate, self.chain.chain_id, fragments, output)
            sync_directory(self.root)
        private_directory(output, "sealed Genesis directory must be private", create=False)
        genesis = read(output / "genesis.json")
        consents = read(output / "consents.json")
        if (genesis != self.candidate["genesis"] or consents["ports"] != self.candidate["ports"]
                or {codec.canonical(x) for x in consents["approvals"]} != {codec.canonical(x) for x in fragments}):
            raise ValueError("the retained seal differs from the authenticated opening consents")
        return founding_genesis_readback.verify(
            genesis, consents, self.proposal, self.review, self.pins["genesis_review"], self.topology,
            test_genesis=self.test_genesis, repository_release=self.repository_scope,
        )

    def _request(self, step, recorded, scope):
        if step in CONSENTS:
            role, signer = self.roles[step]
            statement = genesis_ceremony.statement(self.chain, self.candidate, role, signer)
            transcript = genesis_ceremony.DOMAIN + codec.canonical(statement)
            return {"statement": statement, "transcript_base64": b64encode(transcript).decode("ascii")}
        statement = recorded["statement"]
        message = {
            "continuity_adoption": pre_genesis_continuity.adoption_message,
            "constitution_adoption": financial_gate.constitution_message,
            "founder_activation": financial_gate.founder_activation_message,
        }[step](statement)
        return {"schema": founding_control.SIGNING_REQUEST, "decision": step, "review_id": scope.review_id,
                "authority_policy": self.readback["financial_authority"], "statement": statement,
                "transcript_base64": b64encode(message).decode("ascii")}

    def _verify_step(self, step, evidence, recorded, review, policy):
        if step in CONSENTS:
            if genesis_ceremony.verify_consent(self.chain, self.candidate, evidence) != self.roles[step]:
                raise ValueError("use the credential for the requested opening role")
            return
        if step == "sealed_review":
            if evidence != {"review": self.pins["genesis_review"]}:
                raise ValueError("continue from the exact sealed Genesis shown in the review")
            return
        _object(evidence, {"decision", "review_id", "signatures"}, "detached protected signature")
        if evidence["decision"] != step or evidence["review_id"] != review.review_id:
            raise ValueError("the returned signature is for a different decision or earlier review")
        request = self._request(step, recorded, review)
        self.chain._authorize(policy["founder"]["policy"], evidence["signatures"],
                              b64decode(request["transcript_base64"], validate=True),
                              self.chain.state["retired_families"], exclude_retired=True)

    def _opening_certificate(self, approval, published_at, now):
        seal_path = self.observation / "seals" / "00000001.json"
        checkpoint_path = self.observation / "opening-checkpoint.json"
        if not (seal_path.is_file() and checkpoint_path.is_file()):
            return None
        first = read(seal_path)
        bundle = read(checkpoint_path)
        observed_at = _integer(bundle["statement"]["issued_at"], 1, now, "opening witness time")
        first_witness = (read(self.observation / "opening-witness-policy.json"), self.pins["opening_witness"],
                         bundle)
        checkpoint, _ = financial_continuity.authenticate_opening(
            self.chain, first_witness, approval, block_id(first["native_block"]["body"]), at_unix=observed_at,
            require_dual_family=not self.release_identity.legacy,
        )
        if published_at > observed_at:
            raise ValueError("the immutable release postdates the authenticated opening witness")
        financial_continuity.check_opening_state(checkpoint, first)
        return first, checkpoint["issued_at"], first_witness

    def _assemble_commissioning(self, outbox, policy, scope, approval, first, first_witness):
        statement = financial_continuity.prepare(self.chain, first, policy, approval, first_witness=first_witness, **scope)
        retain(outbox / "commissioning-signing-request.json", commissioning_handoff.signing_request(statement))
        inbox = self.observation / "commissioning-signatures"
        if not (inbox.exists() or inbox.is_symlink()):
            return None
        private_directory(inbox, "the commissioning signature inbox must be private", create=False)
        fragments = []
        for authority in sorted(policy["authorities"]):
            path = inbox / (_identifier(authority, "commissioning authority") + ".json")
            if path.exists() or path.is_symlink():
                fragment = read(path)
                if _object(fragment, {"authority", "signatures"}, "commissioning response")["authority"] != authority:
                    raise ValueError("the commissioning response differs from its enrolled signer")
                fragments.append(fragment)
        return commissioning_handoff.assemble(self.chain, policy, statement, fragments, allow_incomplete=True)

    def _decisions(self, done, recorded, review, policy):
        approval = recorded.copy()
        for step in STEPS[len(CONSENTS):]:
            path = self.journal / (step + ".json")
            if not (path.exists() or path.is_symlink()):
                continue
            if step != next(key for key in STEPS if key not in done):
                raise ValueError("the ceremony journal contains a receipt out of sequence")
            value = read(path)
            self._verify_step(step, value, recorded, review, policy)
            if step in DECISIONS:
                approval[step] = value["signatures"]
            done.append(step)
        return approval

    def _publication_request(self, review):
        return {
            "repository": production_release.delivery.REPO,
            "workflow": "production-release.yml",
            "ref": "release/" + production_release.TAG,
            "inputs": {"approved_source": self.pins["source"], "artifact_id": str(self.pins["staged_artifact_id"]),
                       "artifact_sha256": self.pins["staged_artifact_sha256"]},
            "founding_review": review.review_id, "chain_id": self.chain.chain_id,
            "valid_until": min(review.valid_until, self.window[1]),
        }

    def _validator_initialization(self, review):
        inputs = {
            "genesis": self.root / "sealed" / "genesis.json",
            "genesis_possession": self.root / "sealed" / "consents.json",
            "topology": self.topology,
            "activation_policy": self.admission / "activation-policy.json",
            "activation_approval": self.admission / "activation-approval.json",
        }
        for key, filename in financial_gate.FOUNDING_RUNTIME_FILES.items():
            if key in review.commitments:
                inputs[key] = self.admission / "founding-package" / filename
        for capability in ("compute", "commerce"):
            if capability + "_admission" in self.chain.genesis:
                inputs[capability + "_admission"] = self.admission / (capability + "-admission.json")
        return {
            "schema": "sovereign.validator-initialization.v1",
            "chain_id": self.chain.chain_id, "source": self.pins["source"], "tree": self.pins["tree"],
            "founding_review": review.review_id, "valid_until": review.valid_until,
            "release": self.published, "manifest_sha256": self.manifest_hash, "opening_runtimes": self.opening_runtimes,
            "inputs": {name: {"path": path.relative_to(self.root).as_posix(),
                              "sha256": sha256(read_bounded(path, codec.MAX_BYTES)).hexdigest()}
                       for name, path in inputs.items()},
            "founding_package": (self.admission / "founding-package").relative_to(self.root).as_posix(),
            "founding_documents": review.commitments,
        }

    def publication_intent(self, now):
        """Rebuild the dispatch intent without any publication or initialization effects."""
        if self.release_first:
            raise ValueError("the software was published under its separate authorization")
        if self.opening_consents is None or not self.window[0] <= now < self.window[1]:
            raise AuthorizationClosed("the independently approved software publication window is closed")
        done, fragments = self._consents()
        policy, scope, recorded, review = self._preflight(now)
        approval = self._decisions(done, recorded, review, policy)
        if len(done) != len(STEPS):
            raise ValueError("publication requires all protected founding decisions")
        self._seal(fragments, create=False)
        financial_gate.verify_new_launch(self.chain, policy, approval, at_unix=now, **scope,
                                         continuity_pin=self.pins["founding_review"])
        intent = self._publication_request(review)
        if read(self.root / "handoff" / "publication-request.json") != intent:
            raise ValueError("the dispatch intent differs from the verified founding decisions")
        return intent

    def _browser_opening(self, outbox, review, inputs, now):
        try:
            request = browser_access.prepare(
                self.chain, inputs["policy"], inputs["receipt"], inputs["witness_policy"],
                inputs["witness_pin"], review, at_unix=now,
            )
            retain(outbox / "browser-opening-request.json", request)
            signed = self.journal / "browser_public_opening.json"
            if not signed.exists() and not signed.is_symlink():
                return {"request": codec.canonical(request).decode("ascii") + "\n"}
            profile, pin = browser_access.assemble(self.chain, request, read(signed), at_unix=now)
            retain(outbox / "sov-browser-profile.json", profile)
            retain(outbox / "sov-browser-profile-pin.json", pin)
            return {"profile": codec.canonical(profile).decode("ascii") + "\n", "pin": pin}
        except (ValueError, OSError, KeyError, TypeError):
            # A browser handoff is optional and cannot hold the native ceremony.
            return {"held": True}

    def _state(self, now, *, refresh=False):
        done, fragments = self._consents()
        receipt = self.observation / "commissioning-receipt.json"
        activation = self.admission / "activation-approval.json"
        complete_journal = len(done) == len(CONSENTS) and all(
            (self.journal / (step + ".json")).is_file() for step in STEPS[len(CONSENTS):]
        )
        resuming = complete_journal and (activation.is_file() or receipt.is_file() or now >= self.window[1])
        if self.published is None and (refresh or resuming):
            try:
                self.published = self.check_publication(self.stage, self.pins["source"], self.pins["tree"],
                                                        self.pins["publication_policy"])
            except (RuntimeError, OSError, SubprocessError) as error:
                raise ValueError("the authenticated release readback is unavailable") from error
        published_at = None
        if self.published is not None:
            published_at = datetime.fromisoformat(self.published["published_at"].replace("Z", "+00:00")).timestamp()
            if published_at > now:
                raise ValueError("the immutable release publication time is in the future on this workstation")
        observed_at = now
        opened = None
        have_receipt = self.published is not None and complete_journal and receipt.is_file()
        if have_receipt:
            # The actual receipt is authenticated below before it can advance a state.
            observed_at = financial_continuity.observation_time(read(receipt), now)
        elif self.published is not None and complete_journal and self.opening_consents is not None and activation.is_file():
            opened = self._opening_certificate(read(activation), published_at, now)
            if opened is not None:
                observed_at = opened[1]
        elif self.published is None and not self.window[0] <= now < self.window[1]:
            raise AuthorizationClosed("the independently approved software publication window is closed")
        policy, scope, recorded, review = self._preflight(observed_at)
        if self.founding_review is not None:
            retain(self.admission / "founding-review.json", recorded)
        retain(self.journal / "binding.json", self.binding)
        sealed = self._seal(fragments) if len(done) == len(CONSENTS) else None
        approval = self._decisions(done, recorded, review, policy)
        verified = None
        if len(done) == len(STEPS):
            verified = financial_gate.verify_new_launch(self.chain, policy, approval, at_unix=observed_at, **scope,
                                                       continuity_pin=self.pins["founding_review"])
            if self.published is not None:
                if not have_receipt and opened is None:
                    retain(activation, approval)
                elif codec.canonical(read(activation)) != codec.canonical(approval):
                    raise ValueError("the commissioned approval differs from the retained ceremony decisions")
            if self.opening_consents is not None:
                outbox = private_directory(self.root / "handoff", "the authenticated Genesis handoff must be private")
                if not self.release_first:
                    retain(outbox / "publication-request.json", self._publication_request(review))
                if self.published is not None:
                    retain(outbox / "commissioning-request.json", {
                        "chain_id": self.chain.chain_id, "approval": verified.approval_id,
                        "release": self.published, "valid_until": review.valid_until,
                    })
                    retain(outbox / "validator-initialization.json", self._validator_initialization(review))
                    if opened is not None:
                        assembled = self._assemble_commissioning(
                            outbox, policy, scope | {"at_unix": observed_at}, approval, opened[0], opened[2],
                        )
                        if assembled is not None:
                            retain(receipt, assembled)
                            have_receipt = True

        observed = None
        browser = None
        if have_receipt and ((self.observation / "current-checkpoint.json").is_file() or self.opening_consents is None):
            anchor = self.journal / "observation-anchor.json"
            previous = read(anchor) if anchor.exists() or anchor.is_symlink() else None
            inputs = financial_continuity.witnessed_inputs(
                self.chain, self.admission, self.observation, at_unix=now, opening_witness_pin=self.pins["opening_witness"],
                witness_pin=self.pins["current_witness"], previous_checkpoint=previous,
                repository_release=self.repository_scope, repository_policy_pin=self.pins["publication_policy"]
                if self.repository_scope is not None else None,
            )
            if codec.canonical(inputs["approval"]) != codec.canonical(approval):
                raise ValueError("the commissioned approval differs from the retained ceremony decisions")
            observed = financial_continuity.observe(self.chain, **inputs)
            if observed["approval_id"] != verified.approval_id:
                raise ValueError("the first-block observation is for another founding approval")
            if published_at > observed["opening_witness_time"]:
                raise ValueError("the immutable release postdates the authenticated opening witness")
            wallet.write_json(anchor, observed["checkpoint_anchor"], replace=True)
            if self.opening_consents is not None:
                public_review = {
                    "schema": "sovereign.public-opening-review.v1",
                    "source": self.pins["source"], "tree": self.pins["tree"], "chain_id": observed["chain_id"],
                    "founding_review": review.review_id, "founding_approval": observed["approval_id"],
                    "release": self.published, "first_block": observed["first_block"],
                    "opening_witness": observed["opening_witness_pin"], "observed_at": observed["commissioned_at"],
                    "opening_supply_atoms": self.readback["opening_supply_atoms"],
                    "opening_state": self.readback["genesis_state"], "founding_documents": review.commitments,
                }
                retain(outbox / "public-opening-review.json", public_review)
                if self.release_first:
                    browser = self._browser_opening(outbox, public_review, inputs, now)

        step = next((key for key in STEPS if key not in done), None)
        request = self._request(step, recorded, review) if step and step != "sealed_review" else None
        readback = sealed or self.readback
        mandates = {role: mandate | {"terms": mandate["terms"] | {
            field: str(mandate["terms"][field]) for field in ("total_atoms", "per_payment_atoms")
        }} for role, mandate in readback["reserve_mandates"].items()}
        return {
            "milestone": "commissioned" if observed else "awaiting_commissioning" if verified and self.published
                         else "awaiting_publication" if verified else "ready",
            "completed": done, "step": step,
            "request": codec.canonical(request).decode("utf-8") + "\n" if request is not None else None,
            "source": self.pins["source"], "tree": self.pins["tree"], "staging_run": self.stage_run,
            "readback": readback | {"reserve_mandates": mandates}, "review": asdict(review), "publication": self.published,
            "verified_at": now, "founding_valid_until": review.valid_until, "publication_window": list(self.window),
            "constitution": founding_control._retained_text(self.admission, asdict(review), "constitution"),
            "charter": founding_control._retained_text(self.admission, asdict(review), pre_genesis_continuity.CHARTER),
            "decisions": asdict(verified.founding_decisions) if verified else None, "observation": observed,
            "browser_access": browser,
        }

    def state(self):
        return self._state(int(self.clock()))

    def submit(self, step, evidence):
        if step == "browser_public_opening":
            now = int(self.clock())
            current = self._state(now)
            option = current.get("browser_access")
            if not option or option.get("held"):
                raise ValueError("the witnessed browser-opening request is not available")
            request = read(self.root / "handoff" / "browser-opening-request.json")
            browser_access.assemble(self.chain, request, evidence, at_unix=now)
            retain(self.journal / "browser_public_opening.json", evidence)
            return self._state(now)
        if step not in STEPS:
            raise ValueError("unknown founding ceremony step")
        now = int(self.clock())
        current = self._state(now)
        record = self.journal / (step + ".json")
        if step in current["completed"]:
            if not record.is_file() or codec.canonical(read(record)) != codec.canonical(evidence):
                raise ValueError("this step has already been authenticated")
            return current
        if step != current["step"]:
            raise ValueError("complete the current protected step first")
        policy, _, recorded, review = self._preflight(now)
        self._verify_step(step, evidence, recorded, review, policy)
        retain(record, evidence)
        return self._state(now)

    def refresh_publication(self):
        return self._state(int(self.clock()), refresh=True)

