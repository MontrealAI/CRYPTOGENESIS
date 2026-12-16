#!/bin/bash
# A separate, fresh, private TEST directory for each run. Never pass signing state.
set -euo pipefail
umask 077
H=$(cd "$(dirname "$0")" && pwd)
unset PYTHONOPTIMIZE
# Only one loopback trial and its Chromium profiles at a time.
exec 9<"$H/trial.sh"
flock -n 9 || exit 1
if [[ $(awk '/MemAvailable/{print $2}' /proc/meminfo) -lt 6000000 ]];then
 echo "Insufficient headroom for this multi-browser lab";exit 1
fi
K=$(realpath "$1")
mode=${2:-baseline}
[[ "$mode" == baseline || "$mode" == candidate || "$mode" == gap ]]
cd "$K"
sha256sum -c --quiet CONTENTS.sha256
(cd client && sha256sum -c --quiet CONTENTS.sha256)
D=$(mktemp -d)
echo "Private directory $D"
export JOIN_SPOOL=$D/spool JOIN_DATA=$D/data HOME=$D/home
X=$JOIN_SPOOL
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$K/lib
mkdir -p "$HOME"/.pki/nssdb "$X"/{in,out,tls} "$JOIN_DATA"
openssl req -x509 -newkey rsa:3072 -nodes -subj /CN=localhost -addext subjectAltName=DNS:localhost -days 2 -keyout "$X/tls/test.key" -out "$X/tls/test.pem" 2>/dev/null
certutil -N -d sql:"$HOME/.pki/nssdb" --empty-password
certutil -A -d sql:"$HOME/.pki/nssdb" -n loopback -t C,, -i "$X/tls/test.pem"
echo https://localhost:8765 > "$X/origin"
cp "$X/origin" "$X/site"
./run check
./run commission-room
./run verify
./run resume &
signer=$!
relay=
finish(){
 if [[ -n "$relay" ]];then
  if kill -0 "$relay" 2>/dev/null;then
   kill -TERM "$relay" && wait "$relay" || { echo "Listener shutdown error";return 1; }
  fi
 fi
 ./run wait || { echo "Unresolved work. Retain directory and review signer.";return 1; }
 if [[ -n "$signer" ]];then
  kill -TERM "$signer" && wait "$signer" && ./run sealed || return 1
 fi
 if [[ -e "$D/edge/in/offer" ]];then echo "RETAIN outstanding edge offer";return 1;fi
}
trap finish EXIT
until test -s "$X/out/feed";do kill -0 "$signer"; sleep .5;done
./run identity "$(cat "$X/origin")" > "$X/room"
source_spool=$X
if [[ "$mode" == gap ]];then
 source_spool=$D/edge
 mkdir -p "$source_spool/in"
 for name in tls out room;do ln -s "$X/$name" "$source_spool/$name";done
fi
if [[ "$mode" == baseline ]];then
 ./run serve &
else
 /usr/bin/python3 -u "$H/relay.py" "$K" "$source_spool" &
fi
relay=$!
until curl -fsS --noproxy '*' --cacert "$X/tls/test.pem" https://localhost:8765/current > "$D/current" 2>/dev/null;do kill -0 "$relay"; sleep .5;done
/usr/bin/python3 -c "import json,pathlib;assert json.load(open('$D/current'))['room']==pathlib.Path('$X/room').read_text().strip()"
if [[ "$mode" == gap ]];then
 /usr/bin/python3 -u "$H/gap.py" "$K/chromium" &
 browser=$!
 until [[ -e "$D/edge/pause" ]];do kill -0 "$browser";sleep .5;done
 [[ -e "$D/edge/in/offer" && ! -e "$X/in/offer" ]]
 kill -TERM "$signer"
 wait "$signer"
 signer=
 ./run sealed
 touch "$D/edge/offline"
 until [[ -e "$D/edge/restore" ]];do kill -0 "$browser";sleep .5;done
 ./run verify
 ./run resume &
 signer=$!
 until jq -e '.online==3 and .closed==false' "$X/out/feed" >/dev/null;do kill -0 "$signer";sleep .5;done
 touch "$D/edge/ready"
 wait "$browser"
else
 /usr/bin/python3 -u "$H/exercise_wallets.py" "$K/chromium" "$mode"
fi
trap - EXIT
finish
