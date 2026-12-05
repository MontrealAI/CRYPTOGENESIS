from pathlib import Path
import hashlib
import json
import re
import stat
import subprocess
import sys
from zipfile import ZipFile

REPOSITORY = Path("/workspace/scratch/1b07bc1d5923/production-hypervelocity")
INSTALL_ROOT = Path("/workspace/scratch/1b07bc1d5923/rc9-operator-recovery.Gtc2qyyt/installed")
WHEEL = INSTALL_ROOT.parent / "cryptogenesis_omega-0.1.0-py3-none-any.whl"
WHEEL_SHA256 = "63a653f2d23df8d5f0097e2ac9795e04b1af72765d770f6656b728c64435c5b2"
RC9 = "055de3aea48d240a2f9cda152abfc3b7a31acbed"
root = Path.cwd()
evidence = json.loads((root / "exact-github-pins.json").read_bytes())
source = evidence["source"]["commit"]
installed = INSTALL_ROOT.resolve(strict=True)
assert hashlib.sha256(WHEEL.read_bytes()).hexdigest() == WHEEL_SHA256

def git(*args):
    return subprocess.check_output(["git", "--no-lazy-fetch", "-C", str(REPOSITORY), *args],
                                   text=True, timeout=10).strip()

assert git("rev-parse", f"{source}^{{tree}}") == evidence["source"]["tree"]
sys.path.insert(0, str(installed))
from qualification.hosted_replay import replay

for cohort in evidence["cohorts"]:
    n = cohort["count"]
    archive = root / f"cross-host-{n}.zip"
    expected = cohort["expected"]
    assert archive.stat().st_size == cohort["archive"]["size_bytes"]
    assert "sha256:" + hashlib.sha256(archive.read_bytes()).hexdigest() == cohort["archive"]["digest"]
    unpacked = root / f"cohort-{n}"
    with ZipFile(archive) as bundle:
        infos = bundle.infolist()
        names = {info.filename for info in infos}
        assert len(names) == len(infos) <= 64 and sum(info.file_size for info in infos) <= 4 * 2**20
        assert {f"runner-private/{name}" for name in ("ledger.jsonl", "policy.json", "pins.json", "summary.json")} == {
            name for name in names if name.startswith("runner-private/")
        }
        for info in infos:
            assert info.file_size <= 2**20 and not info.is_dir() and not stat.S_ISLNK(info.external_attr >> 16)
            assert re.fullmatch(r"(?:exchange/[a-z-]+/[vw][0-6]\.json|runner-private/(?:ledger\.jsonl|(?:policy|pins|summary)\.json))", info.filename)
        bundle.extractall(unpacked)
    public_pins = json.loads((unpacked / "runner-private/pins.json").read_bytes())
    assert public_pins == {"genesis": expected["chain_id"], "witnesses": expected["witness_policy_digest"]}
    result = replay(unpacked, expected["chain_id"], expected["witness_policy_digest"], at_unix=expected["verified_at_unix"])
    assert result["freshness_mode"] == "explicit-audit-time"
    assert all(result[name] == value for name, value in expected.items() if name != "freshness_mode")
    assert (result["height"], result["quorum"], result["signed_role_receipts"], result["balances"]) == (
        3, {4: 3, 7: 5}[n], n + 3, {"alice": 72, "bob": 28})
    emitted = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
    receipt = root / f"cohort-{n}.replay.json"
    receipt.write_bytes(emitted)
    cohort["receipt"] = {"path": receipt.name, "sha256": hashlib.sha256(emitted).hexdigest()}
    first = "0" if expected["chain_id"][0] != "0" else "1"
    try:
        replay(unpacked, first + expected["chain_id"][1:], expected["witness_policy_digest"], at_unix=expected["verified_at_unix"])
    except ValueError as exc:
        assert str(exc) == "registered genesis differs from externally supplied chain ID"
        (root / f"cohort-{n}.negative-replay.txt").write_text(str(exc) + "\n")
        cohort["substituted_chain_pin_refused"] = True
    else:
        raise AssertionError("substituted chain pin accepted")
    print(f"PASS cohort={n} height={result['height']} quorum={result['quorum']} receipts={result['signed_role_receipts']}", flush=True)

bindings = {}
with ZipFile(WHEEL) as wheel:
    for module in tuple(sys.modules.values()):
        file = getattr(module, "__file__", None)
        if not file:
            continue
        path = Path(file).resolve()
        if not path.is_relative_to(installed):
            continue
        relative = path.relative_to(installed).as_posix()
        data = path.read_bytes()
        assert wheel.read(relative) == data
        git_blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        assert git("rev-parse", f"{source}:{relative}") == git_blob
        bindings[relative] = {"git_blob": git_blob, "sha256": hashlib.sha256(data).hexdigest()}
assert "qualification/hosted_replay.py" in bindings and "cryptogenesis/history.py" in bindings
evidence["consumer"] = {"published_source": RC9, "wheel_sha256": WHEEL_SHA256, "isolated": True,
                        "installed_modules_matching_wheel_and_exact_pr": bindings}
evidence["independent_operator_commissioning"] = "NOT ESTABLISHED"
output = root / "pr55-cross-host-technical-replay-summary.json"
output.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n")
print(output, hashlib.sha256(output.read_bytes()).hexdigest(), len(bindings), flush=True)
