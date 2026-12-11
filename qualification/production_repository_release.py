"""Publish the attested software-only profile through the protected repository workflow."""

from argparse import ArgumentParser
import json
import os
from pathlib import Path
import re

from cryptogenesis import codec
from cryptogenesis.research_storage import read_bounded

from . import founding_bootstrap, production_release as legacy, repository_distribution as profile
from . import repository_release_quorum
from .repository_release_identity import LEGACY_IDENTITY, RepositoryReleaseIdentity


D = legacy.delivery
ENVIRONMENT = "sovereign-production-publication"
BRANCH = LEGACY_IDENTITY.branch
WORKFLOW_REF = profile.WORKFLOW + "@refs/heads/" + BRANCH


def _source(approved_source, *, identity):
    D.checked(os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
              and os.environ.get("GITHUB_WORKFLOW_REF") == profile.WORKFLOW + "@refs/heads/" + identity.branch
              and os.environ.get("GITHUB_WORKFLOW_SHA") == approved_source
              and re.fullmatch(r"[0-9a-f]{40}", approved_source),
              "use the canonical repository software publisher on the approved source")
    source = D.canonical_release_source(identity.tag, approved_source)
    return source, D.git("rev-parse", source + "^{tree}")


def _admission_profile(identity):
    require = getattr(founding_bootstrap, "require_repository_admission_profile", None)
    D.checked(callable(require), "the separate protected Genesis admission profile must be integrated")
    admission = require() if identity.legacy else require(identity=identity)
    D.checked(admission == profile.SCHEMA, "the integrated Genesis engine does not support this software profile")


def _environment(identity):
    environment = D.api(f"environments/{ENVIRONMENT}", optional=True)
    D.checked(environment is not None and environment.get("name") == ENVIRONMENT
              and any(rule.get("type") == "required_reviewers"
                      and rule.get("prevent_self_review") is True and rule.get("reviewers")
                      for rule in environment.get("protection_rules", ())),
              "the repository publication environment needs its enrolled independent protection")
    if not identity.legacy:
        policy = environment.get("deployment_branch_policy") or {}
        D.checked(environment.get("can_admins_bypass") is False and policy.get("protected_branches") is False
                  and policy.get("custom_branch_policies") is True,
                  "successor publication requires a protected environment with exact branch enrollment")
        policies = D.api(f"environments/{ENVIRONMENT}/deployment-branch-policies?per_page=100", pages=True)
        D.checked(any(rule.get("type") == "branch" and rule.get("name") == identity.branch
                      for page in policies for rule in page["branch_policies"]),
                  "this successor release branch lacks exact protected environment enrollment")
    return D.positive_id(environment["id"])


def _approval(source, manifest_sha256, environment, *, identity):
    if not identity.legacy:
        D.checked(os.environ.get("SOVEREIGN_REPOSITORY_SOFTWARE_TAG") == identity.tag,
                  "the protected environment did not approve this exact repository software tag")
    D.checked(os.environ.get("SOVEREIGN_REPOSITORY_SOFTWARE_SOURCE") == source,
              "the protected environment did not approve this repository software source")
    D.checked(os.environ.get("SOVEREIGN_REPOSITORY_SOFTWARE_MANIFEST_SHA256") == manifest_sha256,
              "the protected environment did not approve this exact repository software manifest")
    run_id = D.positive_id(int(os.environ.get("GITHUB_RUN_ID", "0")))
    run = D.api(f"actions/runs/{run_id}")
    D.checked(run["id"] == run_id and run["event"] == "workflow_dispatch" and run["head_sha"] == source
              and run["head_branch"] == identity.branch
              and run["path"] == ".github/workflows/production-repository-release.yml"
              and all(run[field]["full_name"] == D.REPO for field in ("repository", "head_repository")),
              "the protected approval must cover this exact canonical publication workflow")
    initiators = {D.positive_id(run[field]["id"]) for field in ("actor", "triggering_actor")}
    reviews = D.api(f"actions/runs/{run_id}/approvals")
    D.checked(any(review.get("state") == "approved"
                  and D.positive_id(review["user"]["id"]) not in initiators
                  and any(entry.get("id") == environment and entry.get("name") == ENVIRONMENT
                          for entry in review["environments"]) for review in reviews),
              "this run lacks an independent enrolled publication approval")


def assemble(directory, approved_source, browser_run_id, *, identity=LEGACY_IDENTITY, successor_runs=None):
    source, tree = _source(approved_source, identity=identity)
    _admission_profile(identity)
    _environment(identity)
    options = {"identity": identity}
    if successor_runs is not None:
        options["successor_runs"] = successor_runs
    profile.assemble(directory, source, tree, D.positive_id(browser_run_id), **options)
    return D.checksum(directory / profile.MANIFEST)


