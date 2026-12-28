"""Rebuild an offline TEST reader and verify a disposable native history."""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
BASE = "python@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604"
WHEEL = "cryptogenesis_omega_constitutional_test-8.8.8rc9-py3-none-any.whl"
LIBS = {"libcrypto.so.3": "95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab",
        "libsodium.so.23": "85e2e494494f4f50c4b6d2b4ae90e885da1bfdefd52c4cc5767fd10abff62505"}
INPUTS = {WHEEL: "9d74884b878ad13b115cf69e47725f91c545f7f21947acfb2b142ae9f8493d3b", **LIBS}
RUN = ["run", "--rm", "--pull=never", "--network=none", "--read-only", "--cap-drop=ALL",
       "--security-opt=no-new-privileges", "--tmpfs=/tmp:rw,nosuid,nodev,mode=1777"]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def docker(*args):
    return subprocess.check_output(["docker", *args])


# The stock preparation container receives no host mounts, checkout or keys.
PREPARE = r"""
set -eu
. /etc/os-release
test "$ID" = debian
test "$VERSION_CODENAME" = trixie
test "$(dpkg --print-architecture)" = amd64
cd /tmp
mkdir stage
base=/usr/lib/x86_64-linux-gnu
for name in libcrypto.so.3 libsodium.so.23; do
    if test -f "$base/$name"; then cp -L "$base/$name" "stage/$name"; fi
done
if ! (cd stage && sha256sum -c ../pins) >&2; then
    apt-get -o APT::Update::Error-Mode=any update >&2
    apt-get download libssl3t64 libsodium23 >&2
    for p in ./*.deb; do
        dpkg-deb --show "$p" >&2
        dpkg-deb --extract "$p" unpacked
    done
    cp -L "unpacked$base/libcrypto.so.3" "unpacked$base/libsodium.so.23" stage/
fi
(cd stage && sha256sum -c ../pins) >&2
tar -C stage -cf - libcrypto.so.3 libsodium.so.23
"""


def prepare(context):
    pins = "".join(value+"  "+name+"\n" for name, value in LIBS.items())
    cmd = "cat >/tmp/pins <<'EOF'\n"+pins+"EOF\n"+PREPARE
    data = docker("run", "--rm", "--pull=never", "--security-opt=no-new-privileges",
                  "--entrypoint=sh", BASE, "-ec", cmd)
    with tarfile.open(fileobj=BytesIO(data), mode="r:") as archive:
        require(archive.getnames() == list(LIBS), "unexpected dependency set")
        for name in LIBS:
            require(archive.getmember(name).isfile(), "regular library required")
            (context/name).write_bytes(archive.extractfile(name).read())


def validate(context):
    recipe = (context/"Dockerfile").read_text()
    require([line for line in recipe.splitlines() if line.startswith("FROM ")]
            == ["FROM "+BASE+" AS install", "FROM "+BASE],
            "different base image")
    require({p.name for p in context.iterdir()} == {"Dockerfile", *INPUTS}, "unexpected build files")
    for name, expected in INPUTS.items():
        path = context/name
        require(not path.is_symlink() and digest(path) == expected
                and recipe.count(expected+"  "+name) == 1, "unapproved input "+name)


PROBE = """
from cryptogenesis.test_recovery import native
from hashlib import sha256
from importlib.metadata import distribution, version
from pathlib import Path
from zipfile import ZipFile
import json, os, sys
dist = distribution("cryptogenesis-omega-constitutional-test")
wheel, = Path("/opt/observer").glob("*.whl")
with ZipFile(wheel) as archive:
    payload = [n for n in archive.namelist() if not n.endswith(".dist-info/RECORD")]
    if len(payload) != 1028 or len(set(payload)) != len(payload):
        raise ValueError("unexpected wheel inventory")
    for name in payload:
        if archive.read(name) != dist.locate_file(name).read_bytes():
            raise ValueError("installed file differs: "+name)
print(json.dumps(dict(verified_members=len(payload), version=version("cryptogenesis-omega-constitutional-test"),
    python=sys.version, uid=os.getuid(), backend=native.Observer().version,
    files={p.name:sha256(p.read_bytes()).hexdigest() for p in Path("/opt/observer").iterdir() if p.is_file()})))
"""


def build(root, context, revision, label):
    identity = root/(label+".iid")
    subprocess.run(["docker", "build", "--no-cache", "--network=none", "--pull=false",
                    "--platform=linux/amd64", "--build-arg", "SOURCE_DATE_EPOCH=1704067200",
                    "--label", "org.opencontainers.image.revision="+revision,
                    "--iidfile", identity, context], check=True, stdout=sys.stderr)
    image = identity.read_text().strip()
    info, = json.loads(docker("image", "inspect", image))
    cfg = info["Config"]
    require((info["Os"], info["Architecture"], cfg["User"]) == ("linux", "amd64", "10001:10001")
            and cfg["Labels"]["org.opencontainers.image.revision"] == revision
            and cfg["Entrypoint"] == ["python", "-IB", "-m", "cryptogenesis", "recover-test"],
            "image identity mismatch")
    probe = json.loads(docker(*RUN, "--entrypoint=python", image, "-IB", "-c", PROBE))
    require(probe["files"] == INPUTS and probe["version"] == "8.8.8rc9" and probe["uid"] == 10001
            and probe["verified_members"] == 1028,
            "wrong installed inputs, version or user")
    return dict(image=image, config=info["Id"], layers=info["RootFS"]["Layers"], runtime=probe)


def check_rebuild(first, second):
    require(first["runtime"] == second["runtime"], "rebuild changed runtime")
    for field in ("image", "config", "layers"):
        require(first[field] and first[field] == second[field],
                "observer rebuild differs in "+field+": "+str(first[field])+" vs "+str(second[field]))


