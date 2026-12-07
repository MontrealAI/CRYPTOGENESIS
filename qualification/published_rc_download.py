"""Download and authenticate public RC assets on a fresh consumer runner."""
from argparse import ArgumentParser
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tarfile
import tempfile
from zipfile import ZipFile


PROJECT = "MontrealAI/CRYPTOGENESIS"
TAG = "sovereign-testnet-v0.1.0-rc.9"
GENESIS_OMEGA_TAG = "sovereign-testnet-v0.1.0-rc.13"
WALLET_RECEIPT = "installed-wallet-keys.json"
SUCCESSOR_TAG = re.compile(r"sovereign-testnet-v0\.1\.0-rc\.[1-9][0-9]+")
PREDECESSOR = "sovereign-testnet-v0.1.0-rc.6"
FAILED_RC6_CANDIDATE = "046fca484aa338ad7519d51bca67866159226ccf"
PREDECESSOR_PINS = "published-rc6-frontier-pins.json"
PREDECESSOR_HEAD = "published-rc6-frontier-head.zip"
# The Network 001 witness snapshot and archive predate the release and the verifier branch.
HISTORY_SOURCE = "edc3de996ac05548f058b43182b8819b4395792a"
WHEEL = "cryptogenesis_omega-0.1.0-py3-none-any.whl"
OPERATOR_KIT = "worldwide-operator-kit.zip"
CIVILIZATION_ARTIFACT = "civilization-genesis-public-readback"
CIVILIZATION_PACKET = "civilization-genesis-r01-h29.zip"
CIVILIZATION_PUBLIC_RECORDS = {
    "h29-pin.txt": "civilization-genesis-r01-h29-pin.txt",
    "h29.json": "civilization-genesis-r01-h29-readback.json",
    "decision-controls.json": "civilization-genesis-r01-decision-controls.json",
}


def check(value, detail):
    if not value:
        raise ValueError(detail)


def output(*args, cwd=None):
    return subprocess.check_output(args, cwd=cwd)