def _notes(source, tree, digest, *, identity):
    heading = "" if identity.legacy else f"**{identity.title}**\n\n"
    return (
        heading + "**THE BIRTH OF A SOVEREIGN ECONOMY**\n\n"
        f"Software distribution for source `{source}` and Git tree `{tree}`. "
        f"Manifest SHA-256 `{digest}`. "
        "Verify the signed checksum manifest and exact downloads before installation. "
        "Financial Genesis and production commissioning require their separate authenticated decisions.\n\n"
        "**LA NAISSANCE D’UNE ÉCONOMIE SOUVERAINE**\n\n"
        f"Distribution logicielle de la révision `{source}` et de l’arbre Git `{tree}`. "
        f"Empreinte SHA-256 du manifeste `{digest}`. "
        "Vérifiez le manifeste d’empreintes signé et les fichiers téléchargés avant l’installation. "
        "La Genèse financière et la mise en service de production exigent leurs propres décisions authentifiées."
    )


def publish(directory, approved_source, manifest_sha256, selected_id=None, *, identity=LEGACY_IDENTITY,
            quorum_url="", quorum_sha256="", quorum_receipt=None):
    source, tree = _source(approved_source, identity=identity)
    _admission_profile(identity)
    environment = _environment(identity)
    _approval(source, manifest_sha256, environment, identity=identity)
    profile.verify_directory(directory, source, tree, manifest_sha256, identity=identity)
    runs = codec.loads(read_bounded(directory / profile.RUNS, codec.MAX_BYTES))
    if identity.legacy:
        D.checked(not (quorum_url or quorum_sha256 or quorum_receipt), "successor quorum inputs require a successor")
    else:
        D.checked(quorum_url and quorum_sha256 and quorum_receipt is not None,
                  "successor publication requires its enrolled release quorum evidence")
        statement = repository_release_quorum.expected(directory, source, tree, manifest_sha256, identity=identity)
        raw = repository_release_quorum.read_approved(
            quorum_url, os.environ.get("SOVEREIGN_PUBLIC_STAGING_ORIGIN", ""), quorum_sha256
        )
        window, receipt = repository_release_quorum.verify(
            raw, statement, os.environ.get("SOVEREIGN_PUBLICATION_POLICY_PIN", "")
        )
        with quorum_receipt.open("xb") as output:
            output.write(codec.canonical(receipt) + b"\n")

    def recheck_source():
        current, current_tree = _source(approved_source, identity=identity)
        D.checked(current == source and current_tree == tree
                  and D.gate(source, successor=not identity.legacy) == runs,
                  "repository software source or canonical qualification changed")
        D.checked(_environment(identity) == environment, "the enrolled publication environment changed")
        _approval(source, manifest_sha256, environment, identity=identity)
        if not identity.legacy:
            profile.recheck_successor(directory, source, tree, identity=identity)
            D.checked(repository_release_quorum.expected(
                directory, source, tree, manifest_sha256, identity=identity
            ) == statement, "release quorum does not cover the current manifest and checksums")
            legacy._require_current(window)
        return current

    recheck_source()
    files = {name: directory / name for name in profile.expected_products(source, identity=identity).keys() | profile.CONTROLS}
    return D.publish_verified_files(
        files, source, selected_id, tag=identity.tag, title=identity.title,
        notes=_notes(source, tree, manifest_sha256, identity=identity), prerelease=False, recheck_source=recheck_source,
        verify_attestation=lambda proof: profile.verify_attestation(directory, source, proof, identity=identity),
        make_latest=True,
    )


def _output(name, value):
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
        stream.write(f"{name}={value}\n")


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    for name in ("assemble", "publish", "readback"):
        command = commands.add_parser(name)
        command.add_argument("directory", type=Path)
        command.add_argument("--approved-source", required=True)
        command.add_argument("--release-tag", type=RepositoryReleaseIdentity, default=LEGACY_IDENTITY)
        if name == "assemble":
            command.add_argument("--browser-run-id", required=True, type=int)
            command.add_argument("--successor-runs", type=json.loads, default=None)
        else:
            command.add_argument("--manifest-sha256", required=True)
            command.add_argument("--release-id", type=int, required=name == "readback")
        if name == "publish":
            command.add_argument("--quorum-url", default="")
            command.add_argument("--quorum-sha256", default="")
            command.add_argument("--quorum-receipt", type=Path)
    options = parser.parse_args()
    if options.operation == "assemble":
        digest = assemble(options.directory, options.approved_source, options.browser_run_id,
                          identity=options.release_tag, successor_runs=options.successor_runs)
        _output("manifest_sha256", digest)
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as stream:
            stream.write(f"Software candidate manifest SHA-256: `{digest}`\n")
    elif options.operation == "publish":
        entry = publish(options.directory, options.approved_source, options.manifest_sha256, options.release_id,
                        identity=options.release_tag, quorum_url=options.quorum_url,
                        quorum_sha256=options.quorum_sha256, quorum_receipt=options.quorum_receipt)
        _output("release_id", D.positive_id(entry["id"]))
    else:
        source, tree = _source(options.approved_source, identity=options.release_tag)
        receipt = profile.fetch_published(source, tree, options.manifest_sha256, options.release_id, options.directory,
                                          identity=options.release_tag)
        (options.directory.parent / "public-release-readback.json").write_bytes(codec.canonical(receipt) + b"\n")


if __name__ == "__main__":
    main()
