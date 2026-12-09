"""Collect and verify the chartered Genesis decisions in the enrolled local workspace."""

from base64 import b64decode, b64encode
from dataclasses import asdict
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import re
from subprocess import SubprocessError
from time import time

from cryptogenesis import codec, financial_gate, genesis_ceremony, history, pre_genesis_continuity, wallet
from cryptogenesis.ledger import _object
from cryptogenesis.monetary_activity import financial_admission_inputs
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet_storage import private_directory, sync_directory

from . import financial_continuity, founding_control, founding_genesis_readback, production_release
from .deployment_runtime import approvals as runtime_approvals


CONSENTS = ("founder_consent", "personal_consent")
DECISIONS = ("continuity_adoption", "constitution_adoption", "founder_activation")
STEPS = (*CONSENTS, "sealed_review", *DECISIONS)


def read(path):
    return codec.loads(read_bounded(path, codec.MAX_BYTES))


def retain(path, value):
    """A retry can recover the same signed bytes. A conflicting replay must stop."""
    try:
        wallet.write_json(path, value)
    except FileExistsError:
        if codec.canonical(read(path)) != codec.canonical(value):
            raise ValueError("a different receipt has already been retained for this step") from None


def enrollment(path):
    pins = _object(read(path), {"source", "tree", "genesis_review", "founding_review", "publication_policy",
                                "staged_artifact_id", "staged_artifact_sha256", "opening_witness", "current_witness"},
                   "independently enrolled launch pins")
    for name in ("source", "tree"):
        if type(pins[name]) is not str or not re.fullmatch(r"[0-9a-f]{40}", pins[name]):
            raise ValueError("the launch pins must name an exact source and tree")
    for name in ("genesis_review", "founding_review", "publication_policy", "opening_witness", "current_witness"):
        history._commitment(pins[name], name)
    production_release.delivery.positive_id(pins["staged_artifact_id"])
    if type(pins["staged_artifact_sha256"]) is not str or not re.fullmatch(r"[0-9a-f]{64}", pins["staged_artifact_sha256"]):
        raise ValueError("the launch pins must name the authenticated staging archive digest")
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

    def __init__(self, workspace, pins, stage, stage_run, *, clock=time,
                 published_verifier=production_release.verify_published):
        self.root = private_directory(workspace, "the Genesis workspace must be owned by its operator", create=False)
        self.pins = pins
        self.stage = stage
        self.stage_run = stage_run
        self.clock = clock
        self.check_publication = published_verifier

        self.admission = private_directory(self.root / "admission", "financial admission must be private", create=False)
        self.journal = private_directory(self.root / "decisions", "the Genesis receipt journal must be private")
        self.observation = private_directory(self.root / "observation", "the production witness inbox must be private",
                                             create=False)
        self.candidate = read(self.root / "candidate.json")
        self.proposal = read(self.root / "proposal.json")
        self.test_genesis = read(self.root / "test-genesis.json")
        self.review = read(self.root / "genesis-review.json")
        self.topology = self.root / "topology.json"
        genesis = self.candidate["genesis"]
        self.chain, self.readback = founding_genesis_readback.review_candidate(
            genesis, self.proposal, self.review, pins["genesis_review"], self.topology,
            test_genesis=self.test_genesis,
        )
        if self.readback["reviewed_source"] != pins["source"]:
            raise ValueError("the independently reviewed Genesis and staged software use different sources")
        genesis_ceremony.inspect(self.candidate, self.chain.chain_id)
        authority = self.readback["founder_authority"]
        self.roles = {"founder_consent": ("founder", authority["identity"]),
                      "personal_consent": ("owner", authority["allocation_accounts"]["founder"])}
        self.manifest_path = stage / "release-manifest.json"
        self.manifest_hash = sha256(read_bounded(self.manifest_path, codec.MAX_BYTES)).hexdigest()
        self.window = production_release.verify(stage, pins["source"], pins["tree"], pins["publication_policy"])
        manifest = read(self.manifest_path)
        seats = self.chain.state["validators"].keys()
        if (runtime_approvals(self.manifest_path, manifest, opening=True).keys() != seats
                or runtime_approvals(self.manifest_path, manifest).keys() != seats):
            raise ValueError("the signed stage must include opening and restart readbacks for the enrolled validators")
        witness_keys = set()
        for mode in ("opening", "current"):
            enrolled = read(self.observation / (mode + "-witness-policy.json"))
            witness_keys.update(history.validate_policy(enrolled, pins[mode + "_witness"], self.chain.crypto))
            if enrolled["chain_id"] != self.chain.chain_id or (mode == "opening" and enrolled["minimum_height"] != 1):
                raise ValueError("the production witness policy does not cover the enrolled chain and opening block")
        history._check_capability_review_roles(self.chain.genesis, witness_keys)
        history._check_no_role_overlap(self.chain.state, witness_keys)
        self.witness_keys = witness_keys
        retain(self.journal / "binding.json", {**pins, "genesis": self.chain.chain_id,
                                              "ports": codec.digest("genesis-ceremony-ports", self.candidate["ports"])})
        self.published = None

    def _preflight(self, at_unix):
        policy, scope = financial_admission_inputs(self.chain, self.admission, self.witness_keys, at_unix)
        scope["other_keys"] = self.witness_keys
        recorded = read(self.admission / "founding-review.json")
        review = financial_gate.inspect_founding(self.chain, policy, recorded, at_unix=at_unix, **scope)
        if (review.review_id != self.pins["founding_review"] or review.release_sha != self.pins["source"]
                or review.topology_sha256 != self.readback["topology_sha256"]
                or review.continuity is None or not review.continuity.clears_founding):
            raise ValueError("the current independent chartered founding review has not cleared this session")
        manifest = read_bounded(self.manifest_path, codec.MAX_BYTES)
        if (sha256(manifest).hexdigest() != self.manifest_hash
                or review.commitments["release_manifest"] != financial_gate.document_commitment(manifest)):
            raise ValueError("the founding approval differs from the exact authorized publication inventory")
        return policy, scope, recorded, review

    def _consents(self):
        base = read(self.root / "opening-consents.json")
        if type(base) is not list or len(base) > 128:
            raise ValueError("expected a bounded list of enrolled opening consents")
        verified = {}
        for item in base:
            role = genesis_ceremony.verify_consent(self.chain, self.candidate, item)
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

    def _seal(self, fragments):
        output = self.root / "sealed"
        if not output.exists() and not output.is_symlink():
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
            test_genesis=self.test_genesis,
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

    def _state(self, now, *, refresh=False):
        done, fragments = self._consents()
        receipt = self.observation / "commissioning-receipt.json"
        complete_journal = len(done) == len(CONSENTS) and all(
            (self.journal / (step + ".json")).is_file() for step in STEPS[len(CONSENTS):]
        )
        resuming = complete_journal and (receipt.is_file() or now >= self.window[1])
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
        observing = self.published is not None and complete_journal and receipt.is_file()
        if observing:
            # The actual receipt is authenticated below before it can advance a state.
            observed_at = financial_continuity.observation_time(read(receipt), now)
        elif self.published is None and not self.window[0] <= now < self.window[1]:
            raise ValueError("the independently approved software publication window is closed")
        policy, scope, recorded, review = self._preflight(observed_at)
        sealed = self._seal(fragments) if len(done) == len(CONSENTS) else None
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
        verified = None
        if len(done) == len(STEPS):
            verified = financial_gate.verify_new_launch(self.chain, policy, approval, at_unix=observed_at, **scope,
                                                       continuity_pin=self.pins["founding_review"])
            if self.published is not None and not observing:
                retain(self.admission / "activation-approval.json", approval)

        observed = None
        if observing:
            anchor = self.journal / "observation-anchor.json"
            previous = read(anchor) if anchor.exists() or anchor.is_symlink() else None
            inputs = financial_continuity.witnessed_inputs(
                self.chain, self.admission, self.observation, at_unix=now, opening_witness_pin=self.pins["opening_witness"],
                witness_pin=self.pins["current_witness"], previous_checkpoint=previous,
            )
            if codec.canonical(inputs["approval"]) != codec.canonical(approval):
                raise ValueError("the commissioned approval differs from the retained ceremony decisions")
            observed = financial_continuity.observe(self.chain, **inputs)
            if observed["approval_id"] != verified.approval_id:
                raise ValueError("the first-block observation is for another founding approval")
            if published_at > observed["opening_witness_time"]:
                raise ValueError("the immutable release postdates the authenticated opening witness")
            wallet.write_json(anchor, observed["checkpoint_anchor"], replace=True)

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
        }

    def state(self):
        return self._state(int(self.clock()))

    def submit(self, step, evidence):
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

