"""Assemble a review candidate from the exact canonical software producers."""

from argparse import ArgumentParser
import gzip
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryFile
from zipfile import ZipFile, ZipInfo

from cryptogenesis import codec
from qualification import production_release as release
from qualification import testnet_prerelease as delivery
from qualification.production_preparation import assemble_directory
from qualification.repository_release_identity import LEGACY_IDENTITY, RepositoryReleaseIdentity, V333_TAG


VERIFIER_MODULE = "qualification/production_release.py"
# Assembly checks the selected commit, including the replay readers themselves.
# A matching name, version and workflow conclusion cannot establish these bytes.
V333_CONTINUITY_MODULES = (
    "cryptogenesis/ledger.py", "cryptogenesis/governance.py", "cryptogenesis/history.py",
    "cryptogenesis/founder_authority.py", "cryptogenesis/founder_continuity.py",
    "cryptogenesis/atomic_continuity.py", "cryptogenesis/chartered_test.py",
    "qualification/chartered_controller.py", "qualification/chartered_recovery.py",
    "cryptogenesis/continuity_machine.py", "sovereign_compute/isolated_vm.py",
    "sovereign_compute/runtime.py", "sovereign_compute/vm_worker.py",
    "sovereign_compute/native.py", "sovereign_compute/wasm_memory.py",
    "cryptogenesis/chartered_procedure.py", "cryptogenesis/panel_recovery_test.py",
    "cryptogenesis/wallet.py", "qualification/stellar_domain_reader.py",
    "qualification/stellar_state_wave_source.py",
)


def _source_tree(source):
    delivery.checked(re.fullmatch(r"[a-f0-9]{40}", source), "select a full canonical source commit")
    delivery.checked(delivery.git("rev-parse", source + "^{commit}") == source, "selected source is not a commit")
    main = delivery.api("git/ref/heads/main")["object"]
    delivery.checked(main["type"] == "commit", "canonical main must resolve to a commit")
    if main["sha"] != source:
        comparison = delivery.api(f'compare/{source}...{main["sha"]}?per_page=1')
        delivery.checked(comparison["merge_base_commit"]["sha"] == source and comparison["status"] == "ahead",
                         "selected source is outside canonical main history")
    return delivery.git("rev-parse", source + "^{tree}")


def _products(source, runs, *, identity=LEGACY_IDENTITY, review=False):
    prefix = "CRYPTOGENESIS-SOVEREIGN-" + source[:12]
    wallet = "SOVEREIGN-WALLET-" + source[:12]
    products = {
        prefix + ".tar.gz": "source",
        prefix + ".bom.json": "provenance",
        prefix + ".runtime-lock.json": "provenance",
        "sovereign-validator-linux-amd64": "validator",
        identity.wheel: "validator",
        wallet + ".tar.gz": "wallet",
        wallet + "-macos.zip": "wallet",
        wallet + "-windows-x64.zip": "wallet",
    }
    software_artifact = "sovereign-qualified-software"
    if review:
        software_artifact = f"sovereign-successor-review-software-attempt-{runs['qualification']['attempt']}"
    files = {name: name for name in products
             if not name.endswith(("-macos.zip", "-windows-x64.zip", "validator-linux-amd64"))}
    files["sovereign-validator"] = "sovereign-validator-linux-amd64"
    plan = {"qualification": {software_artifact: (files, "commit.txt")}}
    for platform, archive in (("macos", "macos"), ("windows", "windows-x64")):
        workflow = "wallet-" + platform
        jobs = runs[workflow]["jobs"]
        delivery.checked(len(jobs) == 1 and jobs[0]["name"] == delivery.JOBS[workflow][0],
                         f"wrong software producer job for {workflow}")
        attempt = delivery.positive_id(jobs[0]["attempt"])
        name = wallet + "-" + archive + ".zip"
        plan[workflow] = {f"sovereign-wallet-{archive}-public-attempt-{attempt}": ({name: name}, "commit.txt")}
    names = {name for choices in plan.values() for selection, _ in choices.values() for name in selection.values()}
    delivery.checked(names == products.keys(), "canonical producer layout differs from the software inventory")
    return products, plan


