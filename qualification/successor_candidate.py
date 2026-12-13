"""Assemble an unsigned review inventory from the exact successor PR artifacts."""

from argparse import ArgumentParser
from pathlib import Path
from time import monotonic, sleep
from tomllib import loads as toml_loads

from cryptogenesis import codec
from qualification import production_release as legacy
from qualification import production_candidate as candidate, repository_distribution as distribution
from qualification import successor_qualification as evidence
from qualification.production_preparation import assemble_directory
from qualification.repository_release_identity import RepositoryReleaseIdentity

D = evidence.D
PRODUCERS = {
    "qualification": ("qualify",),
    "wallet-macos": ("macos-wallet",),
    "wallet-windows": ("windows-wallet",),
    "wallet-browser": ("browser-wallet",),
    evidence.INTEL: ("macos-wallet",),
}
INVENTORY = "successor-review-inventory.json"


def _prospective_tree(source, *, lane=evidence.HISTORICAL_LANE):
    evidence.check_lane_anchor(lane)
    pull = D.api(f"pulls/{lane.pull_request}")
    D.checked(pull["state"] == "open" and pull["head"]["sha"] == source
              and pull["base"]["sha"] == lane.base and source not in (lane.base, evidence.ANCHOR_HEAD)
              and pull["head"]["ref"] == lane.branch and pull["base"]["ref"] == "main"
              and all(pull[field]["repo"]["full_name"] == D.REPO for field in ("head", "base"))
              and evidence.GIT_SHA.fullmatch(pull["merge_commit_sha"] or ""),
              "review inventory requires the current exact integration PR head and merge")
    D.checked(D.git("rev-parse", "HEAD^{commit}") == source, "review checkout is not the exact integration head")
    tree = D.git("rev-parse", source + "^{tree}")
    merge = D.api("git/commits/" + pull["merge_commit_sha"])
    D.checked(merge["sha"] == pull["merge_commit_sha"] and merge["tree"]["sha"] == tree
              and [parent["sha"] for parent in merge["parents"]] == [pull["base"]["sha"], source],
              "advance the reviewed head to the current main before producing the exact successor inventory")
    return tree, merge["sha"]


def _producers(source, deadline, *, lane=evidence.HISTORICAL_LANE):
    while True:
        pages = D.api(f"actions/runs?head_sha={source}&event=pull_request&per_page=100", pages=True)
        runs = {}
        for page in pages:
            for run in page["workflow_runs"]:
                path = run["path"]
                workflow = path.removeprefix(".github/workflows/").removesuffix(".yml")
                if (workflow in PRODUCERS and path == f".github/workflows/{workflow}.yml"
                        and (run["head_branch"], run["head_sha"], run["event"])
                        == (lane.branch, source, "pull_request")
                        and any(pr["number"] == lane.pull_request for pr in run.get("pull_requests", ()))
                        and D.positive_id(run["id"]) > runs.get(workflow, {}).get("id", 0)):
                    runs[workflow] = run
        failed = [workflow for workflow, run in runs.items()
                  if run["status"] == "completed" and run["conclusion"] != "success"]
        D.checked(not failed, "exact PR producer workflow failed: " + ", ".join(failed))
        if runs.keys() == PRODUCERS.keys() and all(run["status"] == "completed" for run in runs.values()):
            return {workflow: evidence.successful_run(run["id"], workflow, source, lane.branch, "pull_request",
                                                      PRODUCERS[workflow]) for workflow, run in runs.items()}
        D.checked(monotonic() < deadline, "exact PR producer workflows did not all finish before review assembly")
        sleep(30)


def assemble(directory, source, *, wait_seconds=2700):
    D.checked(type(source) is str and evidence.GIT_SHA.fullmatch(source), "select an exact review source")
    project = toml_loads(D.git("show", source + ":pyproject.toml"))["project"]
    D.checked(project["name"] == "cryptogenesis-omega", "review package name differs from the enrolled identity")
    identity = RepositoryReleaseIdentity("sovereign-v" + project["version"])
    D.checked(not identity.legacy, "choose an explicit successor source package version before review assembly")
    lane = evidence.lane_for(identity)
    tree, merge = _prospective_tree(source, lane=lane)
    checkout = candidate._assembly_checkout()
    D.checked((checkout["source"], checkout["tree"], checkout["tracked_changes"]) == (source, tree, False),
              "successor review needs the clean exact-source assembly program")
    runs = _producers(source, monotonic() + wait_seconds, lane=lane)
    products, plan = candidate._products(source, runs, identity=identity, review=True)
    for selection, _ in plan["wallet-macos"].values():
        selection["installed-identity.json"] = distribution.ARM_IDENTITY
    browser_id = runs["wallet-browser"]["id"]
    browser_plan, browsers, browser_qualification = distribution._browser_plan(
        source, browser_id, review=True, identity=identity)
    with assemble_directory(directory) as output:
        assets = output / "software"
        assets.mkdir()
        artifacts = D.collect_artifacts(source, runs, assets, {**plan, "wallet-browser": browser_plan})
        candidate._verify_source(assets, source)
        verifier = candidate._verifier(assets, source, tree, repository_profile=True, identity=identity)
        arm = distribution._verify_successor_desktop(assets, source, tree, identity)
        intel = evidence.intel_install(output, source, tree, runs[evidence.INTEL]["id"], identity,
                                       arm["installed_identity"]["archive_sha256"], review=True)
        journeys = distribution._browser_evidence(assets, source, browsers)
        products.update({name: "wallet" for name in browsers})
        products[verifier] = "verifier"
        legacy._check_inventory(assets, products.keys(), set())
        D.checked(_prospective_tree(source, lane=lane) == (tree, merge)
                  and _producers(source, monotonic(), lane=lane) == runs
                  and candidate._assembly_checkout() == checkout,
                  "prospective tree or producer attempts changed during review assembly")
        receipt = {**identity.manifest_identity(source, tree), "schema": "sovereign.successor-review-inventory.v1",
                   "classification": "unsigned-exact-successor-review", "prospective_merge": merge,
                   "pull_request": lane.pull_request, "financial_activation": False, "assembly_checkout": checkout,
                   "products": {name: legacy._asset_record(assets / name, product)
                                for name, product in products.items()},
                   "runs": runs, "artifacts": artifacts, "browser_qualification": browser_qualification,
                   "browser_test_journeys": journeys, "installed_macos_arm64": arm, "installed_macos_intel": intel}
        (output / INVENTORY).write_bytes(codec.canonical(receipt) + b"\n")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    assemble(options.output, options.source)


if __name__ == "__main__":
    main()