def exercise(root, first, second):
    sys.path.insert(0, str(HERE))
    from replay_fixture import check_report, verified_reviews

    def mount(path, point, writable=False):
        require("," not in str(path), "use a workspace without commas")
        return "--mount=type=bind,source="+str(path)+",target="+point+("" if writable else ",readonly")

    # Bind only private disposable files. Use the non-root runner UID for
    # these mounts so retained evidence can stay at mode 0600.
    cmd = [*RUN, "--user", f"{os.getuid()}:{os.getgid()}"]
    helpers, source, results = root/"helpers", root/"source", root/"results"
    for directory in (helpers, source, results):
        directory.mkdir(mode=0o700)
    for file in ("authority_drill.py", "evolution_drill.py", "constitution-parity-register.json"):
        shutil.copyfile(HERE/file, helpers/file)
    issued = json.loads(docker(*cmd, mount(helpers, "/exercise"), mount(source, "/out", True),
                               "--entrypoint=python", first, "-B", "/exercise/evolution_drill.py",
                               "/out/history", "20"))
    pins = issued["pins"]
    proof = source/"history"
    manifest = root/"pins.json"
    shutil.copyfile(proof/"pins.json", manifest)
    pin = digest(manifest)
    require(issued["authorization"] == "NONE" and issued["live_hours"] == 0
            and pins["height"] == 20 and json.loads(manifest.read_bytes()) == pins
            and pins["sha256"] == digest(proof/"seals.jsonl")
            and pins["trust"] == digest(proof/"retained/trust.json"), "fixture mismatch")
    args = [*cmd, mount(proof, "/history"), mount(results, "/out", True), first,
            "seals", "/history", "--manifest", "/history/pins.json", "--sha256"]
    bad = subprocess.run(["docker", *args, "0"*64, "--restore", "/out/refused"],
                         capture_output=True, text=True)
    require(bad.returncode == 1 and "wrong manifest" in bad.stderr
            and not (results/"refused/verified").exists(), "wrong digest was not refused")
    restored = json.loads(docker(*args, pin, "--restore", "/out/restored"))
    verified = results/"restored/verified"
    reviews = verified_reviews(verified, pin)
    require(reviews["matches"] and reviews["enrolled_instrument"] == issued["reviewed_instrument"],
            "instrument mismatch")
    shutil.rmtree(source)
    cold = json.loads(docker(*cmd, mount(verified, "/verified"), mount(manifest, "/pins.json"),
                             second, "seals", "/verified", "--cold", "--manifest", "/pins.json",
                             "--sha256", pin))
    for result in (restored, cold):
        check_report(pins, result)
        require(result["manifest_sha256"] == pin and result["instrument_review"] == "separate review required",
                "wrong manifest or scope")
    require(restored["metrics"]["cold"] and dict(cold, metrics=restored["metrics"]) == restored,
            "cold readback differs")
    return dict(issued=issued, restored=restored, cold=cold, reviews=reviews,
                wrong_manifest_refused=True, source_removed=True)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--prepare-ci", action="store_true", help="fetch pinned base and signed Debian inputs")
    parser.add_argument("--libs", type=Path, default=Path("/usr/lib/x86_64-linux-gnu"))
    args = parser.parse_args()
    require(os.getuid() != 0 and os.uname().machine == "x86_64", "use a non-root Linux amd64 runner")
    require(args.wheel.name == WHEEL and digest(args.wheel) == INPUTS[WHEEL], "unexpected wheel")
    revision = subprocess.check_output(["git", "--no-replace-objects", "rev-parse", "HEAD"],
                                       cwd=HERE, text=True).strip()
    require(not subprocess.check_output(["git", "status", "--porcelain"], cwd=HERE), "use clean Git")
    args.output.mkdir(mode=0o700)
    if args.prepare_ci:
        subprocess.run(["docker", "pull", "--platform=linux/amd64", BASE], check=True, stdout=sys.stderr)
    base, = json.loads(docker("image", "inspect", BASE))
    require(base["Os"] == "linux" and base["Architecture"] == "amd64" and
            any(item.split("@")[-1] == BASE.split("@")[-1] for item in base["RepoDigests"]), "wrong base")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        context = root/"context"
        context.mkdir(mode=0o700)
        shutil.copyfile(HERE/"Dockerfile.observer", context/"Dockerfile")
        shutil.copyfile(args.wheel, context/WHEEL)
        if args.prepare_ci:
            prepare(context)
        else:
            for name in LIBS:
                shutil.copyfile(args.libs/name, context/name)
        validate(context)
        builds = [build(root, context, revision, name) for name in ("first", "second")]
        first, second = builds
        print(json.dumps({"revision": revision, "observer_builds": builds}, sort_keys=True), file=sys.stderr)
        require(first["runtime"] == second["runtime"], "rebuild changed runtime")
        proof = exercise(root, first["image"], second["image"])
        receipt = dict(revision=revision, base=BASE, base_id=base["Id"], recipe=digest(context/"Dockerfile"),
                       builds=builds, identical_image_ids=first["image"] == second["image"],
                       scope="disposable native TEST observer readback", authorization="NONE",
                       financial_activation=False, **proof)
        (args.output/"receipt.json").write_text(json.dumps(receipt, sort_keys=True, indent=2)+"\n")
        print("TEST recovery receipt sha256", digest(args.output/"receipt.json"), file=sys.stderr)
        check_rebuild(first, second)
        print("PASS H20 native TEST observer recovery", receipt["cold"]["manifest_sha256"])


if __name__ == "__main__":
    main()
