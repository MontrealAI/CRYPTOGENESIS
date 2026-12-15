"""Audit the archived h7 TEST duties. No payout, issuance or enrollment.

From the #199 checkout with an independently authenticated, installed Linux NODE r2
and a separately authenticated height-one checkpoint, run

    python3 scripts/portable_test.py ../saved
    "$NODE/env/bin/python" -IB scripts/score_test_duties.py "$NODE" \
        ../saved/SOVEREIGN-TEST-h7-v1.zip docs/continuity/SOVEREIGN-TEST-h1.json > duties.json

Repeat with --check duties.json instead of redirection to verify an exact report.
Every check starts over at the same checkpoint. Reports cannot accumulate credit.

Essai TEST local sans versement. Une tâche par siège et par hauteur exige les
deux signatures certifiées. Une nouvelle participation après une absence dans
les certificats ne démontre ni panne ni reprise indépendante.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

DOCS = Path(__file__).resolve().parents[1] / "docs/continuity"
PROOF = "464c929f59d206f8088e0bb8ecc79d603b9618734180b1e9d860c4bbc5775e14"
ANCHOR = "89ef04df7478db6be467184225c595a666880a8887a625aa695e1a0cd3630066"
HELPER = "85000236626ff3a6181c4458ee624227778026ecf807d4a5bb2e92f118d22624"


def _pinned(path, limit, pin):
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit or sha256(data).hexdigest() != pin:
        raise ValueError("source digest mismatch")
    return data


def _replay(node, proof, anchor):
    # Keep the exact inputs scored in memory. The existing helper also pins the
    # NODE manifest, verifies each file, cold reopens and replays the ledger.
    helper = _pinned(DOCS / "replay-h7-v1.py", 8192, HELPER)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        runner, archive, first = root / "replay.py", root / "proof.zip", root / "first.json"
        runner.write_bytes(helper)
        archive.write_bytes(proof)
        first.write_bytes(anchor)
        result = subprocess.run(
            [sys.executable, "-IB", runner, node.resolve(strict=True), archive, first],
            cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, check=True,
        )
        if not result.stdout.strip() or not result.stdout.splitlines()[-1].startswith(b"VERIFIED ARCHIVE /"):
            raise ValueError("incomplete replay")


def _tally(archive, first, proof_digest=PROOF, anchor_digest=ANCHOR):
    """Use only after cryptographic replay. Exclude intent, uptime and event logs."""
    pins = json.loads(archive.read("pins.json"))
    active = set(json.loads(archive.read("profile.json"))["genesis"]["validators"])
    heights = {}
    blocks = []
    for h in range(1, 8):
        seal = json.loads(archive.read(f"seal-{h}.json"))
        statement = json.loads(first if h == 1 else archive.read(f"{h}.json"))["statement"]
        pre, block = seal["precommits"], seal["native_block"]
        body = block["body"]
        if (body["height"] != h or body["chain_id"] != pins["chain"]
                or pre["proposal"] != statement["block_id"] or statement["height"] != h):
            raise ValueError("mismatched duty")
        voters, signers = set(pre["signatures"]), set(block["certificate"])
        if (voters | signers) - active:
            raise ValueError("ineligible signer")
        seats = sorted(voters & signers)
        for seat in seats:
            heights.setdefault(seat, []).append(h)
        blocks.append(dict(height=h, block=statement["block_id"], epoch=body["epoch"],
                           round=pre["round"], seats=seats))
        # The handover itself belongs to the outgoing roster.
        for tx in body["transactions"]:
            if tx["body"]["kind"] == "replace_validator":
                change = tx["body"]["payload"]
                active.remove(change["outgoing"])
                active.add(change["incoming"])
    returns = [dict(seat=seat, previous=a, next=b)
               for seat, hs in sorted(heights.items()) for a, b in zip(hs, hs[1:]) if b > a + 1]
    return dict(schema="sovereign.test.certified-duties.v1", proof_sha256=proof_digest,
                chain=pins["chain"], first_sha256=anchor_digest, terminal_sha256=pins["head"],
                scope="Archived one-host TEST. A gap cannot establish outage or independent recovery.",
                rule="One per seat and height with both final precommit and block certificate",
                blocks=blocks, heights=heights, after_gap=returns, total=sum(map(len, heights.values())),
                payout_test=0, issuance_test=0)


def _render(report, claim):
    data = (json.dumps(report, sort_keys=True, separators=(",", ":")) + "\n").encode()
    if claim is not None:
        with claim.open("rb") as stream:
            if stream.read(len(data) + 1) != data:
                raise ValueError("duty report differs from replay")
    return data


def audit(node, source, checkpoint, claim=None):
    archive = _pinned(source, 4813899, PROOF)
    first = _pinned(checkpoint, 55537, ANCHOR)
    _replay(node, archive, first)
    with ZipFile(BytesIO(archive)) as proof:
        return _render(_tally(proof, first), claim)


def hybrid(node, source, checkpoint, helper, claim=None):
    """Separate r5 + NODE r3 history, with an independently obtained #197 verifier."""
    digest = "6804d3297c89f08c44a08022cff8c596c7d418ce41997a7207e052701e73414b"
    anchor = "e50e18e66352b3fc066a57241ebdeb48c135e2ad69289964cec44d00cee4eb6f"
    archive = _pinned(source, 6729893, digest)
    trusted = _pinned(checkpoint, 95824, "cdaad12744b85c95fcfa61eaec9d74948c0e98a4e2a1fa817cad1f60f5b0950b")
    first = json.dumps(json.loads(trusted)["first"],sort_keys=True,separators=(",",":")).encode()
    if sha256(first).hexdigest()!=anchor:
        raise ValueError("wrong first checkpoint")
    code = _pinned(helper, 16384, "1affd24197451c520a0384a9ae1c944b9a4c2b5971bfae16c55cd7b048802768")
    with TemporaryDirectory() as tmp:
        runner, bundle = Path(tmp)/"replay.py", Path(tmp)/"archive.zip"
        runner.write_bytes(code)
        bundle.write_bytes(archive)
        result = subprocess.run([sys.executable,"-IB",runner,node.resolve(strict=True),bundle,digest,anchor],
                                cwd=tmp,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,check=True)
        if not result.stdout.strip() or not result.stdout.splitlines()[-1].startswith(b"VERIFIED ARCHIVE /"):
            raise ValueError("incomplete replay")
    with ZipFile(BytesIO(archive)) as proof:
        return _render(_tally(proof, first, digest, anchor), claim)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("node", "proof", "checkpoint", "--check"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--hybrid-verifier",type=Path,help="Pinned replay_hybrid.py from #197, requires NODE r3 and trust.json")
    args = parser.parse_args()
    try:
        if args.hybrid_verifier:
            result = hybrid(args.node,args.proof,args.checkpoint,args.hybrid_verifier,args.check)
        else:
            result = audit(args.node, args.proof, args.checkpoint, args.check)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit("Could not verify / Vérification impossible") from exc
    if args.check:
        print("Matched replay / Rejeu conforme · SHA-256", sha256(result).hexdigest())
    else:
        sys.stdout.buffer.write(result)
