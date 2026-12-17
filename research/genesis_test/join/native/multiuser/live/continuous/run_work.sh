#!/usr/bin/env bash
# Run from live in a disposable, isolated TEST directory. Never run at boot.
set -euo pipefail
umask 077
: "${CHROMIUM:?set CHROMIUM to an absolute executable}"
R=${1:?new private trial directory required}
mkdir -m 700 "$R"
mkdir -p "$R/spool/in" "$R/spool/out"
origin=https://localhost:8765
parent=
signer=
relay=
observer=
cleanup(){
  if [[ -n $observer ]]; then kill -TERM "$observer" 2>/dev/null || true;wait "$observer" || true;fi
  if [[ -n $relay ]]; then kill -TERM "$relay" 2>/dev/null || true;wait "$relay" || true;fi
  if [[ -n $signer ]]; then kill -TERM "$signer" 2>/dev/null || true;wait "$signer" || true;fi
}
trap cleanup EXIT
python standing/assemble.py "$R/base"
python restart/prepare_bounded.py "$R/base" "$R/kit" >"$R/kit.json"
cmp "$R/kit.json" continuous/evidence/bounded.json
python continuous/assemble_work.py "$R/base" "$R/site"
cmp "$R/site/build.json" continuous/evidence/work-client.json
sh continuous/local_tls.sh "$R/home"
service(){ python -u restart/service.py "$1" "$R/kit" "$R/state" "$CHROMIUM" "${@:2}"; }
start_signer(){
  python -u restart/service.py resume "$R/kit" "$R/state" "$CHROMIUM" --exchange "$R/spool" >"$R/service-$1.log" 2>&1 &
  signer=$!
  if [[ ${JOIN_TRIAL_PSS:-0} == 1 ]]; then
    python continuous/trial_usage.py "$signer" >"$R/usage-$1.log" &
  fi
  for i in {1..240}; do
    if grep -q "^Renewed $1 " "$R/service-$1.log"; then return 0;fi
    kill -0 "$signer";sleep 1
  done
  return 1
}
stop_signer(){
  kill -TERM "$signer"
  wait "$signer"
  signer=
  service verify | tee "$R/verify-$1.log"
  grep -q "^Verified $1 " "$R/verify-$1.log"
}
start_relay(){
  python -u continuous/ingress.py serve --work-ui "$origin" "$room" "$R/site/client" "$R/spool" \
      "$R/home/test.pem" "$R/home/test.key" >"$R/relay.log" 2>&1 &
  relay=$!
  for i in {1..30};do
    kill -0 "$relay"
    if curl --silent --fail --noproxy '*' --cacert "$R/home/test.pem" "$origin/current" | grep -q "$room";then return 0;fi
    sleep 1
  done
  return 1
}
wallet(){ python -u continuous/work_trial.py "$R/home" "$CHROMIUM" "$room" "$@"; }
clear_trial_code_cache(){
  # Only this runner's own temporary browser compilation cache. Never IndexedDB.
  python - "$R/state" "$1" <<'PYTHON'
import fcntl,shutil,sys
from pathlib import Path
sys.path.insert(0,'restart')
from service import authenticate,require
root=Path(sys.argv[1]).resolve()
with (root/'lock').open('a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    state=authenticate(root)
    require(state['saved']['states'][-1]['height']==int(sys.argv[2]),'Wrong clean height')
    for profile in ('seats','private-witness-profile'):
        path=root/profile/'Default'/'Code Cache'
        if path.is_dir() and path.resolve()==path:
            shutil.rmtree(path)
PYTHON
}
service commission-room
start_signer 1
room=$(python continuous/ingress.py identify "$origin" "$R/spool/out/pins")
start_relay
wallet enroll
wallet job_commission
stop_signer 6
clear_trial_code_cache 6
parent=$(awk '/^Verified 6 /{print $3}' "$R/verify-6.log")
python -u continuous/check_pause.py "$R/home" "$room" &
observer=$!
service trial-commerce --parent "$parent" --exchange "$R/spool"
wait "$observer"
observer=
service verify
clear_trial_code_cache 7
python continuous/check_work.py "$R/state/reader.json" >"$R/open.json"
start_signer 7
if [[ ${JOIN_TRIAL_RECYCLE:-0} == 1 ]]; then
  wallet job_submit
  wallet job_review
  stop_signer 9
  python continuous/check_work.py "$R/state/reader.json" >"$R/reviewed.json"
  grep '"state": "approved"' "$R/reviewed.json"
  start_signer 9
  wallet job_accept
  wallet job_settle
else
  wallet complete
fi
stop_signer 11
python continuous/check_work.py "$R/state/reader.json" >"$R/final.json"
grep '"state": "settled"' "$R/final.json"
