"""Offline TEST verification / Vérification TEST hors ligne. Linux amd64."""
import argparse
from contextlib import contextmanager
from hashlib import sha256, sha384, sha3_384
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

RUNTIME = "fb8181b0597e5d4891acd91cbd1662a96e5fc1f5592be21409f1093f7a331818"
REVIEWED_FIXTURE = "d1512ea8d96f23fa90fd7760f9a8ae24e2dc209921787954629ec681c74b702d"
FIXTURE = "1bd6a87b4e61dd085a7f28ccbbaa2499122f99d00caf538661bda04f94e3de74"


REVIEWED_INSTRUMENT = "d4772215be7faeeb1daf04a5ab6878bb7ff8ff6b8b7992e1b3caed820c622e96c60546b3435345285dff89ef28451da1:370e076f34229b5f2c5a26f1ce45ee9842adc7c1a557227e4073ec39160d679a43ac638d332e81d21d23f9808e9e0152"
DECISIONS = ("veto", "authorize", "succeed", "authorize")


def read_reviews(stream):
    """Check the review reference separately from native block signatures."""
    return review_prefix([json.loads(stream.readline(2**21+2)) for _ in range(7)])


def review_prefix(prefix):
    instrument = prefix[0]["genesis"]["constitutional_test"]
    check(instrument["schema"] == "sovereign.constitutional-test.rehearsal.v888.2")
    encoded = json.dumps(instrument, sort_keys=True, separators=(",", ":")).encode("ascii")
    message = b"CRYPTOGENESIS/digest/v1\0disposable-review-only\0" + encoded
    digest = sha384(message).hexdigest()+":"+sha3_384(message).hexdigest()
    check(digest == REVIEWED_INSTRUMENT)
    matching = []
    for height, decision in enumerate(DECISIONS, 3):
        block = prefix[height]["native_block"]["body"]
        tx, = block["transactions"]
        body = tx["body"]
        check(block["height"] == height and body["kind"] == "founder_decision"
              and body["payload"]["decision"] == decision)
        if body["payload"]["evidence"] == digest:
            matching.append(height)
    return tuple(matching)


def verified_reviews(restored, pin):
    # Use the just-restored early JSON era, never a second copy of the transport.
    prefix = [json.loads((restored/"header.json").read_bytes())]
    for h in range(1, 7):
        prefix.append(json.loads((restored/f"{h:08d}.json").read_bytes())["seal"])
    return review_result(review_prefix(prefix), pin)


def review_result(matches, pin):
    historical = pin == FIXTURE
    if not historical and matches != (3, 4, 5, 6):
        raise ValueError("rehearsal decisions do not name the enrolled instrument")
    return dict(heights=list(matches), enrolled_instrument=REVIEWED_INSTRUMENT,
                matches=not historical, historical_only=historical, authority="NONE")


def check(condition, message="TEST evidence differs / Preuves TEST différentes"):
    if not condition:
        raise ValueError(message)