def api(path):
    return json.loads(output("gh", "api", f"repos/{PROJECT}/{path}"))


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def record(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def verify_wallet_receipt(path, commit, wheel_digest):
    receipt = json.loads(path.read_bytes())
    check(isinstance(receipt, dict) and receipt.get("source") == commit
          and receipt.get("wheel_sha256") == wheel_digest,
          "installed-wallet receipt differs from the release source or wheel")
    check(type(receipt.get("tests_run")) is int and receipt["tests_run"] >= 16
          and type(receipt.get("skipped")) is int and receipt["skipped"] == 0,
          "installed-wallet receipt reports incomplete qualification")
    result = receipt.get("payment_and_recovery")
    check(isinstance(result, dict) and result.get("scope") == "in-process native TEST certificate and wallet API qualification"
          and result.get("payment_identity_preserved_after_recovery") is True and result.get("keyless_replay") is True,
          "installed-wallet receipt lacks completed TEST payment recovery and keyless replay")


def verify_operator_kit(kit, documentation, expected):
    kit_digest = digest(kit)
    check(kit_digest == sha256(expected).hexdigest(), "worldwide operator kit differs from the selected Git commit")
    with ZipFile(documentation) as docs:
        name = "SOVEREIGN/explorer/" + OPERATOR_KIT
        check(docs.namelist().count(name) == 1 and docs.read(name) == expected,
              "operator documentation contains a different worldwide kit")
    with ZipFile(kit) as archive:
        names = archive.namelist()
        check(len(set(names)) == len(names) and "SHA256SUMS" in names and all(
              not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts and
              str(PurePosixPath(n)) == n and "\\" not in n for n in names), "invalid worldwide kit members")
        sums = {}
        for row in archive.read("SHA256SUMS").decode("utf-8").splitlines():
            match = re.fullmatch(r"([0-9a-f]{64})  (.+)", row)
            check(match and match[2] not in sums, "invalid or duplicate worldwide kit manifest entry")
            sums[match[2]] = match[1]
        check(set(sums) == set(names) - {"SHA256SUMS"} and sums, "worldwide kit manifest is incomplete")
        for name, wanted in sums.items():
            with archive.open(name) as stream:
                check(file_digest(stream, "sha256").hexdigest() == wanted, "worldwide kit member differs: " + name)
    return {"sha256": kit_digest, "verified_members": len(sums), "git_and_documentation_match": True}


def source_pin(repo, requested, *, tag=TAG):
    pin = output("git", "merge-base", "HEAD", "origin/main", cwd=repo).decode().strip()
    check(re.fullmatch(r"[0-9a-f]{40}", pin) and (not requested or requested == pin),
          "verification branch must fork from the independently selected release source")
    ref = api("git/ref/tags/" + tag)["object"]
    check(ref.get("sha") == pin and ref.get("type") == "commit", "public release tag differs from verification branch source")
    return pin


def registry_rows(data, tag, commit):
    check(data["tag_name"] == tag and data["prerelease"] is True and data["immutable"] is True
          and data["draft"] is False and data["target_commitish"] == commit and data["published_at"],
          "wrong release identity, status or target")
    rows = {r["name"]: r for r in data["assets"]}
    check(len(rows) == len(data["assets"]) and all(re.fullmatch(r"[A-Za-z0-9_.-]+", n) and n not in (".", "..")
          and r["state"] == "uploaded" and re.fullmatch(r"sha256:[0-9a-f]{64}", r.get("digest") or "")
          for n, r in rows.items()), "invalid release registry metadata")
    return rows


def select_rows(data, system, commit, *, tag=TAG):
    rows = registry_rows(data, tag, commit)
    suffix = {"macOS": "-macos.zip", "Windows": "-windows-x64.zip", "Linux": ".tar.gz"}[system]
    wallet = f"SOVEREIGN-WALLET-{commit[:12]}{suffix}"
    subset = {"SHA256SUMS", "SHA256SUMS.sigstore.json", "provenance.json", "operator-documentation.zip",
              OPERATOR_KIT, WHEEL, wallet}
    if tag == GENESIS_OMEGA_TAG:
        subset.add(WALLET_RECEIPT)
    check(subset <= rows.keys(), "missing platform software or verification input")
    return rows, sorted(rows if system == "Linux" else subset)


def authenticated_inventory(content, rows):
    expected = {}
    for line in content.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.-]+)", line)
        check(match and match[2] not in expected, "invalid or duplicate authenticated manifest entry")
        expected[match[2]] = match[1]
    check(set(expected) == set(rows) - {"SHA256SUMS.sigstore.json", "SHA256SUMS"}, "registry and signed asset inventory differ")
    check(all(rows[n]["digest"] == "sha256:" + value for n, value in expected.items()), "attested digest mismatch")
    return expected


def authenticate_files(assets, names, rows, tag, sha):
    for name in names:
        path = assets / name
        check(path.stat().st_size == rows[name]["size"] and "sha256:" + digest(path) == rows[name]["digest"],
              "public asset differs from registry metadata: " + name)
    proof = assets / "SHA256SUMS.sigstore.json"
    sums = assets / "SHA256SUMS"
    attested = json.loads(output("gh", "attestation", "verify", sums, "--bundle", proof, "--repo", PROJECT,
                             "--signer-workflow", PROJECT + "/.github/workflows/testnet-prerelease.yml",
                             "--source-ref", "refs/heads/release/" + tag, "--source-digest", sha,
                             "--deny-self-hosted-runners", "--format", "json"))
    check(attested, "the published manifest lacks an accepted build attestation")
    return authenticated_inventory(sums.read_text("ascii"), rows)


