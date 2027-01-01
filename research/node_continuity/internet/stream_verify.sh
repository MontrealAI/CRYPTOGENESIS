#!/usr/bin/env bash
# Run at the repository root with the pinned base commit locally available.
# Temporary TEST installation by default. --keep-venv NEW_DIRECTORY retains a private TEST venv.
set -euo pipefail
umask 077
unset CDPATH
base=e182f87cda44834c68e74d972fd1a9135703f575
export SOURCE_DATE_EPOCH=1798718629
expected=55b65141153f8ce6a48a81f9e962d3e7d285af713ab8319c1736793c263167be
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
test -f "$CRYPTOGENESIS_BUNDLED_LIBCRYPTO"
git cat-file -e "$base^{commit}"
out="$(mktemp -d)"
trap 'rm -rf -- "$out"' EXIT
envdir="$out/env"
if (( $# )); then
    if [[ $# -ne 2 || $1 != --keep-venv || -z $2 ]]; then
        echo 'Usage: bash research/node_continuity/internet/stream_verify.sh [--keep-venv NEW_DIRECTORY]' >&2
        exit 2
    fi
    mkdir -- "$2"
    envdir="$(cd -- "$2" && pwd -P)"
fi
for side in A B; do
    mkdir "$out/$side"
    # A private index selects only the package files. Leave the user's checkout alone.
    GIT_INDEX_FILE="$out/index-$side" git -c core.sparseCheckout=false read-tree "$base"
    git ls-tree -rz --name-only "$base" -- cryptogenesis qualification distribution sovereign_compute docs/WALLET-LICENCE.md pyproject.toml setup.py README.md |
        GIT_INDEX_FILE="$out/index-$side" git -c core.sparseCheckout=false checkout-index -z --prefix="$out/$side/" --stdin
    cp research/node_continuity/internet/{renew,routebook,stream,stream_pages,stream_trial,test_stream}.py "$out/$side/qualification/internet/"
    python3 -m pip wheel --disable-pip-version-check --quiet --no-index --no-deps --no-build-isolation --wheel-dir "$out/$side/dist" "$out/$side"
done
cmp "$out"/{A,B}/dist/*.whl
for wheel in "$out"/{A,B}/dist/*.whl; do
    printf '%s  %s\n' "$expected" "$wheel" | sha256sum -c -
done
python3 -m venv --system-site-packages --without-pip "$envdir"
python3 -m pip --python "$envdir/bin/python" install --disable-pip-version-check --no-index --no-deps "$out/A/dist/"*.whl
node qualification/internet/check_panel.mjs
mkdir "$out/empty"
cd "$out/empty"
py="$envdir/bin/python"
"$py" -I - <<'PY'
from pathlib import Path
import sys
from qualification.internet import stream
assert Path(stream.__file__).is_relative_to(sys.prefix)
PY
"$py" -I -m unittest -v qualification.internet.test_routes qualification.internet.test_stream
"$py" -I -m qualification.internet.check_cli
"$py" -I - <<'PY'
import tempfile,os,time,sys,subprocess,sqlite3
from contextlib import ExitStack,closing
from hashlib import sha256
from pathlib import Path
from qualification.internet.stream import Stream
from qualification.internet.routes import announce
from qualification.wallet_journey import JourneyNetwork
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptogenesis.codec import canonical,loads
from cryptogenesis.wallet_network import profile_pin
from cryptogenesis import wallet
from qualification.internet.trial import Mirror
import asyncio

async def main(tmp,stack):
    os.umask(0o077)
    n = JourneyNetwork(tmp,stack,in_process=True)
    pin = profile_pin(n.profile)
    def seed(a):
        return announce(Ed25519PrivateKey.generate(),pin,a,443,b"temporary","directory",int(time.time()))
    m = await Mirror().start(tmp,pin,"::1","archive")
    stack.callback(m.server.close)
    m.offer(n)
    config=dict(profile=n.profile,pin=pin,seeds=[seed("127.0.0.1"),m.contact])
    settings=tmp / "settings.json"
    wallet.write_json(settings,config)
    expected=sha256(canonical(config)).hexdigest()
    home=tmp / "private"
    def invoke(*opts,code=1,pin=expected):
        result=subprocess.run([sys.executable,"-I","-m","qualification.internet.stream",settings,pin,home,*opts],capture_output=True)
        assert result.returncode == code and not result.stderr, (result.returncode,result.stderr)
        return loads(result.stdout)
    for i in range(2):
        report=invoke()
        assert report["status"]=="hold" and report["requests"]==0
        assert canonical(report).hex() in (home/"index.html").read_text()
        assert report == wallet.read_json(home/"health.json")
    assert invoke(pin="0"*64,code=2)["status"]=="hold"
    with closing(sqlite3.connect(home/"observer.db")) as db, closing(Stream(db,config,expected)) as stream:
        live=await stream.poll(n.first_transaction,lab=True)
        assert live["verified"]["receipt"]["id"]==n.first_transaction
    audit=invoke("--audit","--receipt",n.first_transaction,code=0)
    assert audit["requests"]==0 and audit["status"]=="historical" and audit["verified"] is None
    assert audit["historical"]["receipt"]==live["verified"]["receipt"]
    print("OK 2 offline launches, public-scope refusal, wrong pin refusal, --audit exact receipt, no network")
with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
    asyncio.run(main(Path(tmp),stack))
PY
"$py" -I -m qualification.internet.stream_trial
"$py" -I -m qualification.internet.stream_pages --blocks 16
if [[ $envdir != "$out/env" ]]; then
    printf 'TEST only, check help / Essai seulement, consulter l’aide\nCRYPTOGENESIS_BUNDLED_LIBCRYPTO=%q %q -I -m qualification.internet.stream --help\n' "$CRYPTOGENESIS_BUNDLED_LIBCRYPTO" "$py"
fi
