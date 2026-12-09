"""Dispatch the exact protected release workflows from an enrolled operations host."""

from argparse import ArgumentParser
from hashlib import sha256
import os
from pathlib import Path
import re
from shutil import copyfileobj
import stat
from subprocess import SubprocessError
from tempfile import TemporaryDirectory
from time import sleep, time
from urllib.parse import quote, urlsplit

from cryptogenesis import codec
from cryptogenesis.ledger import _integer, _object
from cryptogenesis.wallet_storage import private_directory, private_lock, regular_fd, sync_directory
from cryptogenesis.wallet_update import _mirror

from . import founding_session as founding, production_release as release
from .production_preparation import SoftwarePreparation


ENVIRONMENT = "sovereign-production-publication"
REF = "release/" + release.TAG
STAGE = "production-stage.yml"
PUBLISH = "production-release.yml"
SHA256 = re.compile(r"[a-f0-9]{64}")
GIT_SHA = re.compile(r"[a-f0-9]{40}")


def _dispatch(workflow, inputs):
    payload = {"ref": REF, "inputs": inputs, "return_run_details": True}
    try:
        result = release.delivery.gh(
            "api", "--hostname", "github.com", "-X", "POST",
            "-H", "X-GitHub-Api-Version: 2026-03-10",
            f"repos/{release.delivery.REPO}/actions/workflows/{workflow}/dispatches",
            "--input", "-", input=codec.canonical(payload), capture_output=True, timeout=45,
        )
    except (OSError, SubprocessError):
        return None
    if not result.stdout.strip():
        return None
    return release.delivery.positive_id(codec.loads(result.stdout)["workflow_run_id"])


def _title(workflow, inputs):
    if workflow == STAGE:
        return "Stage SOVEREIGN " + inputs["archive_sha256"]
    return ("Publish SOVEREIGN " + inputs["artifact_id"] + " " + inputs["artifact_sha256"]
            + (" " + inputs["ceremony_valid_until"] if "ceremony_valid_until" in inputs else ""))