def check_report(pins, report):
    """Require the complete evolution drill, with era lengths determined by its height."""
    check(all(pins[k] == report[k] for k in ("chain", "height", "state", "tip", "bytes", "sha256")))
    n = pins["height"]
    check(type(n) is int and n >= 20 and type(pins["bytes"]) is int and pins["bytes"] > 0)
    receipt = report["receipt"]
    check(receipt["state"] == "verified" and receipt["id"] == pins["receipt"]
          and receipt["chain_id"] == pins["chain"] and type(receipt["height"]) is int and receipt["height"] == 1)
    check(report["authorization"] == "NONE" and report["full_rounds"] is True)
    # The certified transition itself uses the outgoing rules in each era.
    cut = max(12, n * 2 // 5)
    counts = dict(height=n, bytes=pins["bytes"], supply_atoms=10**18, transfers=n-11,
                  checkpoints=8, handovers=2, sqlite=n-cut-4)
    check(all(type(report[k]) is int and report[k] == v for k, v in counts.items()))
    formats = {"cryptogenesis.governed-live-seal.v2": cut+2,
               "cryptogenesis.valueless-direct-quorum-seal.v1": n-cut-2}
    check(report["formats"] == formats and all(type(v) is int for v in report["formats"].values()))


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def publish(staging, output):
    source = staging/"verified"
    target = output/"verified"
    check(not os.path.lexists(target), "destination already occupied")
    os.rename(source, target)
    sync_directory(staging)
    sync_directory(output)
    sync_directory(output.parent)


@contextmanager
def staged_recovery(output):
    """Keep the native store private until all caller checks, including cold replay, pass."""
    output.mkdir(mode=0o700)
    sync_directory(output.parent)
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        staging = Path(tmp)/"restore"
        yield staging
        publish(staging, output)
    sync_directory(output)


def copy_runtime(kit, destination):
    """Only verified regular files can enter the private interpreter directory."""
    kit = kit.absolute()
    check(kit.resolve(strict=True) == kit)
    index = kit/"manifest.json"
    check(not index.is_symlink() and index.is_file())
    with index.open("rb") as stream:
        manifest = stream.read(1 << 20)
        check(not stream.read(1) and sha256(manifest).hexdigest() == RUNTIME)
    inventory = json.loads(manifest)
    check(inventory["authorization"] == "NONE")
    expected = dict(inventory["files"])
    dest = destination.absolute()
    dest.mkdir(mode=0o700)
    for path in kit.rglob("*"):
        check(not path.is_symlink() and (path.is_dir() or path.is_file()))
        if not path.is_file() or path == index:
            continue
        name = path.relative_to(kit).as_posix()
        check(name in expected)
        output = dest/name
        output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        digest = sha256()
        with path.open("rb") as inp, output.open("xb") as out:
            while part := inp.read(1 << 18):
                digest.update(part)
                out.write(part)
        check(digest.hexdigest() == expected.pop(name))
    check(not expected)
    (dest/"manifest.json").write_bytes(manifest)
    return dest


def main():
    args = argparse.ArgumentParser(description=__doc__)
    folder = Path(__file__).resolve().parent
    args.add_argument("--runtime", type=Path, default=folder/"runtime")
    args.add_argument("--proof", type=Path, default=folder/"proof")
    args.add_argument("--libcrypto", type=Path, default=Path("/lib/x86_64-linux-gnu/libcrypto.so.3"))
    args.add_argument("--pins-sha256", default=REVIEWED_FIXTURE,
                      help="independently supplied pins.json digest / empreinte indépendante")
    args.add_argument("--restore", type=Path, help="new directory / nouveau dossier")
    a = args.parse_args()
    kit = a.runtime.absolute()
    proof = a.proof.absolute()
    check(kit.resolve() == kit and proof.resolve() == proof)
    index = proof/"pins.json"
    check(not index.is_symlink() and index.is_file())
    with index.open("rb") as stream:
        pins = stream.read(8192)
        check(not stream.read(1))
    pin = sha256(pins).hexdigest()
    check(pin == a.pins_sha256)
    p = json.loads(pins)
    command = [sys.executable, "-ISB", "-c",
               "import sys;sys.path.insert(0,sys.argv.pop(1));from qualification.native_archive import main;main()"]
    def run(directory, source, mode):
        print("TEST", mode[0], "…", file=sys.stderr, flush=True)
        proc = subprocess.run([*command, str(private_kit), source, "--state", directory/"retained", *mode,
                               "--origin", p["origin"], "--trust", p["trust"], "--receipt", p["receipt"],
                               "--sha256", p["sha256"], "--max-bytes", str(p["bytes"]),
                               "--max-blocks", str(p["height"]), "--memory-mib", "512", "--cpu-seconds", "600"],
                              env={"CRYPTOGENESIS_BUNDLED_LIBCRYPTO": str(a.libcrypto.resolve(strict=True)),
                                   "PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8"},
                              stdout=subprocess.PIPE, check=True)
        result = json.loads(proc.stdout)
        check_report(p, result)
        return result

    with tempfile.TemporaryDirectory() as temp:
        private_kit = copy_runtime(kit, Path(temp)/"runtime")
        store = a.restore.absolute() if a.restore else Path(temp)/"store"
        def claims(row):
            return {k: v for k,v in row.items() if k not in ("seconds", "cpu", "peak_rss_kib_linux")}
        with staged_recovery(store) as staging:
            stage = run(proof, proof/"seals.jsonl", ["--restore", staging])
            restored = staging/"verified"
            cold = run(restored, restored, ["--cold"])
            check(claims(stage) == claims(cold))
            reviews = verified_reviews(restored, pin)
        print(json.dumps(dict(manifest=RUNTIME, fixture=pin, restored=stage, cold=cold, reviews=reviews,
                              live_hours=0, authorization="NONE"), sort_keys=True))


if __name__ == "__main__":
    main()
