"""Check native consensus safety in Lean and nanoda, and regenerate the native signer cases."""

from argparse import ArgumentParser
import gzip
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory, TemporaryFile

from cryptogenesis.sovereign_pq import LabError, export_network_filter
from qualification.cross_round_signer import VECTORS
from qualification.frontier_kernel_replay import (
    EXPORTER_PIN, NANODA_PIN, _export_inventory, _run, _sandbox, _wrong_proof_term,
)
from qualification.frontier_math_scope import LINUX_X86_64_BINARY_SHA256, git


MODULES = ("SameParentQuorum", "NativeCrossRound", "SignerCases")
TARGETS = ("Evolution.journal_barrier", "Evolution.cross_round_agreement", "Evolution.certified_prefix",
           "Evolution.precommit_agreement", "Evolution.Correspondence.fresh_iff_permits")
AXIOMS = {"propext", "Classical.choice", "Quot.sound"}


def replay(lean_root, exporter, nanoda_source, nanoda_bin, nanoda_sha256, output):
    lean_root, nanoda_bin = lean_root.resolve(strict=True), nanoda_bin.resolve(strict=True)
    lean_digest = sha256((lean_root / "bin/lean").read_bytes()).hexdigest()
    if (lean_digest != LINUX_X86_64_BINARY_SHA256 or sha256(nanoda_bin.read_bytes()).hexdigest() != nanoda_sha256
            or git(nanoda_source, "rev-parse", "HEAD").decode().strip() != NANODA_PIN):
        raise LabError("proof tools differ from the approved pins")
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as work, TemporaryFile() as policy:
        room = Path(work).resolve()
        export_network_filter(policy.fileno())
        sandbox = _sandbox(room, lean_root, nanoda_bin, policy)
        run = partial(_run, sandbox, policy, timeout=240)
        lean = ["/lean/bin/lean", "-j", "1", "-s", "16384", "-DwarningAsError=true"]
        tools, sources = {}, {}
        for file in ("Main.lean", "Export.lean"):
            data = git(exporter, "cat-file", "blob", f"{EXPORTER_PIN}:{file}")
            (room / file).write_bytes(data)
            tools[file] = sha256(data).hexdigest()
        lean_log = bytearray()
        for module in (*MODULES, "Export"):
            file = module + ".lean"
            if module != "Export":
                data = (VECTORS.parent / file).read_bytes()
                (room / file).write_bytes(data)
                sources[file] = sha256(data).hexdigest()
            log, err = run([*lean, "-o", f"{module}.olean", file])
            if err:
                raise LabError("unexpected Lean diagnostics")
            lean_log.extend(log)
        cases, err = run([*lean, "--run", "SignerCases.lean"])
        if err or cases != VECTORS.read_bytes():
            raise LabError("Lean signer decisions differ from the native test vectors")
        export, err = run([*lean, "--run", "Main.lean", "SignerCases", "--", *TARGETS])
        metadata, names, axioms = _export_inventory(export)
        if err or not set(TARGETS) <= names.keys() or axioms != AXIOMS:
            raise LabError("exported consensus theorems or axioms differ from the specification")
        proof_file = room / "proof.ndjson"
        proof_file.write_bytes(export)
        config = {"export_file_path": "/lab/proof.ndjson", "num_threads": 1, "permitted_axioms": sorted(AXIOMS),
                  "unpermitted_axiom_hard_error": True, "nat_extension": True, "string_extension": True,
                  "print_axioms": False, "print_success_message": True}
        (room / "nanoda.json").write_text(json.dumps(config))
        nanoda = ["/nanoda", "nanoda.json"]
        checked, err = run(nanoda)
        success = re.fullmatch(rb"Checked (\d+) declarations with no errors\s*", checked)
        if err or not success:
            raise LabError("independent kernel did not affirm verification")
        wrong = _wrong_proof_term(export, names, (TARGETS[0], TARGETS[2]))
        proof_file.write_bytes(wrong)
        out, term_err = run(nanoda, expected=101)
        if out or b"assertion failed: self.def_eq(u, v)" not in term_err:
            raise LabError("independent kernel did not detect the type mismatch")
        proof_file.write_bytes(export)
        config["permitted_axioms"].remove("Classical.choice")
        (room / "nanoda.json").write_text(json.dumps(config))
        out, axiom_err = run(nanoda, expected=1)
        if out or b'unpermitted axiom "Classical.choice"' not in axiom_err:
            raise LabError("independent kernel did not enforce the axiom allowlist")

    receipt = {"schema": "cryptogenesis.cross-round-proof.v1", "lean_sha256": lean_digest,
               "exporter": {"commit": EXPORTER_PIN, "sources": tools}, "nanoda_commit": NANODA_PIN,
               "nanoda_sha256": nanoda_sha256, "proof_sources_sha256": sources, "targets": TARGETS,
               "permitted_axioms": sorted(axioms), "export_metadata": metadata,
               "declarations_checked": int(success[1]), "export_bytes": len(export),
               "export_sha256": sha256(export).hexdigest(), "vectors": len(cases.splitlines()),
               "vectors_sha256": sha256(cases).hexdigest(),
               "wrong_proof_term_rejected_sha256": sha256(wrong).hexdigest(),
               "withheld_required_axiom_rejected": "Classical.choice"}
    (output / "export.ndjson.gz").write_bytes(gzip.compress(export, mtime=0))
    (output / "lean.log").write_bytes(lean_log)
    (output / "nanoda.log").write_bytes(checked)
    (output / "wrong-term.stderr").write_bytes(term_err)
    (output / "withheld-axiom.stderr").write_bytes(axiom_err)
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    return receipt


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for name in ("lean-root", "exporter", "nanoda-source", "nanoda-bin", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--nanoda-sha256", required=True)
    print(json.dumps(replay(**vars(parser.parse_args())), indent=2, sort_keys=True))
