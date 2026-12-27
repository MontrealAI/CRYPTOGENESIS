"""Transfer only externally pinned, disposable TEST seals and linked witness evidence.

No live directories or IPFS profiles. A new private loopback swarm is destroyed
before separate native restore and cold replay. Keep the verifier and pins local.
"""
import argparse
from copy import copy
from contextlib import ExitStack
from hashlib import file_digest, sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def original(path, limit):
    check(path.resolve(strict=True) == path.absolute(), "linked input path")
    st = path.lstat()
    check(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and 0 < st.st_size <= limit, "invalid source file")
    return st.st_size


def snapshot(root, dest, pin, max_bytes, max_blocks):
    """Use explicit files, never a recursive import of the operator's directory."""
    index = root / "pins.json"
    original(index, 8192)
    raw = index.read_bytes()
    check(sha256(raw).hexdigest() == pin, "out-of-band pin mismatch")
    p = json.loads(raw)
    check(set(p) == {"origin", "trust", "sha256", "bytes", "height", "receipt", "chain", "tip", "state"},
          "pin schema")
    for key in ("receipt", "trust", "sha256"):
        check(re.fullmatch("[a-f0-9]{64}", p[key]), "invalid pin")
    check(type(p["bytes"]) is int and 0 < p["bytes"] <= max_bytes and
          type(p["height"]) is int and 0 < p["height"] <= max_blocks, "budget exceeded")
    dest.mkdir(mode=0o700)
    files = {}

    def copy(name, limit):
        source, target = root / name, dest / name
        size = original(source, limit)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with source.open("rb") as src, target.open("xb") as dst:
            os.fchmod(dst.fileno(), 0o600)
            remaining = size
            while remaining:
                part = src.read(min(1 << 20, remaining))
                check(part, "short source file")
                dst.write(part)
                remaining -= len(part)
            check(not src.read(1), "source grew")
        files[name] = (size, sha(target))
        return target

    copy("seals.jsonl", p["bytes"])
    check(files["seals.jsonl"] == (p["bytes"], p["sha256"]), "archive pin mismatch")
    trust = copy("retained/trust.json", 2 << 20)
    check(files["retained/trust.json"][1] == p["trust"], "retained trust mismatch")
    cursor, budget = json.loads(trust.read_bytes())["evidence_digest"], (32 << 20) + 512
    while cursor is not None:
        check(len(files) < 514 and re.fullmatch("[a-f0-9]{96}:[a-f0-9]{96}", cursor), "bad witness link")
        name = "retained/evidence/" + cursor.replace(":", "-") + ".json"
        check(name not in files, "witness cycle")
        row = copy(name, min((2 << 20) + 1, budget))
        budget -= files[name][0]
        cursor = json.loads(row.read_bytes())["prior_evidence"]
    return p, files


def replay(opts, root, p, *, restore=None, cold=False):
    # An isolated interpreter sees neither the swarm profiles nor the original source path.
    code = ("import sys; sys.path.insert(0,sys.argv.pop(1)); "
            "from qualification.native_archive import main; main()")
    args = [sys.executable, "-ISB", "-c", code, str(opts.runtime),
            str(root if cold else root / "seals.jsonl"), "--state", str(root / "retained"),
            "--max-bytes", str(p["bytes"]), "--max-blocks", str(p["height"]),
            "--cpu-seconds", str(opts.cpu_seconds), "--memory-mib", str(opts.memory_mib)]
    for name in ("origin", "trust", "sha256", "receipt"):
        args += ["--" + name, p[name]]
    if restore:
        args += ["--restore", str(restore)]
    if cold:
        args.append("--cold")
    env = {"PATH": os.defpath, "LANG": "C.UTF-8"}
    if opts.libcrypto:
        env["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"] = str(opts.libcrypto.resolve(strict=True))
    report = json.loads(subprocess.check_output(args, cwd=root, env=env, timeout=opts.timeout))
    metrics = {k: report.pop(k) for k in ("seconds", "cpu", "peak_rss_kib_linux")}
    return report, metrics


