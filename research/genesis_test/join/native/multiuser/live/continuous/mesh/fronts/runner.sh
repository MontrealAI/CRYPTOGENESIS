#!/bin/bash
# One new disposable TEST fixture, no imported keys, no external listener.
set -euo pipefail
umask 077
unset PYTHONOPTIMIZE
H=$(cd "$(dirname "$0")" && pwd)
K=$(realpath "$1")
exec 9<"$H/runner.sh"
flock -n 9
(
 cd "$H"
 python -I -B - "$2" <<'PY'
import hashlib,json,pathlib,sys
digest=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
p=pathlib.Path('FRONTS.json')
if digest(p)!=sys.argv[1]: raise ValueError('Wrong two-front bundle')
expected=json.loads(p.read_bytes())['files']
actual={str(q):digest(q) for q in pathlib.Path('.').rglob('*') if q.is_file() and q!=p}
if actual!=expected: raise ValueError('Unexpected client or adapter build')
PY
)
cd "$K"
printf '%s  %s\n' b34d0b34519c9146f79fd4e625e370b79b9e71d7db9e0e118196a0b07f9503d4 CONTENTS.sha256 6cf330cef6ab5b9ea9e732eee3d0407dab2162914cabf38f1c80c075acd625d5 client/CONTENTS.sha256 | sha256sum -c --quiet -
sha256sum -c --quiet CONTENTS.sha256
(cd client && sha256sum -c --quiet CONTENTS.sha256)
# This focused test omits the fourth simultaneous browser used by integration1.
awk '/MemAvailable/{print "Preflight KiB",$2;exit ($2<4194304)}' /proc/meminfo
if [[ $# == 3 ]]; then
 # Only for an untouched one-block fixture made by this harness. Original local directory only.
 D=$(realpath "$3")
 [[ "$D" == "$3" && ! -L "$3" && -O "$D" && $(stat -c %a "$D") == 700 ]]
else
 [[ $# == 2 ]]
 D=$(mktemp -d)
fi
echo "Private directory $D"
export JOIN_SPOOL=$D/spool JOIN_DATA=$D/data HOME=$D/home
X=$JOIN_SPOOL
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$K/lib
if [[ $# == 2 ]]; then
mkdir -p "$HOME"/.pki/nssdb "$X"/{in,out,tls} "$JOIN_DATA"
certutil -N -d sql:"$HOME/.pki/nssdb" --empty-password
for id in test 8871 8872; do
 openssl req -x509 -newkey rsa:3072 -nodes -subj /CN=localhost-$id -addext subjectAltName=DNS:localhost -days 2 -keyout "$X/tls/$id.key" -out "$X/tls/$id.pem" 2>/dev/null
 certutil -A -d sql:"$HOME/.pki/nssdb" -n loopback-$id -t C,, -i "$X/tls/$id.pem"
done
echo https://localhost:8765 > "$X/origin"
cp "$X/origin" "$X/site"
./run check
./run commission-room
else
 ./run sealed
 jq -e '.closed and (.entries|length)==1' "$X/out/feed" >/dev/null
 [[ ! -e "$X/in/offer" && ! -e "$X/out/response" ]]
 [[ "$(sha256sum "$D/trust.json" | cut -d' ' -f1)" == "$(cat "$D/pin")" ]]
fi
./run verify
./run resume &
signer=$!
relay=
fronts=()
finish(){
 for pid in "${fronts[@]}" "$relay"; do
  if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then kill -TERM "$pid"; wait "$pid" || echo "Listener shutdown error"; fi
 done
 ./run wait || { echo "Retain unresolved signer state";return 1; }
 kill -TERM "$signer" && wait "$signer" && ./run sealed
}
trap finish EXIT
until jq -e '.online==3 and .closed==false' "$X/out/feed" >/dev/null 2>&1; do kill -0 "$signer";sleep .5;done
if [[ $# == 2 ]]; then
 ./run identity "$(cat "$X/origin")" > "$X/room"
 env -u PYTHONPATH python "$H/anchor.py" "$K" "$X" "$D"
fi
room=$(cat "$X/room")
[[ "$room" == "$(./run identity "$(cat "$X/origin")")" ]]
export NET_PIN=$(cat "$D/pin")
echo "APP-PIN $NET_PIN"
echo "DIRECTORY-SHA $(sha256sum "$D/routes.json" | cut -d ' ' -f1)"
/usr/bin/python3 -u "$H/edge.py" "$K" "$X" "$D" &
relay=$!
for port in 8871 8872; do
 /usr/bin/python3 -u "$H/front.py" "$port" "$room" "$X/tls/test.pem" "$X/tls/$port.pem" "$X/tls/$port.key" "$H/web" &
 pid=$!
 fronts+=("$pid")
 url="https://localhost:$port"
 until curl -fsS --noproxy '*' --cacert "$X/tls/$port.pem" "$url/current" 2>/dev/null | jq -e --arg r "$room" '.room==$r' >/dev/null;do
  kill -0 "$pid" && kill -0 "$relay" || exit 1; sleep .3
 done
done
/usr/bin/python3 -u "$H/exercise_wallets.py" "$K/chromium" candidate
./run wait
kill -TERM "$relay"
wait "$relay"
relay=
for port in 8871 8872; do
 url="https://localhost:$port"
 result=$(curl -sS --noproxy '*' --cacert "$X/tls/$port.pem" -o /dev/null -w "%{http_code}" -H "Origin: $url" -X POST "$url/turn/$room")
 echo "INGRESS-DOWN $port $result"
 [[ "$result" == 503 ]]
done
trap - EXIT
finish
export PYTHONPATH="$K/lib:$K/repo:$K/repo/research/genesis_test/join/native/multiuser/live:$K/repo/research/genesis_test/join/native/multiuser/live/continuous"
export CRYPTOGENESIS_LIBSODIUM="$K/lib/libsodium.so.23"
/usr/bin/python3 "$H/audit.py" "$X/out" > "$D/audit.json"
echo "NATIVE-AUDIT $(sha256sum "$D/audit.json"|cut -d ' ' -f1)"
