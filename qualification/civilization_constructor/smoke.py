"""Exercise constructor isolation and custody with dummy inputs and text markers only."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import matched


def call(*args, valid=True, stdin=None):
    p = subprocess.run([sys.executable, "-B", str(Path(matched.__file__)), *map(str, args)],
                       text=True, input=stdin, capture_output=True)
    if (p.returncode == 0) != valid:
        raise RuntimeError(p.stdout + p.stderr)
    return p.stdout.strip()


def run(public, output):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        funding = {}
        for name in ("sale", "funded", "retained"):
            f = work / name
            f.write_text("DUMMY-NEUTRAL-" + name)
            funding[name] = (f, sha256(f.read_bytes()).hexdigest())
        secret = work / "opposite-data"
        secret.write_text("neutral isolation fixture")
        pair = work / "pair"
        args = ["prepare-pair", "--public", public, "--target", pair]
        for name, (file, pin) in funding.items():
            args.extend(["--" + name + ("-asset" if name == "retained" else "-receipt"), file,
                         "--" + name + "-sha256", pin])
        wrong = args.copy()
        wrong[-1] = "0" * 64
        call(*wrong, valid=False)
        call(*args)
        call(*args, valid=False)
        cases = {}
        specimen = """
import errno,json,os,socket,pathlib,resource,sys
import numpy,scipy,zstandard
p=pathlib.Path
try:
    (p('/inputs')/'example.json').write_text('neutral check')
    raise ValueError('public inputs writable')
except OSError as e:
    assert e.errno == errno.EROFS
assert not p('/workspace').exists() and not p('/home').exists() and not p(sys.argv[1]).exists()
assert not (p('/work')/'opposite-data').exists()
s=socket.socket()
assert s.connect_ex(('203.0.113.1',80)) == errno.ENETUNREACH
assert set(os.sched_getaffinity(0)) == {int(sys.argv[2])}
assert resource.getrlimit(resource.RLIMIT_AS) == (1073741824, 1073741824)
assert not any(k.endswith('PROXY') or 'TOKEN' in k for k in os.environ)
print(json.dumps({'runtime':[sys.version.split()[0],numpy.__version__,scipy.__version__,zstandard.__version__],
    'network':'ENETUNREACH','public_inputs_read_only':True,'single_core':True,'memory_bytes':resource.getrlimit(resource.RLIMIT_AS)[0],
    'retained':(p('/inputs/retained')/'parent.asset').exists(),'workspace_inaccessible':True,'foreign_home_inaccessible':True}))
"""
        for arm in ("C","D"):
            lab = pair / arm
            call("run", lab, "--", "true", valid=False)
            call("begin", lab)
            call("begin", lab, valid=False)
            call("run", lab, "--", "false", valid=False)
            import os
            got = json.loads(call("run", lab, "--", "python", "-c", specimen, secret, min(os.sched_getaffinity(0))))
            assert got["retained"] is (arm == "D")
            call("run", lab, "--", "sh", "-c", "cat > solution.py", stdin="# dummy neutral custody marker only\n")
            call("run", lab, "--", "sh", "-c", "cat > decisions.md", stdin="Dummy custody fixture. No scientific construction.\n")
            call("seal", lab)
            call("run", lab, "--", "true", valid=False)
            call("seal", lab, valid=False)
            call("verify", lab)
            (lab / "work" / "solution.py").write_text("# altered dummy marker\n")
            call("verify", lab, valid=False)
            cases[arm] = got
        assert {k:v for k,v in cases["C"].items() if k != "retained"} == {k:v for k,v in cases["D"].items() if k != "retained"}
        report={"schema":"civilization.constructor-neutral-smoke.v1","scope":"Dummy gate and text markers only. No successor claim, protected data, source construction or native receipts.",
                "cases":cases, "driver_sha256":matched.hashfile(Path(matched.__file__)),
                "prompt_sha256":matched.hashfile(Path(matched.__file__).with_name("CONSTRUCT.md")),
                "adverse":["wrong asset pin","replacement pair","execution before coordinator start","clock reset","failed command observed",
                           "writes to common input","external network","foreign workspace","execution after seal","replacement seal","changed output"]}
        matched.write_json(output, report)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args=parser.parse_args()
    run(args.public,args.output)