def transport(opts, tmp, public, files, fetched):
    spec = spec_from_file_location("private_peers", Path(__file__).with_name("qualify_ipfs.py"))
    kube = module_from_spec(spec)
    spec.loader.exec_module(kube)
    binary = opts.ipfs.resolve(strict=True)
    check(sha(binary) == kube.KUBO_AMD64_SHA256, "Kubo binary pin mismatch")
    check(subprocess.check_output([str(binary), "version"], env={"PATH": os.defpath, "HOME": str(tmp)},
                                  timeout=15).decode().strip() == "ipfs version " + kube.KUBO_VERSION,
          "wrong Kubo version")
    config = ("add", "-Qr", "--cid-version=1", "--raw-leaves=true", "--hash=sha2-256",
              "--chunker=size-262144")
    swarm = "/key/swarm/psk/1.0.0/\n/base16/\n" + secrets.token_hex(32) + "\n"
    used = set()
    with ExitStack() as stack:
        def start(name):
            peer = kube.Peer(tmp, binary, name, swarm, used)
            stack.callback(peer.stop)
            peer.start()
            return peer

        provider, replica = start("provider"), start("replica")
        cid = provider.cmd(*config, "--pin=true", str(public), timeout=opts.timeout).decode().strip()
        check(re.fullmatch("b[a-z2-7]{58}", cid), "unexpected CIDv1")
        replica.connect(provider)
        replica.cmd("pin", "add", cid, timeout=opts.timeout)
        provider.stop()
        replica.stop()
        shutil.rmtree(provider.path)
        shutil.rmtree(public)
        replica.start()
        check(replica.cmd("pin", "ls", "--type=recursive", "--quiet", cid).decode().strip() == cid,
              "replica lost durable pin")
        reader = start("reader")
        reader.connect(replica)
        fetched.mkdir(mode=0o700)
        for name, (size, digest) in files.items():
            target = fetched / name
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with target.open("xb") as out:
                os.fchmod(out.fileno(), 0o600)
                subprocess.run([str(binary), "cat", "--length", str(size + 1), f"/ipfs/{cid}/{name}"],
                               stdout=out, stderr=subprocess.PIPE, env=reader.env,
                               timeout=opts.timeout, check=True)
            check(target.stat().st_size == size and sha(target) == digest, "retrieved bytes differ")
        rebuilt = reader.cmd(*config, "--only-hash", "--pin=false", str(fetched), timeout=opts.timeout)
        check(rebuilt.decode().strip() == cid, "retrieved directory CID mismatch")
    return cid, kube.KUBO_VERSION


def reviewed_fixture():
    # Load only the checker shipped in the reviewed source tree.
    spec = spec_from_file_location("reviewed_fixture", Path(__file__).resolve().with_name("replay_fixture.py"))
    reviewed = module_from_spec(spec)
    spec.loader.exec_module(reviewed)
    return reviewed


def run(opts):
    check(min(opts.timeout, opts.cpu_seconds, opts.memory_mib, opts.max_bytes, opts.max_blocks) > 0,
          "positive limits required")
    opts = copy(opts)
    output = opts.output.absolute()
    if os.path.lexists(output):
        raise FileExistsError(output)
    # Treat the operator directory as data until the private copy passes the pinned manifest.
    reviewed = reviewed_fixture()
    with ExitStack() as cleanup:
        scratch = Path(cleanup.enter_context(TemporaryDirectory()))
        opts.runtime = reviewed.copy_runtime(opts.runtime, scratch/"runtime")
        staging = cleanup.enter_context(reviewed.staged_recovery(output))
        tmp = staging.parent
        source, fetched = tmp / "public", tmp / "fetched"
        p, files = snapshot(opts.source.resolve(strict=True), source, opts.pins_sha256,
                            opts.max_bytes, opts.max_blocks)
        native, before = replay(opts, source, p)
        reviewed.check_report(p, native)
        with (source/"seals.jsonl").open("rb") as stream:
            reviews = reviewed.review_result(reviewed.read_reviews(stream), opts.pins_sha256)
        cid, version = transport(opts, tmp, source, files, fetched)
        restored, after = replay(opts, fetched, p, restore=staging)
        reviewed.check_report(p, restored)
        shutil.rmtree(fetched)
        cold, restarted = replay(opts, staging / "verified", p, cold=True)
        reviewed.check_report(p, cold)
        check(native == restored == cold, "fresh native processes disagree")
        check(reviews == reviewed.verified_reviews(staging/"verified", opts.pins_sha256),
              "rehearsal review evidence changed after recovery")
        result = dict(scope="disposable private loopback TEST only", ipfs_root=cid, kubo=version,
                      reviews=reviews, runtime_manifest=reviewed.RUNTIME,
                      files=len(files), transferred_payload_bytes=sum(size for size, _ in files.values()),
                      pins_sha256=opts.pins_sha256, provider_repository_removed=True,
                      restarted_replica_pin=True, rebuilt_cid=True, native=native,
                      processes=dict(before=before, restored=after, cold=restarted))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("runtime", "ipfs", "source", "output"):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("--libcrypto", type=Path, help="optional verified OpenSSL 3.5 library")
    parser.add_argument("--pins-sha256", required=True, help="independently reviewed digest of pins.json")
    for flag in ("max-bytes", "max-blocks", "cpu-seconds", "memory-mib", "timeout"):
        parser.add_argument("--" + flag, type=int, required=True)
    print(json.dumps(run(parser.parse_args()), sort_keys=True))
