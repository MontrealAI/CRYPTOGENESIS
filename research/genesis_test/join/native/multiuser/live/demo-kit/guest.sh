#!/bin/bash
set -Eeuo pipefail
unset PROCESS_ONLY
K=/opt/join-test
diag(){
  trap - ERR
  set +e
  echo "FAILED AT $1"
  systemctl is-active join-room-signer join-room || :
  journalctl -u join-room-signer -u join-room -n 40 --no-pager |grep -E 'Error|Failed|Clean |Renewed |drained|reopened|Verified |Permission denied|No such file|Ready on original' || :
  echo 'HOLD: No publication, no reinitialization.'
  if [[ ! -d /var/lib/join-test/chain ]];then systemctl poweroff --no-block; exit 1; fi
  if [[ -x "$K/control" && -e /var/lib/join-test/chain/identity ]];then
    if "$K/control" stop && sync;then systemctl poweroff --no-block; else echo 'Checkpoint not verified'; fi
  fi
  # Do not resume the trial with errexit disabled after a refused shutdown.
  exit 1
}
trap 'diag $LINENO' ERR
cd /downloads
cat /etc/os-release | grep PRETTY_NAME
uname -m
ls /sys/class/net
test "$(ls /sys/class/net)" = lo
echo GUEST-BOOT "$(cat /proc/sys/kernel/random/boot_id)"
sha256sum SHA256SUMS
sha256sum -c SHA256SUMS
if [[ ! -e /boot-one ]];then
  tar -xzf Private-Linux-amd64.tar.gz -C /opt
  mv /opt/private "$K"
  unzip -q Website.zip -d "$K/client"
  tar -xzf Proof-Mirror-amd64.tar.gz -C /opt
  (cd /opt/mirror && sha256sum -c --quiet CONTENTS.sha256)
  cat "$K/SOURCE"
  echo KITS-EXTRACTED
  useradd -m participant
  useradd -m replica
  runuser -u replica -- python3 -B -m http.server 8091 -b 127.0.0.1 -d /opt/mirror >/dev/null 2>&1 &
  runuser -u replica -- python3 -B -m http.server 8092 -b 127.0.0.1 -d "$K/client" >/dev/null 2>&1 &
  sleep 2
  runuser -u participant -- python3 -B /opt/mirror/mirror.py http://127.0.0.1:8091 /home/participant/cold | tail -1
  runuser -u participant -- "$K/run" test sample
  cd "$K"
  echo COMMISSIONING-TEST
  ./setup
  runuser -u participant -- mkdir -p /home/participant/.pki/nssdb
  runuser -u participant -- certutil -N -d sql:/home/participant/.pki/nssdb --empty-password
  runuser -u participant -- certutil -A -d sql:/home/participant/.pki/nssdb -n loopback -t C,, -i localhost.pem
  python3 - <<'READY'
import json, ssl, time, urllib.request
ctx=ssl.create_default_context(cafile='localhost.pem')
for attempt in range(60):
    try:
        with urllib.request.urlopen('https://localhost:8765/current',context=ctx,timeout=3) as response:
            assert json.load(response)['room']==open('/var/lib/join-room/room').read().strip()
        break
    except OSError:
        if attempt==59: raise
        time.sleep(1)
READY
  runuser -u participant -- "$K/run" test shared
  phase=before
else
  test "$(cat /boot-one)" != "$(cat /proc/sys/kernel/random/boot_id)"
  phase=after
  echo REBOOT-DETECTED "$(cat /boot-one)" "$(cat /proc/sys/kernel/random/boot_id)"
fi
systemctl is-enabled join-room join-room-signer
systemctl show join-room join-room-signer -p Id -p User -p PrivateNetwork -p KillMode -p TimeoutStopUSec
for i in {1..420};do
  if grep -q '"closed":false' /var/lib/join-room/out/feed 2>/dev/null && systemctl is-active --quiet join-room;then break;fi
  systemctl is-active --quiet join-room-signer
  sleep 1
done
grep -q '"closed":false' /var/lib/join-room/out/feed
test -f /var/lib/join-test/chain/identity
if runuser -u join-room -- test -r /var/lib/join-test/chain/identity;then exit 1;fi
for unit in join-room-signer join-room;do systemctl show "$unit" -p Id -p MemoryCurrent -p MemoryPeak;done
if [[ -f /pending-guest.sh ]];then
  source /pending-guest.sh
  exit 0
fi
systemd-run --quiet --wait --pipe --unit="client-$phase" --uid=participant --setenv=HOME=/home/participant "$K/run" test "$phase"
for unit in join-room-signer join-room;do systemctl show "$unit" -p Id -p MemoryPeak;done
if [[ "$phase" == before ]];then
  cat /proc/sys/kernel/random/boot_id > /boot-one
  sync
  "$K/control" reboot
else
  "$K/control" stop
  journalctl -b -u join-room-signer -o cat --no-pager |grep -E '^(drained [0-9]+$|Clean [0-9]+ |reopened seat-)'
  echo GUEST-TEST-PASSED
  systemctl poweroff --no-block
fi