def download(repo, work, system, requested, *, tag=TAG, manifest_sha256=""):
    check(tag == TAG or SUCCESSOR_TAG.fullmatch(tag), "unsupported published consumer tag")
    check(tag == TAG or (re.fullmatch(r"[0-9a-f]{40}", requested) and manifest_sha256),
          "successor verification requires independently retained source and manifest pins")
    check(not manifest_sha256 or re.fullmatch(r"[0-9a-f]{64}", manifest_sha256),
          "manifest pin must be a full SHA-256")
    sha = source_pin(repo, requested, tag=tag)
    release = api("releases/tags/" + tag)
    rows, names = select_rows(release, system, sha, tag=tag)
    manifest_digest = rows["SHA256SUMS"]["digest"]
    check(not manifest_sha256 or manifest_digest == "sha256:" + manifest_sha256,
          "public manifest differs from the independently retained pin")
    work.mkdir(parents=True, exist_ok=False)
    assets = work / "assets"
    assets.mkdir()
    cmd = ["gh", "release", "download", tag, "--repo", PROJECT, "--dir", str(assets)]
    if system != "Linux":
        for name in names:
            cmd.extend(["--pattern", name])
    subprocess.run(cmd, check=True)
    expected = authenticate_files(assets, names, rows, tag, sha)
    if tag == GENESIS_OMEGA_TAG:
        verify_wallet_receipt(assets / WALLET_RECEIPT, sha, expected[WHEEL])
    kit = verify_operator_kit(assets / OPERATOR_KIT, assets / "operator-documentation.zip",
                              output("git", "show", sha + ":explorer/" + OPERATOR_KIT, cwd=repo))
    origin = json.loads((assets / "provenance.json").read_bytes())
    check(origin["schema"] == "sovereign.valueless-source-prerelease.v1"
          and origin["tag"] == tag and origin["repository"] == PROJECT and origin["source"] == sha
          and origin["financial_activation"] is False, "unexpected release provenance or authority")
    snapshot = json.loads(output("git", "show", HISTORY_SOURCE + ":explorer/snapshot.json", cwd=repo))
    with ZipFile(assets / "operator-documentation.zip") as archive:
        history = archive.read("SOVEREIGN/explorer/ledger.jsonl")
    check(history == output("git", "show", HISTORY_SOURCE + ":explorer/ledger.jsonl", cwd=repo)
          and sha256(history).hexdigest() == snapshot["archive_sha256"], "published portable archive differs from witness")
    (work / "ledger.jsonl").write_bytes(history)
    record(work / "historical-checkpoint.json", {k: snapshot[k] for k in ("chain_id", "tip", "height")})
    report = {"repository": PROJECT, "tag": tag, "source_commit": sha, "history_source": HISTORY_SOURCE,
              "release_id": release["id"], "published_at": release["published_at"], "release_url": release["html_url"],
              "runner_os": system, "attestation_verified": True, "immutable": True,
              "manifest_sha256": manifest_digest.removeprefix("sha256:"),
              "downloaded": {n: rows[n]["digest"] for n in names}, "manifest_entries": len(expected),
              "worldwide_operator_kit": kit}
    record(work / "downloads.json", report)
    return sha


def fetch_original(sha, workflow, run, name, members, anchor_dir):
    rows = api(f"actions/runs/{run}/artifacts?name={name}&per_page=100")["artifacts"]
    matches = [r for r in rows if r["name"] == name and not r["expired"]]
    check(len(matches) == 1, "missing or ambiguous independent main-push producer artifact: " + name)
    item = matches[0]
    parent = item.get("workflow_run")
    check(parent is None or (parent["id"] == run and parent["head_sha"] == sha),
          "producer artifact metadata disagrees with its exact-source parent run")
    with tempfile.TemporaryFile() as archive:
        subprocess.run(["gh", "api", f"repos/{PROJECT}/actions/artifacts/{item['id']}/zip"], stdout=archive, check=True)
        length = archive.tell()
        archive.seek(0)
        check("sha256:" + file_digest(archive, "sha256").hexdigest() == item["digest"] and length == item["size_in_bytes"],
              "independent Actions archive digest differs")
        with ZipFile(archive) as z:
            for member, target in members.items():
                check(z.namelist().count(member) == 1 and z.getinfo(member).file_size <= 2_000_000,
                      "missing, ambiguous or oversized producer pin: " + member)
                (anchor_dir / target).write_bytes(z.read(member))
    return {"workflow": workflow, "run_id": run, "artifact_id": item["id"], "name": name, "digest": item["digest"]}