def _verified_module(package, source, module, label):
    expected = subprocess.check_output(["git", "show", source + ":" + module])
    entries = [item for item in package.infolist() if item.filename == module]
    delivery.checked(len(entries) == 1 and entries[0].file_size == len(expected)
                     and package.read(entries[0]) == expected,
                     f"wheel {label} differs from the selected source")
    return expected


def _verifier(directory, source, tree, *, repository_profile=False, identity=LEGACY_IDENTITY):
    wheel = directory / identity.wheel
    module = "qualification/repository_distribution.py" if repository_profile else VERIFIER_MODULE
    with ZipFile(wheel) as package:
        implementation = _verified_module(package, source, module, "verifier")
        if not identity.legacy:
            _verified_module(package, source, "qualification/repository_release_identity.py", "release identity")
            _verified_module(package, source, "qualification/successor_qualification.py", "successor qualification")
        if identity.tag == V333_TAG:
            for path in V333_CONTINUITY_MODULES:
                _verified_module(package, source, path, "continuity module " + path)
    name = f"SOVEREIGN-GENESIS-VERIFIER-{source[:12]}.zip"
    verifier_identity = {
        "schema": "sovereign.software-verifier.v1",
        **identity.manifest_identity(source, tree),
        "wheel": {"name": wheel.name, "sha256": delivery.checksum(wheel)},
        "verifier_sha256": sha256(implementation).hexdigest(),
    }
    docs = (
        f"SOVEREIGN Ω software verifier\nSource {source}\nGit tree {tree}\n\n"
        "Authenticate the source, tree, wheel digest and publication policy pin through an independent channel.\n"
        f"Install offline with python -m pip install --no-index --no-deps {wheel.name}\n"
        "For verification options run python -m qualification.production_release verify --help.\n"
        "Genesis and financial admission require their own signed decisions.\n"
    )
    french = (
        f"Vérificateur logiciel SOVEREIGN Ω\nRévision {source}\nArbre Git {tree}\n\n"
        "Authentifiez la révision, l’arbre, l’empreinte du paquet et la politique de publication par un canal indépendant.\n"
        f"Installez hors ligne avec python -m pip install --no-index --no-deps {wheel.name}\n"
        "Pour obtenir les options, exécutez python -m qualification.production_release verify --help.\n"
        "La Genèse et l’admission financière exigent leurs propres décisions signées.\n"
    )
    if repository_profile:
        docs = (
            f"SOVEREIGN Ω repository software verifier\nSource {source}\nGit tree {tree}\n\n"
            "Independently obtain the release ID, source, tree, and repository manifest SHA-256.\n"
            "Use Python 3.12 or later and a GitHub CLI version with attestation verification.\n"
            f"Install the independently verified wheel with python -m pip install --no-index --no-deps {wheel.name}\n"
            "Run python -m qualification.repository_distribution --help for verification options.\n"
            "The separate native Genesis verifier additionally requires OpenSSL 3.5+ and libsodium.\n"
        )
        french = (
            f"Vérificateur logiciel SOVEREIGN Ω\nRévision {source}\nArbre Git {tree}\n\n"
            "Obtenez par un canal indépendant l’identifiant de version, la révision, l’arbre et l’empreinte SHA-256 du manifeste.\n"
            "Utilisez Python 3.12 ou ultérieur et une version de GitHub CLI qui vérifie les attestations.\n"
            f"Installez le paquet vérifié avec python -m pip install --no-index --no-deps {wheel.name}\n"
            "Exécutez python -m qualification.repository_distribution --help pour les options de vérification.\n"
            "Le vérificateur natif distinct pour la Genèse exige aussi OpenSSL 3.5+ et libsodium.\n"
        )
        if not identity.legacy:
            docs += f"Verify against the independently retained release tag using --release-tag {identity.tag}.\n"
            french += f"Vérifiez l’étiquette de version retenue séparément avec --release-tag {identity.tag}.\n"
    with ZipFile(directory / name, "x") as bundle:
        for entry, content in (
            ("README.en.txt", docs.encode("utf-8")),
            ("README.fr.txt", french.encode("utf-8")),
            ("identity.json", codec.canonical(verifier_identity) + b"\n"),
            (wheel.name, wheel.read_bytes()),
        ):
            item = ZipInfo(entry)
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            bundle.writestr(item, content)
    return name


