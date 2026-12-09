"""Prepare and retain the exact software publication request and signed archive."""

from contextlib import contextmanager
from hashlib import sha256
import os
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from zipfile import ZipFile

from cryptogenesis import codec, ledger, wallet
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet_storage import private_directory, sync_directory
from cryptogenesis.wallet_update import _mirror

from . import founding_session, production_release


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


class SoftwarePreparation:
    """Reusable assembly on the release operations host or in a retained legacy ceremony."""

    def __init__(self, root, identity, clock):
        self.root = root
        self.inbox = root / "intake"
        self.identity = identity
        self.clock = clock
        self.software_request = None

    def prepare(self):
        """Generate the exact publication request and a quorum-signed public staging archive."""
        config = self.inbox / "release-inputs.json"
        if not config.exists():
            return
        private_directory(self.inbox, "the software publication intake must be private", create=False)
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
