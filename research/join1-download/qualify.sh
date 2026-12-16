set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1
export D="$(cd "$(dirname "$0")" && pwd)"
src=$(realpath "$1")
work=$(mktemp -d)
cd "$work"
python -VV
openssl version
node -v
(cd "$src"; sha256sum -c SHA256SUMS)
for name in Website Gateway-Node Proof-Mirror NODE; do
  file=SOVEREIGN-TEST-$name-r1.zip
  if [ "$name" = NODE ]; then file=SOVEREIGN-NODE-TEST-mesh1.zip; fi
  unzip -q "$src/$file" -d "$name"
  (cd "$name"; sha256sum --quiet -c SHA256SUMS)
done
(cd Website && python "$D/preview-test.py")
(cd Gateway-Node && PYTHONPATH=. python "$D/gateway-test.py" "$work/NODE/h13")
(cd NODE && bash "$D/mesh.sh")
(cd NODE && sh node.sh h96 audit)
(cd Proof-Mirror
 unzip -q core.zip
 python accounting.py evidence/room7.json.xz | cmp - evidence/room7.json
 tar xf JOIN-1-96-TEST.tar.xz
 for f in blocks/*; do cmp "$f" "../NODE/h96/${f##*/}"; done
 test "$(find blocks -type f | wc -l)" = 385
 PYTHONPATH=. python "$D/long_mirror.py" "$PWD"
)
cd NODE
key=$(python -c "import json;print(json.load(open('h13.json'))['root'])")
printf x >> "h13/$key"
if sh node.sh h13 audit >bad.log 2>&1; then exit 1; fi
grep 'Damaged archived object' bad.log
echo 'PASS • staged TEST downloads only • one Linux machine • no live enrollment'