def _verify_source(directory, source):
    prefix = "CRYPTOGENESIS-SOVEREIGN-" + source[:12]
    with gzip.open(directory / (prefix + ".tar.gz"), "rb") as candidate, TemporaryFile() as exported:
        subprocess.run(["git", "archive", "--format=tar", "--prefix=CRYPTOGENESIS-SOVEREIGN/", source],
                       stdout=exported, check=True)
        exported.seek(0)
        delivery.checked(file_digest(candidate, "sha256").digest() == file_digest(exported, "sha256").digest(),
                         "source archive differs from the selected Git commit")
    lock = json.loads((directory / (prefix + ".runtime-lock.json")).read_bytes())
    sbom = json.loads((directory / (prefix + ".bom.json")).read_bytes())
    delivery.checked(lock["source_commit"] == source and sbom["metadata"]["component"]["bom-ref"] == source,
                     "source runtime lock or SBOM differs from the selected Git commit")


def _assembly_checkout():
    """Identify the assembly program separately from the canonical software it measures."""
    root = Path(__file__).resolve().parents[1]
    info = subprocess.run(["git", "-C", str(root), "log", "-1", "--format=%H %T", "HEAD"],
                          capture_output=True, check=True, text=True)
    source, tree = info.stdout.split()
    LEGACY_IDENTITY.document(source, tree)
    changed = subprocess.run(["git", "-C", str(root), "diff", "--quiet", "HEAD", "--"],
                             check=False).returncode
    delivery.checked(changed in (0, 1), "cannot determine the assembly checkout state")
    return {"source": source, "tree": tree, "tracked_changes": bool(changed),
            "production_candidate_sha256": delivery.checksum(Path(__file__))}


def _successor_review(source, tree, output, identity, browser_run_id, checkout):
    """Use the protected publisher's unsigned inventory code without invoking publication."""
    from qualification import repository_distribution as distribution
    from cryptogenesis.research_storage import read_bounded

    delivery.checked((checkout["source"], checkout["tree"]) == (source, tree)
                     and not checkout["tracked_changes"],
                     "successor review requires a clean assembly checkout of the selected source and tree")
    run = delivery.positive_id(browser_run_id)
    with assemble_directory(output) as candidate:
        payload = candidate / "software"
        digest = distribution.assemble(payload, source, tree, run, identity=identity)
        products = distribution.expected_products(source, identity=identity)
        controls = {distribution.RUNS, distribution.MANIFEST, distribution.SUMS}
        raw = {name: read_bounded(payload / name, codec.MAX_BYTES) for name in controls}
        manifest = codec.loads(raw[distribution.MANIFEST])
        producers = codec.loads(read_bounded(payload / distribution.EVIDENCE, codec.MAX_BYTES))
        fields = identity.manifest_identity(source, tree)
        qualification = sha256(raw[distribution.RUNS]).hexdigest()
        delivery.checked(sha256(raw[distribution.MANIFEST]).hexdigest() == digest
                         and manifest["schema"] == distribution.SCHEMA
                         and manifest["financial_activation"] is False
                         and manifest["qualification_sha256"] == qualification
                         and producers["schema"] == "sovereign.repository-producers.v1"
                         and producers["browser_qualification"]["run"] == run
                         and all(record.get(key) == value for record in (manifest, producers)
                                 for key, value in fields.items()),
                         "successor review identity or producer evidence differs")
        files = manifest["files"]
        delivery.checked({name: row["product"] for name, row in files.items()} == products,
                         "successor review products differ")
        release._verify_assets(payload, files, controls)
        identity.verify_wheel(payload / identity.wheel)
        hashes = {name: asset["sha256"] for name, asset in files.items()}
        hashes.update({name: sha256(data).hexdigest() for name, data in raw.items() if name != distribution.SUMS})
        expected = "".join(f"{hashes[name]}  {name}\n" for name in sorted(hashes))
        delivery.checked(raw[distribution.SUMS] == expected.encode("ascii"), "candidate checksums differ")
        release._check_controls_unchanged(payload, raw)
        delivery.checked(_assembly_checkout() == checkout, "assembly checkout changed during review")
        delivery.write_json(candidate / "products.json", products)
        delivery.write_json(candidate / "candidate-receipt.json", {
            **fields, "schema": "sovereign.repository-software-candidate.v2",
            "classification": "unsigned-software-candidate",
            "assembly_checkout": checkout, "wheel": identity.wheel,
            "browser_qualification": producers["browser_qualification"],
            "manifest": distribution.MANIFEST, "manifest_sha256": digest,
            "qualification_sha256": qualification, "checksums_sha256": sha256(raw[distribution.SUMS]).hexdigest(),
            "unsigned_file_count": len(files) + len(controls), "artifacts": producers["artifacts"],
            "attestation_verified": False, "publication_authorized": False, "financial_activation": False,
        })


