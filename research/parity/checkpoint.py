"""Read only. Require public TEST-Y proof, native re-execution and original H13 reconciliation."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
PORTAL = ROOT / "docs/test-y"
KIT = ROOT / "research/genesis_test/constitutional_experiment"
LOST = "352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0"
WHEEL = "785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa"
ARCHIVE = "c346da8b70b52ff577244aa67aab0d0d9f5f8e8a547bef4c131b8a5d62b5b32d"
ORIGIN = "49ce73f064d7d091480c608ddfe9df3eef92f33809baa9b979b5b449544f89a8"


def require(condition, why):
    if not condition:
        raise ValueError(why)


def run(wheel, python):
    require(sha256(wheel.read_bytes()).hexdigest() == WHEEL, "wheel")
    sys.path.insert(0, str(ROOT / "scripts"))
    import test_y_portal as portal
    files = portal.publish(ROOT, lambda root, name: (root/name).read_bytes())
    with TemporaryDirectory() as work:
        tmp = Path(work)
        for name in (portal.HISTORY, "network.json", "check.js", "proof.js", "transition.json"):
            (tmp / name).write_bytes(files[name])
        require(sha256(files[portal.HISTORY]).hexdigest() == ARCHIVE, "public archive")
        js = subprocess.check_output(["node", PORTAL/"source/test-proof.mjs"], cwd=tmp)
        require(b"signatures: 180" in js and b"15 rejection cases" in js, "JS proof")
        subprocess.check_output(["node", PORTAL/"source/test-recovery.mjs", tmp], cwd=tmp)
        source, tree = tmp/"stage", tmp/"core"
        subprocess.check_call([sys.executable, "-IB", KIT/"serve/stage.py", KIT/"newnet", source])
        built = subprocess.check_output([sys.executable, "-IB", source/"prepare.py", wheel, tree])
        require(built.strip() == b"derived TEST core 61f1754c6e2244d9c83cf30746b0dbc99d96c860b0cebf35df9ee69180b5f58f", "core")
        shutil.copytree(source, tree/"newnet")
        for name in ("verify.py", "transition.py"):
            shutil.copyfile(PORTAL/"observer"/name, tree/name)

        def native(*args, code=0, history=tmp/portal.HISTORY):
            entry = "import sys;sys.path.insert(0,'.');import verify;sys.exit(verify.main())"
            result = subprocess.run([python, "-IB", "-c", entry, history, *args], cwd=tree, stdout=subprocess.PIPE)
            require(result.returncode == code, "observer did not reproduce")
            if args == ("--transition",):
                require(result.stdout == files["transition.json"], "transition changed")
            return json.loads(result.stdout)

        replay = native()
        expected = json.loads(files["network.json"])
        require(replay["status"] == "VERIFIED_PREFIX" and replay["genesis_sha256"] == ORIGIN and
                replay["verified_blocks"] == 15 and replay["freshness"] == "UNKNOWN" and
                replay["supply_atoms"] == str(10**18), "scope")
        for row, public in zip(replay["receipts"], expected["receipts"], strict=True):
            require(all(row[key] == value for key, value in public.items()), "receipt drift")
        transition = native("--transition", code=3)
        require(transition["reason"] == "NO_ADMITTED_TRANSITION" and not transition["permissions"]
                and len(transition["rejected_kind_tags"]) == 37, "unexpected admission")
        original = native("--reconcile", LOST)
        require(original == native("--reconcile", LOST, history=PORTAL/"ledger"), "inconsistent cold read")
        missing = native("--reconcile", "0"*64, code=4)
        require(missing["status"] == "UNRESOLVED" and missing["receipt"] is None and
                original["status"] == "FINALIZED_IN_PREFIX" and original["receipt"]["height"] == 13
                and original["receipt"]["amount"] == 250 and original["receipt"]["fee"] == 9
                and all(r["retry"] is False and r["permissions"] == [] for r in (original, missing)), "recovery")
        rows = replay["receipts"]
        require(replay["visitor"] == dict(amount_atoms=1838, fee_atoms=27, balance_atoms=8135), "amounts")
        return dict(archive=ARCHIVE, origin=ORIGIN, wheel=WHEEL, verified_height=15, signatures=180,
                    negative_proof_checks=15, damaged_archives=2, supply=replay["supply_atoms"],
                    freshness="UNKNOWN", mandate=transition["mandate"], rejected_kinds=37,
                    transition_sha256=sha256(files["transition.json"]).hexdigest(),
                    compute=[r["execution"]["action"] for r in rows if "execution" in r],
                    payments=[dict(height=r["height"], id=r["id"], amount=r["amount"], fee=r["fee"])
                              for r in rows if r["kind"] == "transfer"],
                    visitor=replay["visitor"], repeated_read=original["status"], missing=missing["status"],
                    retry=False, permissions=[], status="HOLD", reason=transition["reason"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--wheel", type=Path, required=True)
    p.add_argument("--runtime", type=Path, required=True)
    args = p.parse_args()
    print(json.dumps(run(args.wheel.resolve(), args.runtime.resolve()/"bin/python3"), indent=2, sort_keys=True))
    raise SystemExit(3)