def predecessor_pins(source):
    path = source / "qualification" / PREDECESSOR_PINS
    check(path.is_file(), "release requires independently retained pins from the qualified immutable RC.6 release")
    pins = json.loads(path.read_bytes())
    digests = {"manifest_sha256", "provenance_sha256", "archive_sha256", "producer_head_archive_sha256", "checkpoint_sha256"}
    ids = {"release_id", "run_id", "history_artifact_id", "head_artifact_id"}
    check(set(pins) == {"schema", "tag", "source"} | digests | ids
          and pins["schema"] == "sovereign.rc.immutable-predecessor-pins.v1" and pins["tag"] == PREDECESSOR
          and isinstance(pins["source"], str) and re.fullmatch(r"[0-9a-f]{40}", pins["source"])
          and pins["source"] != FAILED_RC6_CANDIDATE
          and all(isinstance(pins[k], str) and re.fullmatch(r"[0-9a-f]{64}", pins[k]) for k in digests)
          and all(type(pins[k]) is int and pins[k] > 0 for k in ids), "invalid or disqualified RC.6 release pins")
    return pins


def retained_rc6_head(source, pins, destination):
    original = source / "qualification" / PREDECESSOR_HEAD
    check(original.is_file() and digest(original) == pins["producer_head_archive_sha256"],
          "RC.6 checkpoint ZIP differs from the independently retained original main producer")
    name = "frontier-capture-head.json"
    with ZipFile(original) as checkpoint:
        check(checkpoint.namelist() == [name] and checkpoint.getinfo(name).file_size <= 10000,
              "unexpected retained RC.6 checkpoint archive layout")
        (destination / name).write_bytes(checkpoint.read(name))
    check(digest(destination / name) == pins["checkpoint_sha256"], "retained RC.6 checkpoint digest differs")
    return {"workflow": "frontier-capture", "run_id": pins["run_id"], "artifact_id": pins["head_artifact_id"],
            "name": "sovereign-frontier-capture-head", "digest": "sha256:" + pins["producer_head_archive_sha256"]}


def predecessor_capture(source, sha, destination):
    pins = predecessor_pins(source)
    ref = api("git/ref/tags/" + PREDECESSOR)["object"]
    previous = ref.get("sha")
    check(ref.get("type") == "commit" and previous == pins["source"] and previous != sha,
          "predecessor tag differs from the independently retained RC.6 producer source")
    output("git", "merge-base", "--is-ancestor", previous, sha, cwd=source)
    release = api("releases/tags/" + PREDECESSOR)
    check(release["id"] == pins["release_id"], "immutable RC.6 release ID differs from the retained pins")
    rows = registry_rows(release, PREDECESSOR, previous)
    names = ("SHA256SUMS", "SHA256SUMS.sigstore.json", "provenance.json", "frontier-capture.zip")
    check(set(names) <= rows.keys(), "immutable predecessor lacks historical Capture evidence")
    destination.mkdir()
    cmd = ["gh", "release", "download", PREDECESSOR, "--repo", PROJECT, "--dir", str(destination)]
    for name in names:
        cmd.extend(["--pattern", name])
    subprocess.run(cmd, check=True)
    inventory = authenticate_files(destination, names, rows, PREDECESSOR, previous)
    check(digest(destination / "SHA256SUMS") == pins["manifest_sha256"]
          and inventory["provenance.json"] == pins["provenance_sha256"]
          and inventory["frontier-capture.zip"] == pins["archive_sha256"],
          "signed predecessor manifest, provenance or Capture archive differs from independent release pins")
    origin = json.loads((destination / "provenance.json").read_bytes())
    check((origin["schema"], origin["source"], origin["tag"], origin["repository"]) ==
          ("sovereign.valueless-source-prerelease.v1", previous, PREDECESSOR, PROJECT)
          and origin["financial_activation"] is False, "historical release source or activation differs")
    workflow = "frontier-capture"
    enrolled = origin["qualified_main_runs"][workflow]
    rid = enrolled["id"]
    check(rid == pins["run_id"], "prior release references a different original run")
    histories = [row for row in origin["actions_artifacts"] if row["workflow"] == workflow
                 and row["name"] == "sovereign-frontier-capture-history"]
    check(len(histories) == 1 and (histories[0]["id"], histories[0]["run"], histories[0]["sha256"]) ==
          (pins["history_artifact_id"], rid, "sha256:" + pins["archive_sha256"]),
          "original RC.6 history artifact differs from the independent release pins")
    run = api(f"actions/runs/{rid}")
    check(type(rid) is int and rid > 0 and (run["id"], run["head_sha"], run["head_branch"], run["event"],
          run["path"], run["status"], run["conclusion"]) ==
          (rid, previous, "main", "push", ".github/workflows/frontier-capture.yml", "completed", "success")
          and run["html_url"] == enrolled["url"] == f"https://github.com/{PROJECT}/actions/runs/{rid}"
          and all(run[k]["full_name"] == PROJECT for k in ("repository", "head_repository")),
          "historical Capture run differs from the signed original main-push producer")
    historic_name = "frontier-capture-head.json"
    producer = retained_rc6_head(source, pins, destination)
    with ZipFile(destination / "frontier-capture.zip") as history:
        check(history.namelist().count("head.json") == 1 and history.getinfo("head.json").file_size <= 10000
              and history.read("head.json") == (destination / historic_name).read_bytes(),
              "released predecessor history differs from its separately obtained producer head")
    record(destination / "acquisition.json", {"tag": PREDECESSOR, "source": previous, "release_id": release["id"],
           "immutable": True, "attestation_verified": True,
           "release_url": release["html_url"], "archive_sha256": inventory["frontier-capture.zip"],
           "checkpoint_sha256": digest(destination / historic_name), "producer": producer})


