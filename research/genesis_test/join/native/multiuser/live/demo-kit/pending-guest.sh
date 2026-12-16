# Separate isolated guest. Run after the packaged install and before the reboot trial.
# This guest tests pending admission and shutdown. It cannot pass the two-boot trial.
set -Eeuo pipefail
test "$phase" == before
X=/var/lib/join-room
systemd-run --quiet --wait --pipe --unit=client-pending --uid=participant --setenv=HOME=/home/participant "$K/run" test before > /run/participant-log 2>&1 &
# Preserve the sanitized Join trace even when the browser loses the relay.
client=$!
# Observe the wallet acknowledgement AND the signer's pending record for the same ID.
python3 - <<'PY'
from pathlib import Path
import re,time,json
for _ in range(6000):
    match=re.search(r'^Pending ([0-9a-f]{64})$',Path('/run/participant-log').read_text(),re.M)
    if match:
        tx=match[1]
        out=Path('/var/lib/join-room/out')
        answer=json.loads((out/'response').read_bytes())
        if answer==dict(status='pending',id=tx,tx=tx):
            feed=json.loads((out/'feed').read_bytes())
            if feed['pending']==tx and len(feed['entries'])==2:
                assert (out.parent/'in/offer').is_file()
                Path('/run/pending-id').write_text(tx)
                print('ACCEPTED-PENDING',tx,flush=True)
                break
    time.sleep(.05)
else:
    raise RuntimeError('Did not observe pending payment. No inference from a final receipt')
PY
grep "^JOIN-TRACE " /run/participant-log
"$K/control" stop
python3 - <<'PY'
import json,socket
from pathlib import Path
tx=Path('/run/pending-id').read_text()
try:
    with socket.create_connection(('127.0.0.1',8765),timeout=3):
        raise RuntimeError('Relay still listening')
except ConnectionRefusedError:
    pass
out=Path('/var/lib/join-room/out')
feed=json.loads((out/'feed').read_bytes())
answer=json.loads((out/'response').read_bytes())
assert answer==dict(status='verified',id=tx,tx=tx,height=3)
assert feed['closed'] and feed['pending'] is None and feed['online']==0
assert len(feed['entries'])==3 and feed['entries'][-1]['ids']==[tx]
assert sum(row['ids'].count(tx) for row in feed['entries'])==1
print('DRAIN-VERIFIED',tx,feed['entries'][-1]['cid'],'count=1 listener=closed')
PY
journalctl -b -u join-room -u join-room-signer -o cat --no-pager |grep -E '^(INTAKE-CLOSED|drained [0-9]+$|Clean [0-9]+ |reopened seat-)'
systemctl stop client-pending.service || :
wait "$client" || :
sync
echo PENDING-TEST-PASSED
systemctl poweroff --no-block
