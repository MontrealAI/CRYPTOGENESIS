"""Publish the attested software-only profile through the protected repository workflow."""

from argparse import ArgumentParser
import os
from pathlib import Path
import re

from cryptogenesis import codec
from cryptogenesis.research_storage import read_bounded

from . import founding_bootstrap, production_release as legacy, repository_distribution as profile


D = legacy.delivery
ENVIRONMENT = "sovereign-production-publication"
BRANCH = "release/" + legacy.TAG
WORKFLOW_REF = profile.WORKFLOW + "@refs/heads/" + BRANCH


def _source(approved_source):
    D.checked(os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
              and os.environ.get("GITHUB_WORKFLOW_REF") == WORKFLOW_REF
              and os.environ.get("GITHUB_WORKFLOW_SHA") == approved_source
              and re.fullmatch(r"[0-9a-f]{40}", approved_source),
              "use the canonical repository software publisher on the approved source")
    source = D.canonical_release_source(legacy.TAG, approved_source)
    return source, D.git("rev-parse", source + "^{tree}")


def _admission_profile():
    require = getattr(founding_bootstrap, "require_repository_admission_profile", None)
    D.checked(callable(require), "the separate protected Genesis admission profile must be integrated")
    D.checked(require() == profile.SCHEMA, "the integrated Genesis engine does not support this software profile")


def _environment():
    environment = D.api(f"environments/{ENVIRONMENT}", optional=True)
    D.checked(environment is not None and environment.get("name") == ENVIRONMENT
              and any(rule.get("type") == "required_reviewers"
                      and rule.get("prevent_self_review") is True and rule.get("reviewers")
                      for rule in environment.get("protection_rules", ())),
              "the repository publication environment needs its enrolled independent protection")
    return D.positive_id(environment["id"])


def _approval(source, manifest_sha256, environment):
    D.checked(os.environ.get("SOVEREIGN_REPOSITORY_SOFTWARE_SOURCE") == source,
              "the protected environment did not approve this repository software source")
    D.checked(os.environ.get("SOVEREIGN_REPOSITORY_SOFTWARE_MANIFEST_SHA256") == manifest_sha256,
              "the protected environment did not approve this exact repository software manifest")
    run_id = D.positive_id(int(os.environ.get("GITHUB_RUN_ID", "0")))
    run = D.api(f"actions/runs/{run_id}")
    D.checked(run["id"] == run_id and run["event"] == "workflow_dispatch" and run["head_sha"] == source
              and run["head_branch"] == BRANCH and run["path"] == ".github/workflows/production-repository-release.yml"
              and all(run[field]["full_name"] == D.REPO for field in ("repository", "head_repository")),
              "the protected approval must cover this exact canonical publication workflow")
    initiators = {D.positive_id(run[field]["id"]) for field in ("actor", "triggering_actor")}
    reviews = D.api(f"actions/runs/{run_id}/approvals")
    D.checked(any(review.get("state") == "approved"
                  and D.positive_id(review["user"]["id"]) not in initiators
                  and any(entry.get("id") == environment and entry.get("name") == ENVIRONMENT
                          for entry in review["environments"]) for review in reviews),
              "this run lacks an independent enrolled publication approval")


def assemble(directory, approved_source, browser_run_id):
    source, tree = _source(approved_source)
    _admission_profile()
    _environment()
    profile.assemble(directory, source, tree, D.positive_id(browser_run_id))
    return D.checksum(directory / profile.MANIFEST)


def _notes(source, tree, digest):
    return (
        "**THE BIRTH OF A SOVEREIGN ECONOMY**\n\n"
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


def publish(directory, approved_source, manifest_sha256, selected_id=None):
    source, tree = _source(approved_source)
    _admission_profile()
    environment = _environment()
    _approval(source, manifest_sha256, environment)
    profile.verify_directory(directory, source, tree, manifest_sha256)
    runs = codec.loads(read_bounded(directory / profile.RUNS, codec.MAX_BYTES))

    def recheck_source():
        current, current_tree = _source(approved_source)
        D.checked(current == source and current_tree == tree and D.gate(source) == runs,
                  "repository software source or canonical qualification changed")
        D.checked(_environment() == environment, "the enrolled publication environment changed")
        _approval(source, manifest_sha256, environment)
        return current

    recheck_source()
    files = {name: directory / name for name in profile.expected_products(source).keys() | profile.CONTROLS}
    return D.publish_verified_files(
        files, source, selected_id, tag=legacy.TAG, title=legacy.TITLE,
        notes=_notes(source, tree, manifest_sha256), prerelease=False, recheck_source=recheck_source,
        verify_attestation=lambda proof: profile.verify_attestation(directory, source, proof), make_latest=True,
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
        if name == "assemble":
            command.add_argument("--browser-run-id", required=True, type=int)
        else:
            command.add_argument("--manifest-sha256", required=True)
            command.add_argument("--release-id", type=int, required=name == "readback")
    options = parser.parse_args()
    if options.operation == "assemble":
        digest = assemble(options.directory, options.approved_source, options.browser_run_id)
        _output("manifest_sha256", digest)
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as stream:
            stream.write(f"Software candidate manifest SHA-256: `{digest}`\n")
    elif options.operation == "publish":
        entry = publish(options.directory, options.approved_source, options.manifest_sha256, options.release_id)
        _output("release_id", D.positive_id(entry["id"]))
    else:
        source, tree = _source(options.approved_source)
        receipt = profile.fetch_published(source, tree, options.manifest_sha256, options.release_id, options.directory)
        (options.directory.parent / "public-release-readback.json").write_bytes(codec.canonical(receipt) + b"\n")


if __name__ == "__main__":
    main()