def original_anchors(source, work):
    sys.path.insert(0, str(source))
    from qualification import image_inventory
    from qualification import testnet_prerelease as publisher

    downloads = json.loads((work / "downloads.json").read_text())
    sha = downloads["source_commit"]
    tag = downloads["tag"]
    check(tag == TAG or SUCCESSOR_TAG.fullmatch(tag), "unsupported published consumer tag")
    check(output("git", "rev-parse", "HEAD", cwd=source).decode().strip() == sha, "independent checkout differs")
    os.chdir(source)
    runs = publisher.gate(sha)
    assets = work / "assets"
    with tempfile.TemporaryDirectory(dir=work) as temporary:
        # The detached manifest attestation is delivered alongside the signed asset set.
        selected = Path(temporary)
        for path in assets.iterdir():
            if path.name != "SHA256SUMS.sigstore.json":
                os.link(path, selected / path.name)
        if tag == TAG:
            # The immutable RC.9 producer predates the tag parameter.
            publisher.verify_directory(selected, sha, runs)
        else:
            publisher.verify_directory(selected, sha, runs, tag=tag)
    with tempfile.TemporaryDirectory(dir=work) as temporary:
        publisher.documentation(sha, Path(temporary))
        check(digest(Path(temporary) / "operator-documentation.zip") == digest(assets / "operator-documentation.zip"),
              "operator documentation and historical ledger do not reproduce from the selected Git commit")
    image_path = assets / "validator-linux-amd64.oci.tar.gz"
    inventory = json.loads((assets / "validator-image.cdx.json").read_bytes())["metadata"]
    props = {p["name"]: p["value"] for p in inventory["properties"]}
    archive_hash, manifest_digest = image_inventory.archive_origin(image_path, inventory["component"]["bom-ref"], sha)
    check(props["cryptogenesis:oci-manifest-digest"] == manifest_digest
          and props["cryptogenesis:archive-sha256"] == archive_hash, "OCI archive or manifest differs from the inventory")
    with tarfile.open(image_path, "r:gz") as layout:
        index = json.loads(image_inventory.manifest_record(layout, "index.json"))
        manifest = image_inventory.descriptor_record(layout, index["manifests"][0])
        for layer in manifest["layers"]:
            hashed = image_inventory.bare_sha256(layer["digest"])
            member = layout.getmember("blobs/sha256/" + hashed)
            check(member.isfile() and member.size == layer["size"], "OCI layer length differs")
            with layout.extractfile(member) as data:
                check(file_digest(data, "sha256").hexdigest() == hashed, "OCI layer bytes differ")
    release_layout = publisher.layout(sha, publisher.artifact_attempts(runs))
    portable_name, = release_layout["portable-institutional-pilot"]
    originals = {
        ("civilization-genesis", CIVILIZATION_ARTIFACT): CIVILIZATION_PUBLIC_RECORDS,
        ("portable-institutional-pilot", portable_name): {"qualification.json": "portable-institutional-qualification.json"},
        ("testnet-lifecycle", "testnet-public-productive-lifecycle"): {
            "research-pins.json": "research-pins.json", "commerce-pins.json": "commerce-pins.json"},
        ("testnet-lifecycle", "testnet-public-universal-evolution"): {"pins.json": "evolution-pins.json"},
        ("testnet-lifecycle", "testnet-monetary-arithmetic"): {"monetary-arithmetic.json": "monetary-arithmetic.json"},
        ("stellar-scale", "sovereign-native-account-head"): {"head.json": "account-head.json"},
        ("frontier-capture", "sovereign-frontier-capture-head"): {
            "frontier-capture-head.json": "frontier-capture-head.json"},
        ("sponsor-bound-frontier-capture", "sponsor-bound-frontier-head"): {
            "sponsor-bound-frontier-head.json": "sponsor-bound-frontier-head.json"},
        ("sponsor-bound-frontier-capture", f"populated-frontier-pins-{sha}"): {
            "head.json": "populated-frontier-head.json", "recovery-pin.json": "populated-frontier-recovery-pin.json"},
        ("universal-programmability", "sovereign-universal-programmability-heads"): {
            "universal-head.json": "universal-head.json", "storage-head.json": "storage-head.json",
            "prague-scale-head.json": "prague-scale-head.json"},
        ("universal-programmability", f"populated-continuity-pins-{sha}"): {
            "head.json": "populated-head.json", "recovery-pin.json": "populated-recovery-pin.json"},
        ("omega-assets", "omega-asset-certified-reference"): {
            "pins.json": "asset-pins.json", "commerce/pins.json": "asset-commerce-pins.json",
            "usage/pins.json": "asset-usage-pins.json"}}
    if tag == GENESIS_OMEGA_TAG:
        originals["qualification", "sovereign-qualified-software"] = {WALLET_RECEIPT: WALLET_RECEIPT}
    anchor_dir = work / "independent-anchors"
    anchor_dir.mkdir()
    observations = []
    for (workflow, name), members in originals.items():
        run = runs[workflow]["id"]
        observations.append(fetch_original(sha, workflow, run, name, members, anchor_dir))
    if tag == GENESIS_OMEGA_TAG:
        check(digest(anchor_dir / WALLET_RECEIPT) == digest(assets / WALLET_RECEIPT),
              "installed-wallet receipt differs from the original main-push producer")
    for name in CIVILIZATION_PUBLIC_RECORDS.values():
        check(digest(anchor_dir / name) == digest(assets / name), "Civilization producer record differs: " + name)
    portable = "portable-institutional-qualification.json"
    check(digest(anchor_dir / portable) == digest(assets / portable), "portable institutional producer receipt differs")
    record_data = json.loads((anchor_dir / portable).read_bytes())
    check(record_data["schema"] == "cryptogenesis.pilot.qualification.v1"
          and record_data["independent_institutional_acceptance"] is False,
          "unexpected institutional qualification scope")
    predecessor_capture(source, sha, work / "rc6")
    record(work / "independent-producers.json", {"source_commit": sha, "producer_artifacts": observations,
           "oci_manifest_digest": manifest_digest, "verified_oci_layers": len(manifest["layers"]),
           "reproduced_source_tar_and_operator_zip": True})


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("download", "anchors"))
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--source", default="")
    parser.add_argument("--tag", default=TAG)
    parser.add_argument("--manifest-sha256", default="")
    args = parser.parse_args()
    if args.action == "anchors":
        original_anchors(args.repo.resolve(), args.work.resolve())
    else:
        sha = download(args.repo.resolve(), args.work.resolve(), os.environ["RUNNER_OS"], args.source,
                       tag=args.tag, manifest_sha256=args.manifest_sha256)
        if "GITHUB_OUTPUT" in os.environ:
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
                print("source=" + sha, file=out)


if __name__ == "__main__":
    main()