class ReleaseOperation:
    """A separate, scoped release operation. Every mutation follows a retained intent."""

    def __init__(self, root, source, tree, public_directory, *, api=release.delivery.api, dispatch=_dispatch,
                 receive=release._receive, clock=time, software_only=False, fetch_published=release.fetch_published):
        if any(type(value) is not str or not GIT_SHA.fullmatch(value) for value in (source, tree)):
            raise ValueError("release operations must use the exact enrolled source and tree")
        self.root = private_directory(root, "the protected ceremony workspace must be private", create=False)
        self.public = Path(public_directory)
        if self.public.is_symlink() or not self.public.is_dir():
            raise ValueError("the approved HTTPS publication directory must exist")
        self.identity = {"source": source, "tree": tree}
        self.intake = self.root / "intake"
        self.workspace = self.root / "genesis-package"
        self.state = private_directory(self.root / "release-operation", "the release operation journal must be private")
        self.api = api
        self.dispatch = dispatch
        self.receive = receive
        self.clock = clock
        self.served = None
        self.verified_publish = None
        self.software_only = software_only
        self.preparation = SoftwarePreparation(self.root, self.identity, clock)
        self.fetch_published = fetch_published
        self.software_receipt = None

    def _environment(self):
        enrollment = self.api(f"environments/{ENVIRONMENT}", optional=True)
        if enrollment is None or enrollment.get("name") != ENVIRONMENT or not any(
            rule["type"] == "required_reviewers" and rule.get("prevent_self_review") is True and rule.get("reviewers")
            for rule in enrollment.get("protection_rules", [])
        ):
            raise ValueError("production dispatch requires the enrolled environment with independent deployment approval")
        endpoint = f"environments/{ENVIRONMENT}/variables/"
        policy = self.api(endpoint + "SOVEREIGN_PUBLICATION_POLICY_PIN")["value"]
        origin = _mirror(self.api(endpoint + "SOVEREIGN_PUBLIC_STAGING_ORIGIN")["value"])
        if urlsplit(origin).path != "/":
            raise ValueError("the enrolled staging endpoint must be an HTTPS origin")
        target = self.api("git/ref/heads/" + REF)["object"]
        if (target["type"], target["sha"]) != ("commit", self.identity["source"]):
            raise ValueError("the protected branch differs from the enrolled release revision")
        commit = self.api("git/commits/" + self.identity["source"])
        if commit["tree"]["sha"] != self.identity["tree"]:
            raise ValueError("the protected branch differs from the enrolled Git tree")
        comparison = self.api(f"compare/{self.identity['source']}...main")
        if comparison["merge_base_commit"]["sha"] != self.identity["source"]:
            raise ValueError("the enrolled release source is outside canonical main history")
        return release.delivery.positive_id(enrollment["id"]), policy, origin

    def _matches(self, run, workflow, title):
        return (run.get("event") == "workflow_dispatch" and run.get("head_branch") == REF
                and run.get("head_sha") == self.identity["source"] and run.get("display_title", "").rstrip() == title
                and run.get("path") == ".github/workflows/" + workflow
                and all(run.get(field, {}).get("full_name") == release.delivery.REPO
                        for field in ("repository", "head_repository")))

    def _run(self, workflow, inputs, *, observe_only=False):
        intent = {"workflow": workflow, "ref": REF, "inputs": inputs}
        key = sha256(codec.canonical(intent)).hexdigest()
        intent_path = self.state / (key + "-intent.json")
        receipt_path = self.state / (key + "-run.json")
        title = _title(workflow, inputs)
        if receipt_path.exists():
            run_id = release.delivery.positive_id(founding.read(receipt_path))
        else:
            branch = quote(REF, safe="")
            page = self.api(f"actions/workflows/{workflow}/runs?branch={branch}&event=workflow_dispatch"
                            f"&head_sha={self.identity['source']}&per_page=100")
            matches = [run for run in page["workflow_runs"] if self._matches(run, workflow, title)]
            if len(matches) > 1:
                raise ValueError("more than one authenticated workflow run matches the release intent")
            if matches:
                run_id = release.delivery.positive_id(matches[0]["id"])
            elif observe_only or intent_path.exists():
                # A network failure may have occurred after GitHub accepted the request.
                return None
            else:
                founding.retain(intent_path, intent)
                run_id = self.dispatch(workflow, inputs)
                if run_id is None:
                    return None
            founding.retain(receipt_path, run_id)
        run = self.api(f"actions/runs/{run_id}", optional=True)
        if run is not None and (run["id"] != run_id or not self._matches(run, workflow, title)):
            raise ValueError("the authenticated workflow run differs from the exact dispatch intent")
        return run

    def _environment_approval(self, run, environment):
        initiators = {run[field]["id"] for field in ("actor", "triggering_actor")}
        reviews = self.api(f"actions/runs/{run['id']}/approvals")
        approvers = sorted({review["user"]["id"] for review in reviews
                            if review.get("state") == "approved" and type(review["user"]["id"]) is int
                            and review["user"]["id"] not in initiators
                            and any(entry["id"] == environment and entry["name"] == ENVIRONMENT
                                    for entry in review["environments"])})
        if not approvers:
            raise ValueError("the completed workflow lacks an independent enrolled deployment approval")
        return approvers

    def _stage_request(self, now):
        outbox = self.root / "software-handoff"
        if not outbox.is_dir():
            return None
        private_directory(outbox, "the software handoff must be private", create=False)
        requests = []
        for directory in outbox.iterdir():
            if not SHA256.fullmatch(directory.name) or not (directory / "stage-request.json").is_file():
                continue
            private_directory(directory, "the signed software generation must be private", create=False)
            request = _object(founding.read(directory / "stage-request.json"),
                              {"repository", "workflow", "ref", "inputs", "valid_until"}, "release staging request")
            inputs = _object(request["inputs"], {"approved_source", "archive_url", "archive_sha256"}, "staging inputs")
            if _integer(request["valid_until"], 1, label="publication expiry") <= now:
                continue
            if (request["repository"], request["workflow"], request["ref"], inputs["approved_source"]) != (
                release.delivery.REPO, STAGE, REF, self.identity["source"],
            ):
                raise ValueError("staging handoff differs from the enrolled release operation")
            if type(inputs["archive_sha256"]) is not str or not SHA256.fullmatch(inputs["archive_sha256"]):
                raise ValueError("staging handoff must name the exact archive bytes")
            requests.append((directory, request))
        if len(requests) > 1:
            raise ValueError("more than one unexpired signed software archive could be staged")
        return requests[0] if requests else None

    def _serve_archive(self, directory, request, policy, origin, now):
        name = release.TAG + "-" + directory.name + ".zip"
        inputs = request["inputs"]
        if inputs["archive_url"] != origin + name:
            raise ValueError("the staging handoff differs from the independently enrolled HTTPS origin")
        digest = inputs["archive_sha256"]
        dest = self.public / name
        if dest.exists() or dest.is_symlink():
            with os.fdopen(regular_fd(dest), "rb") as stream:
                if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode) or release.file_digest(stream, "sha256").hexdigest() != digest:
                    raise ValueError("the existing staged public archive has different bytes")
        with TemporaryDirectory(dir=self.public) as temporary:
            archive = Path(temporary) / name
            with os.fdopen(regular_fd(directory / name), "rb") as source, archive.open("xb") as output:
                if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                    raise ValueError("the signed software archive must be a regular file")
                copyfileobj(source, output)
                output.flush()
                os.fsync(output.fileno())
            if release.delivery.checksum(archive) != digest:
                raise ValueError("the public staging archive differs from the exact signed delivery")
            package = archive.parent / "verify"
            release.unpack_delivery(archive, package)
            issued, expiry = release.verify(package, self.identity["source"], self.identity["tree"], policy,
                                            software_only=self.software_only)
            if not issued <= now < expiry or request["valid_until"] != expiry:
                raise ValueError("the stage request is outside its signed publication authorization")
            if not dest.exists():
                archive.chmod(0o644)
                os.link(archive, dest)
                sync_directory(self.public)

    def _stage_asset(self, run, environment):
        approvers = self._environment_approval(run, environment)
        payload = self.api(f"actions/runs/{run['id']}/artifacts?per_page=100")
        active = [row for row in payload["artifacts"] if row["name"] == release.ARTIFACT and row["expired"] is False]
        if len(active) != 1:
            raise ValueError("the protected stage must produce one current authenticated delivery artifact")
        artifact = active[0]
        artifact_id = release.delivery.positive_id(artifact["id"])
        digest = artifact["digest"]
        if type(digest) is not str or not digest.startswith("sha256:") or not SHA256.fullmatch(digest[7:]):
            raise ValueError("the stage artifact has no authenticated SHA-256 digest")
        return approvers, artifact_id, digest[7:]

    def _verify_stage(self, run, artifact_id, digest, policy, now):
        with TemporaryDirectory(dir=self.state) as temporary:
            package = Path(temporary) / "stage"
            source, tree = self.identity["source"], self.identity["tree"]
            if self.receive(artifact_id, digest, source, package) != run["id"]:
                raise ValueError("the delivery artifact belongs to a different protected stage run")
            issued, expiry = release.verify(package, source, tree, policy, software_only=self.software_only)
            if not issued <= now < expiry:
                raise ValueError("the staged software approval is closed")

    def _retain_stage_approval(self, run, environment, approvers, artifact_id, digest):
        founding.retain(self.state / f"stage-{run['id']}-approval.json", {
            "run_id": run["id"], "environment_id": environment, "reviewers": approvers,
            "source": self.identity["source"], "artifact_id": artifact_id, "artifact_sha256": digest,
        })

    def _record_stage(self, run, environment, policy, now):
        approvers, artifact_id, digest = self._stage_asset(run, environment)
        independent = self.intake / "genesis-pins.json"
        if not independent.is_file():
            return "awaiting_independent_genesis_pins"
        pins = founding.stage_enrollment({
            **_object(founding.read(independent), founding.STAGE_PINS - {"staged_artifact_id", "staged_artifact_sha256"},
                      "independently enrolled Genesis pins"),
            "staged_artifact_id": artifact_id, "staged_artifact_sha256": digest,
        })
        if any(pins[key] != value for key, value in self.identity.items()) or pins["publication_policy"] != policy:
            raise ValueError("the published stage differs from the independently enrolled source or policy")
        self._verify_stage(run, artifact_id, digest, policy, now)
        self._retain_stage_approval(run, environment, approvers, artifact_id, digest)
        founding.retain(self.intake / "stage-pins.json", pins)
        return "stage_verified"

    def _publish(self, environment, policy, now):
        path = self.workspace / "handoff" / "publication-request.json"
        if not path.is_file():
            return "awaiting_founder_decisions"
        proposed = founding.read(path)
        current = self.api("releases/tags/" + release.TAG, optional=True)
        if current is not None and current.get("draft") is False:
            inputs = {**proposed["inputs"], "ceremony_valid_until": str(proposed["valid_until"])}
            known = self._run(PUBLISH, inputs, observe_only=True)
            if known is not None:
                return self._publication_status(known, environment)
            return "awaiting_immutable_release_verification"
        if self.verified_publish is not None and self.verified_publish[:3] == (environment, policy, proposed):
            return self._publication_status(self._run(PUBLISH, self.verified_publish[3], observe_only=True), environment)
        continuation = _object(founding.read(self.workspace / "continuation.json"), {"pins", "attempt"},
                               "retained ceremony continuation")
        pins = founding.validate_enrollment(continuation["pins"])
        if any(pins[key] != value for key, value in self.identity.items()) or pins["publication_policy"] != policy:
            raise ValueError("the retained decision session differs from the enrolled release operation")
        if type(continuation["attempt"]) is not str or not SHA256.fullmatch(continuation["attempt"]):
            raise ValueError("invalid retained financial review generation")
        attempt = self.workspace / "review-attempts" / continuation["attempt"]
        with TemporaryDirectory(dir=self.state) as temporary:
            stage = Path(temporary) / "stage"
            run_id = self.receive(pins["staged_artifact_id"], pins["staged_artifact_sha256"], pins["source"], stage)
            self._environment_approval(self.api(f"actions/runs/{run_id}"), environment)
            verifier = founding.FoundingSession(
                self.workspace, pins, stage, run_id, admission=attempt, observation=self.intake / "observation",
                opening_consents=founding.read(attempt / "opening-consents.json"),
                founding_review=founding.read(attempt / "founding-review.json"),
            )
            intent = verifier.publication_intent(now)
        if int(self.clock()) >= intent["valid_until"]:
            raise founding.AuthorizationClosed("the verified publication intent has expired")
        inputs = {**intent["inputs"], "ceremony_valid_until": str(intent["valid_until"])}
        run = self._run(PUBLISH, inputs)
        self.verified_publish = environment, policy, intent, inputs
        return self._publication_status(run, environment)

    def _publication_status(self, run, environment):
        if run is not None and run["status"] == "completed":
            if run["conclusion"] != "success":
                raise ValueError("the protected publication run did not complete successfully")
            approvers = self._environment_approval(run, environment)
            founding.retain(self.state / f"publication-{run['id']}-approval.json", {
                "run_id": run["id"], "environment_id": environment, "reviewers": approvers,
                "source": self.identity["source"],
            })
        return "awaiting_immutable_release_verification" if run and run["conclusion"] == "success" else "publication_pending"

    def _stage(self, generation, policy, origin, now):
        directory, request = generation
        if self.served != (directory, request, policy, origin):
            self._serve_archive(directory, request, policy, origin, now)
            self.served = directory, request, policy, origin
        if int(self.clock()) >= request["valid_until"]:
            raise founding.AuthorizationClosed("the verified stage request has expired")
        run = self._run(STAGE, request["inputs"])
        if run is None or run["status"] != "completed":
            return None
        if run["conclusion"] != "success":
            raise ValueError("the protected staging run did not complete successfully")
        return run

    def _advance_software(self, now):
        current = self.api("releases/tags/" + release.TAG, optional=True)
        if current is not None and current.get("draft") is False:
            environment, policy, _ = self._environment()
            if self.verified_publish is not None and self.verified_publish[:2] == (environment, policy):
                run = self._run(PUBLISH, self.verified_publish[2], observe_only=True)
                if run is not None and self._publication_status(run, environment) == "publication_pending":
                    return "publication_pending"
            if self.software_receipt != (policy, current["id"]):
                with TemporaryDirectory(dir=self.state) as temporary:
                    receipt = self.fetch_published(
                        self.identity["source"], self.identity["tree"], policy, Path(temporary) / "software",
                    )
                if receipt is None:
                    return "awaiting_immutable_release_verification"
                if receipt["id"] != current["id"]:
                    raise ValueError("the public release readback differs from the recognized release ID")
                founding.retain(self.state / "software-release.json", receipt)
                self.software_receipt = policy, current["id"]
            return "software_released"
        generation = self._stage_request(now)
        if generation is None:
            self.preparation.prepare()
            generation = self._stage_request(now)
        if generation is None:
            return "awaiting_approved_software"
        environment, policy, origin = self._environment()
        run = self._stage(generation, policy, origin, now)
        if run is None:
            return "stage_pending"
        approvers, artifact_id, digest = self._stage_asset(run, environment)
        inputs = {"approved_source": self.identity["source"], "artifact_id": str(artifact_id),
                  "artifact_sha256": digest}
        if self.verified_publish != (environment, policy, inputs):
            self._verify_stage(run, artifact_id, digest, policy, int(self.clock()))
            self._retain_stage_approval(run, environment, approvers, artifact_id, digest)
            self.verified_publish = environment, policy, inputs
        if int(self.clock()) >= generation[1]["valid_until"]:
            raise founding.AuthorizationClosed("the verified publication intent has expired")
        return self._publication_status(self._run(PUBLISH, inputs), environment)

    def advance(self):
        """Run one safe transition. The enrolled operations host can call it repeatedly."""
        with private_lock(self.state / "operation.lock"):
            now = int(self.clock())
            if self.software_only:
                return self._advance_software(now)
            marker = self.root / "ceremony.json"
            if not marker.is_file():
                return "awaiting_ceremony"
            ceremony = founding.read(marker)
            if any(ceremony[key] != value for key, value in self.identity.items()):
                raise ValueError("the ceremony differs from the enrolled release operation")
            if (self.intake / "stage-pins.json").is_file() or (self.workspace / "continuation.json").is_file():
                environment, policy, _ = self._environment()
                return self._publish(environment, policy, now)
            generation = self._stage_request(now)
            if generation is None:
                return "awaiting_approved_software"
            environment, policy, origin = self._environment()
            run = self._stage(generation, policy, origin, now)
            return "stage_pending" if run is None else self._record_stage(run, environment, policy, int(self.clock()))


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--tree", required=True)
    parser.add_argument("--public-directory", type=Path, required=True)
    parser.add_argument("--watch", action="store_true", help="watch for software approvals and authenticated workflow receipts")
    parser.add_argument("--legacy-ceremony", action="store_true", help="resume a retained ceremony-coupled release operation")
    args = parser.parse_args(argv)
    try:
        if not os.environ.get("GH_TOKEN") or os.environ.get("GH_HOST", "github.com") != "github.com":
            raise ValueError("the release service requires its enrolled GitHub repository credential")
        service = ReleaseOperation(args.workspace, args.source, args.tree, args.public_directory,
                                   software_only=not args.legacy_ceremony)
        previous = None
        while True:
            try:
                status = service.advance()
            except (OSError, KeyError, RuntimeError, ValueError, SubprocessError) as error:
                if not args.watch:
                    raise
                status = f"held: {error}"
            if status != previous:
                print(status, flush=True)
                previous = status
            if not args.watch:
                break
            sleep(15)
    except KeyboardInterrupt:
        return
    except (OSError, KeyError, RuntimeError, ValueError, SubprocessError) as error:
        parser.exit(2, f"Genesis release operation held. {error}\n")


if __name__ == "__main__":
    main()