def assemble(source, output, *, identity=LEGACY_IDENTITY, browser_run_id=None):
    """Write an unsigned review bundle. A legacy control may be assembled from a newer checkout."""
    tree = _source_tree(source)
    delivery.checked(not output.exists() and not output.is_symlink(), "choose a fresh review output directory")
    checkout = _assembly_checkout()
    if not identity.legacy:
        return _successor_review(source, tree, output, identity, browser_run_id, checkout)
    delivery.checked(browser_run_id is None, "legacy native compatibility review excludes browser inputs")
    runs = delivery.gate(source)
    release._check_qualification_records(runs)
    products, plan = _products(source, runs)
    with assemble_directory(output) as candidate:
        payload = candidate / "software"
        payload.mkdir()
        artifacts = delivery.collect_artifacts(source, runs, payload, plan)
        _verify_source(payload, source)
        products[_verifier(payload, source, tree)] = "verifier"
        manifest = release.manifest(payload, products, source, tree)
        (payload / "release-manifest.json").write_bytes(codec.canonical(manifest) + b"\n")
        (payload / "qualified-main-runs.json").write_bytes(codec.canonical(runs) + b"\n")
        release._verify_assets(payload, manifest["files"], {"release-manifest.json", "qualified-main-runs.json"})
        delivery.checked(delivery.gate(source) == runs, "canonical qualification changed during assembly")
        delivery.write_json(candidate / "products.json", products)
        delivery.write_json(candidate / "candidate-receipt.json", {
            **release._identity(source, tree), "assembly_checkout": checkout,
            "schema": "sovereign.repository-software-candidate.v1",
            "classification": "unsigned-software-candidate",
            "manifest_sha256": delivery.checksum(payload / "release-manifest.json"),
            "qualification_sha256": delivery.checksum(payload / "qualified-main-runs.json"),
            "artifacts": artifacts,
        })


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--release-tag", type=RepositoryReleaseIdentity, default=LEGACY_IDENTITY,
                        help="selected numeric software tag, defaulting to the legacy compatibility control")
    parser.add_argument("--browser-run-id", type=int, help="exact canonical main browser dispatch for a successor")
    options = parser.parse_args(argv)
    if options.release_tag.legacy != (options.browser_run_id is None):
        parser.error("provide --browser-run-id only for a successor release, where it is mandatory")
    assemble(options.source, options.output, identity=options.release_tag, browser_run_id=options.browser_run_id)


if __name__ == "__main__":
    main()
