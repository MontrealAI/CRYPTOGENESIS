"""Exercise installed TEST entrypoints across restarts. Scripted clients only.

Use Python -IB from the installed environment. Only signed public files and
the readback are retained. No credentials or approved external service required.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns
from zipfile import ZipFile, ZIP_DEFLATED

from qualification.validation_transcendence import require

HERE = Path(__file__).resolve().parent
CLIENT = Path(sys.executable).parent / "sovereign-useful-test"
STEPS = "pay fund deliver review accept settle fund cancel deploy grant deposit payout revoke".split()


def cli(*args, reply=None, refused=False):
    proc = subprocess.run([CLIENT, *args], input=reply, capture_output=True, text=True, timeout=90,
                          env={k: v for k, v in {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}.items()
                               if k not in ("PYTHONHOME", "PYTHONPATH")})
    require(proc.returncode == int(refused), "unexpected outcome: " + proc.stderr[-400:] + proc.stdout[-400:])
    if reply is not None:
        return proc.stdout
    result = json.loads(proc.stdout)
    if refused:
        require(result["status"] == "failed", "missing failure disposition")
    return result


def scripted(owner, language):
    yes = "o" if language == "fr" else "y"
    prefix = cli("walk", owner, "--lang", language, reply=yes+"\nn\n")
    status = cli("status", owner/"public", "--lang", language)
    require(status["height"] == 1 and status["fees"] == 2, "cancelled prompt spent funds")
    rest = cli("walk", owner, "--lang", language, reply=(yes+"\n")*12)
    text = prefix+rest
    words = ("En attente", "Définitif", "Remboursé", "frais") if language == "fr" else (
        "Pending", "Final", "Refunded", "fees")
    require(all(word in text for word in words), "missing translated review or result")
    return rest.splitlines()[-1].rsplit("--pin ", 1)[1].split()[0], {"scripted_pause_at": 1, "ui_sha256": sha256(text.encode()).hexdigest()}


def agent(owner, reader):
    cli("init", owner)
    reader.mkdir(mode=0o700)
    copyfile(owner/"public/genesis.json", reader/"genesis.json")
    ids = []
    for h, step in enumerate(STEPS, 1):
        args = [step] + (["--job", "refund"] if h in (7, 8) else [])
        plan = cli("prepare", reader, *args)
        require(plan["status"] == "pending" and
                all(k in plan for k in ("recipient", "authority", "fee", "amount", "message")),
                "missing review data")
        approve = ["--approve", plan["review"]]
        if h == 1:
            cli("commit", owner, *args, *approve, refused=True)
            cli("commit", owner, *args, "--amount", "18", *approve, "--owner-confirm", refused=True)
        if h == 11:
            cli("prepare", reader, "deposit", "--amount", "6", refused=True)
        # The agent receives the public export only. A separate owner-side
        # process rechecks the exact operation before loading any wallet.
        receipt = cli("commit", owner, *args, *approve, "--owner-confirm")
        require(receipt["review"] == plan["review"] and receipt["height"] == h and
                receipt["status"] == ("refunded" if h == 8 else "final"), "bad stage receipt")
        if h in (1, 2, 6, 8, 11, 12):
            retry = cli("commit", owner, *args, *approve, "--owner-confirm")
            require(retry == receipt, "retry produced a different receipt")
        file = f"stage-{h:04d}.json"
        copyfile(owner/"public"/file, reader/file)
        ids.append(receipt["id"])
        if h == 11:
            cli("prepare", reader, "deposit", "--request-id", "second", "--amount", "1", refused=True)
    require(len(set(ids)) == len(STEPS), "unmatched request identities")
    return receipt["pin"], {"owner_retries": 6, "refusals": 4, "txids": ids}


def run(out, case):
    start = monotonic_ns()
    with TemporaryDirectory(prefix="test-private-") as folder:
        owner = Path(folder) / "owner"
        if case == "agent":
            pin, meta = agent(owner, Path(folder)/"agent-public")
        else:
            pin, meta = scripted(owner, case)
        public = out/case
        public.mkdir(mode=0o700)
        for name in ["genesis.json", *(f"stage-{h:04d}.json" for h in range(1, len(STEPS)+1))]:
            copyfile(owner/"public"/name, public/name)
    # Private material no longer exists. Invoke two new signer-free readers.
    verified = cli("verify", public, "--pin", pin)
    cli("verify", public, "--pin", verified["chain_id"], refused=True)
    readback = json.loads(subprocess.check_output([sys.executable, "-IB", HERE/"useful_readback.py",
                                                    public, "--pin", pin], timeout=90))
    require(verified["verified"] and readback["state_root"] == verified["root"] and
            readback["tip"] == verified["tip"] and verified["fees"] == readback["fees"] and
            readback["balances"] == dict(verified["balances"], escrow=verified["escrow"], contract=verified["vault"])
            and [s["txid"] for s in readback["stages"]] == [r["id"] for r in verified["receipts"]],
            "public readbacks disagree")
    if case == "agent":
        require(meta["txids"] == [s["txid"] for s in readback["stages"]], "agent receipt mismatch")
    return dict(case=case, checks=meta, audit=readback, wall_ns=monotonic_ns()-start)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    require(sys.flags.isolated and sys.dont_write_bytecode, "run from an installed wheel with -IB")
    args.out.mkdir(mode=0o700)
    traces = [run(args.out, case) for case in ("en", "fr", "agent")]
    require(len(set(t["audit"]["chain_id"] for t in traces)) == 3, "expected fresh fixtures")
    require(all(t["audit"]["balances"] == traces[0]["audit"]["balances"] for t in traces), "different outcomes")
    archive = args.out/"agent-public.zip"
    with ZipFile(archive, "x", compression=ZIP_DEFLATED) as z:
        for path in sorted((args.out/"agent").glob("*.json")):
            z.write(path, arcname=path.name)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    print(json.dumps(dict(traces=traces, scripted=True, human_acceptance=False, independent_sites=0,
                          child_cpu_s=usage.ru_utime + usage.ru_stime, child_peak_rss_kib=usage.ru_maxrss,
                          agent_archive_sha256=sha256(archive.read_bytes()).hexdigest()), sort_keys=True, indent=2))
