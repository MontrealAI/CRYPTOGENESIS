#!/bin/bash
# Sole original, sealed, disposable h7 from the two-front TEST. No commissioning command.
set -euo pipefail
umask 077
unset PYTHONOPTIMIZE
[[ $# == 4 ]]
G=$(cd "$(dirname "$0")" && pwd)
K=$(realpath "$1")
H=$(realpath "$2")
D=$(realpath "$3")
E=$(realpath "$4")
[[ "$3" == "$D" && ! -L "$3" && -O "$D" && $(stat -c %a "$D") == 700 ]]
exec 9<"$H/runner.sh"
flock -n 9
export JOIN_SPOOL=$D/spool JOIN_DATA=$D/data HOME=$D/home
export PYTHONDONTWRITEBYTECODE=1
X=$JOIN_SPOOL
(
 cd "$H"
 python -I -B - "$D" "$E" <<'PY'
import hashlib,json,pathlib,sys,time
D,E=map(pathlib.Path,sys.argv[1:])
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
p=pathlib.Path('FRONTS.json')
assert __debug__ and sha(p)=='7c11d67c09ebc2dcb4426d8d449686de4639af4e173b72ad0db54cd0b7cda3f1'
expected=json.loads(p.read_bytes())['files']
actual={str(q):sha(q) for q in pathlib.Path('.').rglob('*') if q.is_file() and q!=p}
assert actual==expected
obs=json.loads((E/'observations.json').read_bytes())
feed=json.loads((D/'spool/out/feed').read_bytes())
assert len(feed['entries'])==7 and feed['closed'] and feed['online']==0
assert obs['last']==feed['entries'][-1]['cid'] and obs['first']==feed['entries'][0]['cid']
assert sha(D/'trust.json')==(D/'pin').read_text().strip()==obs['trust']
assert sha(D/'routes.json')==obs['directory']
assert json.loads((D/'routes.json').read_bytes())['body']['expires']>time.time()*1000+600000
assert obs['room']==(D/'spool/room').read_text().strip()
assert obs['native_audit']==sha(E/'ledger.json')==sha(D/'audit.json')
print('ORIGINAL',obs['first'],obs['last'],obs['trust'],obs['directory'])
PY
)
cd "$K"
printf '%s  %s\n' b34d0b34519c9146f79fd4e625e370b79b9e71d7db9e0e118196a0b07f9503d4 CONTENTS.sha256 6cf330cef6ab5b9ea9e732eee3d0407dab2162914cabf38f1c80c075acd625d5 client/CONTENTS.sha256 | sha256sum -c --quiet -
sha256sum -c --quiet CONTENTS.sha256
(cd client && sha256sum -c --quiet CONTENTS.sha256)
export PYTHONPATH=$K/lib
room=$(cat "$X/room")
export NET_PIN=$(cat "$D/pin")
[[ "$room" == "$(./run identity "$(cat "$X/origin")")" ]]
./run check
./run sealed
./run verify
# One wallet at a time. The two additional receipts run sequentially with all seats off.
awk '/MemAvailable/{print "Preflight KiB",$2;exit ($2<3473408)}' /proc/meminfo
edge=$D/edge
mkdir "$edge"
mkdir "$edge/in"
for n in tls out room;do ln -s "$X/$n" "$edge/$n";done
listeners=()
signer=
browser=
close_signer(){
 if [[ -n "$signer" ]];then
  ./run wait || return 1
  kill -TERM "$signer" && wait "$signer" || return 1
  signer=
  ./run sealed || return 1
 fi
}
finish(){
 for pid in "${listeners[@]}";do
  if kill -0 "$pid" 2>/dev/null; then
   kill -TERM "$pid"; wait "$pid" || echo "Listener shutdown error"
  fi
 done
 close_signer || { echo "Retain unresolved signer state";return 1; }
 [[ ! -e "$edge/in/offer" ]] || { echo "Retain unresolved edge offer";return 1; }
}
trap finish EXIT
resume(){
 ./run resume &
 signer=$!
 until jq -e '.online==3 and .closed==false' "$X/out/feed" >/dev/null;do kill -0 "$signer";sleep .5;done
}
resume
/usr/bin/python3 -u "$H/edge.py" "$K" "$edge" "$D" &
relay=$!
listeners+=("$relay")
for port in 8871 8872; do
 /usr/bin/python3 -u "$H/front.py" "$port" "$room" "$X/tls/test.pem" "$X/tls/$port.pem" "$X/tls/$port.key" "$H/web" &
 pid=$!
 listeners+=("$pid")
 url="https://localhost:$port"
 deadline=$((SECONDS+30))
 until curl -fsS --max-time 5 --noproxy '*' --cacert "$X/tls/$port.pem" "$url/current" 2>/dev/null | jq -e --arg r "$room" '.room==$r' >/dev/null;do
  [[ $SECONDS -lt $deadline ]] && kill -0 "$pid" && kill -0 "$relay" || exit 1; sleep .3
 done
done
/usr/bin/python3 -u "$G/trial.py" "$K/chromium" "$H" &
browser=$!
until test -f "$edge/pause";do kill -0 "$browser";sleep .5;done
[[ -e "$edge/in/offer" && ! -e "$X/in/offer" ]]
close_signer
touch "$edge/offline"
until test -f "$edge/restore";do kill -0 "$browser";sleep .5;done
[[ -e "$edge/in/offer" && ! -e "$X/in/offer" ]]
./run verify
resume
touch "$edge/ready"
wait "$browser"
trap - EXIT
finish
