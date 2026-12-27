set -euo pipefail
archive=$(realpath -e -- "$1")
base=$(cd "$(dirname "$0")" && pwd -P)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$base"
cp Dockerfile kernel.sh guest.py driver.py vote_guest.py power.py ../rc7_custody/{quorum,signer}.py ../../../qualification/test_fleet/recovery/custody.py "$work/"
cd "$work"
sha256sum --strict --check - <<'SUM'
55184459681acb9241e1f33cb63eecc34a48f4b8ef489226f48639339252b71b  custody.py
839564ef52503ab81b7d3716c02ada2d5c773a164fc1b970491dd506262972f6  quorum.py
a5214f8917215f95668ae07508d3ab51758c0b078dcef9cd37afa13913fc6435  signer.py
SUM
python3 -IB - "$archive" <<'PY'
import io,sys,zipfile,hashlib,pathlib
raw=pathlib.Path(sys.argv[1]).read_bytes()
assert hashlib.sha256(raw).hexdigest()=="6a4bdcd8137a0bf893374693502e116213a89614d26351ba8bec9ec125511e34"
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    inner=z.read("SOVEREIGN-TEST-RC7/SOVEREIGN-TEST-RC7-Pair.zip")
assert hashlib.sha256(inner).hexdigest()=="05a924fed37b51558a2788dd591d5a0d471d7cffab11c33dac78539da563dfaf"
name="cryptogenesis_omega_constitutional_test-8.8.8rc7-py3-none-any.whl"
with zipfile.ZipFile(io.BytesIO(inner)) as z:
    wheel=z.read("SOVEREIGN-TEST-RC7-Pair/"+name)
assert hashlib.sha256(wheel).hexdigest()=="7e0c2d9f436876d6e5035138d6d1923edeaf324caf235c09a81cf601cca0643b"
pathlib.Path(name).write_bytes(wheel)
PY
docker build --progress=plain -t omega-guest-lab:rc7 .
